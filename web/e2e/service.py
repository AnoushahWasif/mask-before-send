"""The real service for the browser test, with made-up names and a model that only repeats labels."""

import asyncio
import json
from functools import partial

import httpx
import uvicorn

from mask_before_send import RULES, mask
from mask_before_send.names import NameRecognizer
from mask_before_send.service.app import create_app
from mask_before_send.service.model import Ollama

PORT = 8766


class KnownNames:
    """Stands in for the 1 GB model."""

    def predict_entities(self, text, labels, threshold):
        return [
            {"start": at, "end": at + len(name)}
            for name in ("Ayesha Khan", "عائشہ خان")
            if (at := text.find(name)) >= 0
        ]


class Answer(httpx.AsyncByteStream):
    async def __aiter__(self):
        for piece in ("<b>Dear</b> [PER", "SON_1],\n", "call [PHONE", "_1] on Friday."):
            await asyncio.sleep(0.05)
            yield json.dumps({"message": {"content": piece}}).encode() + b"\n"
        yield b'{"done": true}\n'


app = create_app(
    "e2e-token",
    PORT,
    Ollama(
        "http://127.0.0.1:11434",
        "fake",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, stream=Answer())),
    ),
    hide=partial(mask, recognizers=(*RULES, NameRecognizer(KnownNames()))),
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT, access_log=False)
