"""The service on a real port, for what a test client can't show."""

import asyncio
import json
import threading
import time

import httpx
import pytest
import uvicorn
from conftest import mask_with_rules

from mask_before_send.service import start
from mask_before_send.service.app import create_app
from mask_before_send.service.model import Ollama


class SlowStream(httpx.AsyncByteStream):
    def __init__(self):
        self.go_on = threading.Event()
        self.closed = threading.Event()

    async def __aiter__(self):
        yield b'{"message": {"content": "Call [PHONE_1] now"}}\n'
        while not self.go_on.is_set():
            await asyncio.sleep(0.01)
        yield b'{"message": {"content": " or later"}, "done": true}\n'

    async def aclose(self):
        self.closed.set()


@pytest.fixture
def running():
    stream = SlowStream()
    transport = httpx.MockTransport(lambda _: httpx.Response(200, stream=stream))
    config = uvicorn.Config(lambda: None, host="127.0.0.1", port=0, log_config=None)
    socket = config.bind_socket()
    port = socket.getsockname()[1]
    ollama = Ollama("http://127.0.0.1:11434", "test", transport=transport)
    config.app = create_app("t", port, ollama, hide=mask_with_rules)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [socket]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    headers = {"Authorization": "Bearer t"}
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", headers=headers, trust_env=False, timeout=10
    ) as client:
        yield client, stream
    stream.go_on.set()
    server.should_exit = True
    thread.join(10)


def ask(client):
    session = client.post("/mask", json={"text": "call 0300-0000000"}).json()["session"]
    return client.stream("POST", "/chat", json={"session": session})


def test_the_answer_arrives_while_it_is_written(running):
    client, stream = running
    with ask(client) as response:
        lines = response.iter_lines()
        assert json.loads(next(lines)) == {"text": "Call 0300-0000000 now"}
        assert not stream.closed.is_set()
        stream.go_on.set()
        assert [json.loads(line) for line in lines] == [{"text": " or later"}, {"done": True}]


def test_closing_the_page_stops_the_model(running):
    client, stream = running
    with ask(client) as response:
        next(response.iter_lines())
    assert stream.closed.wait(5)


@pytest.mark.parametrize(
    "arguments",
    [["--port", "80"], ["--ollama", "http://example.com"], ["--model", "x:cloud"], ["--host", "0"]],
)
def test_unsafe_options_are_refused(arguments):
    with pytest.raises(SystemExit) as stopped:
        start.main([*arguments, "--without-names"])
    assert stopped.value.code == 2


def test_does_not_start_when_names_would_stay_visible(monkeypatch, capsys):
    def missing():
        raise start.NamesNotAvailable

    monkeypatch.setattr(start, "load_model", missing)
    monkeypatch.setattr(uvicorn, "run", lambda *_, **__: pytest.fail("it started"))
    assert start.main([]) == 1
    assert "--without-names" in capsys.readouterr().err


def test_only_listens_on_this_computer(monkeypatch, capsys):
    ran = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: ran.update(options))
    assert start.main(["--without-names"]) == 0
    assert (ran["host"], ran["access_log"]) == ("127.0.0.1", False)
    assert "NOT be hidden" in capsys.readouterr().out
