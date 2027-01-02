"""Asks a model in Ollama on this computer, and passes on its answer as it is written."""

import json
from collections.abc import AsyncIterator
from ipaddress import ip_address
from urllib.parse import urlsplit

import httpx

INSTRUCTIONS = (
    "You are a helpful assistant. Do what the user asks and write the answer itself: don't repeat "
    "the request. Answer in the language and script the user writes in. "
    "For privacy, some details were swapped for labels like [PERSON_1] or [PHONE_2]. Treat a label "
    "as the detail it stands for, and write it exactly the same, with the brackets. Don't mention "
    "the labels, and don't invent new ones."
)


class ModelProblem(Exception):
    """`error` is a fixed word. What the model said stays out of it, since it may quote the text."""

    def __init__(self, error: str, message: str):
        super().__init__(error)
        self.error = error
        self.message = message


def check_local(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or ""
    try:
        local = host == "localhost" or ip_address(host).is_loopback
    except ValueError:
        local = False
    if parts.scheme != "http" or not local or parts.username or parts.path.strip("/"):
        raise ValueError("The model has to be on this computer, like http://127.0.0.1:11434")
    return url.rstrip("/")


class Ollama:
    def __init__(
        self,
        url: str,
        model: str,
        seconds_between_words: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        # Ollama passes these on to its own servers.
        if model.endswith((":cloud", "-cloud")):
            raise ValueError("Cloud models don't run on this computer")
        self.model = model
        self._client = httpx.AsyncClient(
            base_url=check_local(url),
            transport=transport,
            timeout=httpx.Timeout(seconds_between_words, connect=5),
            # A proxy or a redirect would send the text somewhere else.
            trust_env=False,
            follow_redirects=False,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def ask(self, text: str, longest: int) -> "Answer":
        """Problems before the first word are raised here, so they can still be refused."""
        ask = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": INSTRUCTIONS},
                {"role": "user", "content": text},
            ],
            "stream": True,
            "think": False,
            # Ollama leaves out the start of a long text without saying so, unless it gets room
            # for it and is told not to. Urdu takes about a token for every two characters.
            "truncate": False,
            "options": {
                "num_predict": longest,
                "num_ctx": max(4096, len(text) // 2 + longest + 500),
            },
        }
        request = self._client.build_request("POST", "/api/chat", json=ask)
        try:
            response = await self._client.send(request, stream=True)
        except httpx.ConnectError as error:
            raise ModelProblem("no_ollama", "Ollama isn't running on this computer.") from error
        except httpx.HTTPError as error:
            raise ModelProblem("model_failed", "The model didn't answer.") from error
        if response.status_code == 200:
            return Answer(response)
        await response.aclose()
        if response.status_code == 404:
            raise ModelProblem("no_model", f"Get the model first: ollama pull {self.model}")
        raise ModelProblem("model_failed", "Ollama couldn't answer.")


class Answer:
    def __init__(self, response: httpx.Response):
        self._response = response

    async def close(self) -> None:
        """Also tells Ollama to stop writing."""
        await self._response.aclose()

    async def pieces(self) -> AsyncIterator[str]:
        try:
            async for piece in self._read():
                yield piece
        except httpx.HTTPError as error:
            raise ModelProblem("model_failed", "The model stopped answering.") from error

    async def _read(self) -> AsyncIterator[str]:
        async for line in self._response.aiter_lines():
            if not line.strip():
                continue
            try:
                part = json.loads(line)
                piece = part.get("message", {}).get("content", "")
                broken = "error" in part or not isinstance(piece, str)
            except (ValueError, AttributeError):
                broken = True
            if broken:
                raise ModelProblem("model_failed", "The model stopped with an error.")
            if piece:
                yield piece
            if part.get("done"):
                if part.get("done_reason") == "length":
                    raise ModelProblem("too_long", "The answer was cut off at the longest length.")
                return
        raise ModelProblem("model_failed", "The model stopped in the middle of its answer.")
