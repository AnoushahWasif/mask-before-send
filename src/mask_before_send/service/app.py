"""The service behind the web page. Only for this computer."""

import asyncio
import json
import logging
import time
from collections import Counter
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from ..masking import Masked, StreamRestorer, mask, restore
from ..names import NamesNotAvailable
from .guard import Guard, refusal
from .model import ModelProblem, Ollama
from .sessions import Sessions

log = logging.getLogger("mask_before_send")

# Built from web/, see the README.
PAGE = Path(__file__).parent / "page"


@dataclass(frozen=True)
class Limits:
    characters: int = 20_000
    mask_seconds: float = 60
    waiting: int = 4
    keep_seconds: float = 30 * 60
    sessions: int = 50
    answer_tokens: int = 2_000
    answer_characters: int = 50_000
    answer_seconds: float = 300


class Refused(Exception):
    def __init__(self, status: int, error: str, message: str):
        super().__init__(error)
        self.status, self.error, self.message = status, error, message


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Also(Body):
    text: str = Field(min_length=2, max_length=500)
    kind: Literal["PERSON", "ADDRESS", "PK_PHONE", "PK_ACCOUNT", "OTHER"]


class MaskRequest(Body):
    text: str = Field(min_length=1)
    also: list[Also] = Field(default=[], max_length=100)
    leave: list[Annotated[str, Field(max_length=500)]] = Field(default=[], max_length=100)


class RestoreRequest(Body):
    session: str = Field(max_length=100)
    text: str


class SessionRequest(Body):
    session: str = Field(max_length=100)


class FindOut(BaseModel):
    kind: str
    start: int
    end: int
    label: str


class MaskResponse(BaseModel):
    session: str
    text: str
    finds: list[FindOut]
    names_hidden: bool


def create_app(
    token: str,
    port: int,
    ollama: Ollama,
    hide: Callable[..., Masked] = mask,
    names_hidden: bool = True,
    limits: Limits = Limits(),  # noqa: B008 - frozen
    page: Path = PAGE,
) -> FastAPI:
    sessions = Sessions(limits.keep_seconds, limits.sessions)
    # One at a time: the name model takes all the cores it can get anyway.
    worker = ThreadPoolExecutor(1, "mask")
    room = BoundedSemaphore(limits.waiting)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async def forget_old() -> None:
            while True:
                await asyncio.sleep(30)
                sessions.forget_old()

        cleaning = asyncio.create_task(forget_old())
        yield
        cleaning.cancel()
        worker.shutdown(wait=False, cancel_futures=True)
        await ollama.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(Guard, token=token, port=port, most_bytes=limits.characters * 12 + 1_000)

    @app.exception_handler(Refused)
    async def refused(_: Request, error: Refused) -> JSONResponse:
        return refusal(error.status, error.error, error.message)

    @app.exception_handler(RequestValidationError)
    async def not_understood(_: Request, error: RequestValidationError) -> JSONResponse:
        # FastAPI's own answer repeats what was sent.
        return refusal(422, "not_understood", "The request isn't in the expected form.")

    def check_length(text: str) -> None:
        if len(text) > limits.characters:
            raise Refused(413, "too_large", f"At most {limits.characters:,} characters at a time.")

    def find(session: str) -> Masked:
        masked = sessions.get(session)
        if masked is None:
            raise Refused(404, "forgotten", "These details were forgotten. Hide the text again.")
        return masked

    async def hide_in_worker(text: str, also: dict[str, str], leave: set[str]) -> Masked:
        if not room.acquire(blocking=False):
            raise Refused(503, "busy", "Still working on earlier texts. Try again in a moment.")
        job = worker.submit(hide, text, also=also, leave=leave)
        # A thread can't be stopped, so one that takes too long keeps its place until it ends.
        job.add_done_callback(lambda _: room.release())
        try:
            return await asyncio.wait_for(asyncio.wrap_future(job), limits.mask_seconds)
        except TimeoutError:
            raise Refused(503, "too_slow", "Hiding took too long, so nothing was sent.") from None
        except NamesNotAvailable:
            raise Refused(503, "no_names", "Names can't be found, so nothing was hidden.") from None
        except Exception as error:
            log.error("hiding failed with %s", type(error).__name__)
            raise Refused(500, "not_hidden", "Hiding failed, so nothing was sent.") from None

    @app.post("/mask")
    async def hide_text(request: MaskRequest) -> MaskResponse:
        check_length(request.text)
        began = time.monotonic()
        masked = await hide_in_worker(
            request.text, {one.text: one.kind for one in request.also}, set(request.leave)
        )
        kinds = Counter(found.kind for found in masked.finds)
        log.info("hid %s in %.1f s", dict(kinds) or "nothing", time.monotonic() - began)
        return MaskResponse(
            session=sessions.add(masked),
            text=masked.text,
            finds=[
                FindOut(kind=f.kind, start=f.start, end=f.end, label=f.label) for f in masked.finds
            ],
            names_hidden=names_hidden,
        )

    @app.post("/restore")
    async def restore_text(request: RestoreRequest) -> dict[str, str]:
        check_length(request.text)
        return {"text": restore(request.text, find(request.session).labels)}

    @app.post("/forget")
    async def forget(request: SessionRequest) -> dict[str, bool]:
        sessions.forget(request.session)
        return {"forgotten": True}

    @app.post("/chat")
    async def chat(request: SessionRequest) -> StreamingResponse:
        """One JSON object per line: {"text": ...} as it is written, then {"done": true} or
        {"error": ...}. The model gets the hidden text as /mask showed it, and nothing else."""
        masked = find(request.session)
        try:
            answer = await ollama.ask(masked.text, limits.answer_tokens)
        except ModelProblem as problem:
            raise Refused(502, problem.error, problem.message) from None

        async def lines() -> AsyncIterator[str]:
            restorer = StreamRestorer(masked.labels)
            end: dict[str, object] = {"done": True}
            written = 0
            pieces = answer.pieces()
            until = asyncio.get_running_loop().time() + limits.answer_seconds
            try:
                while True:
                    # Around the waiting only, so a slow reader isn't mistaken for a slow model.
                    async with asyncio.timeout_at(until):
                        piece = await anext(pieces, None)
                    if piece is None:
                        break
                    written += len(piece)
                    if written > limits.answer_characters:
                        raise ModelProblem("too_long", "The answer was cut off, it's too long.")
                    if ready := restorer.feed(piece):
                        yield line({"text": ready})
            except ModelProblem as problem:
                end = {"error": problem.error, "message": problem.message}
            except TimeoutError:
                end = {"error": "too_slow", "message": "The answer took too long and was cut off."}
            finally:
                await answer.close()
            if rest := restorer.finish():
                yield line({"text": rest})
            log.info("answered, %d characters, %s", written, end.get("error", "complete"))
            yield line(end)

        return StreamingResponse(lines(), media_type="application/x-ndjson")

    if (page / "index.html").is_file():
        app.mount("/", StaticFiles(directory=page, html=True))
    return app


def line(value: dict[str, object]) -> str:
    return json.dumps(value, ensure_ascii=False) + "\n"
