import json
import logging
import threading
import time
from pathlib import Path

import httpx
import pytest
from conftest import mask_with_rules
from fastapi.testclient import TestClient

from mask_before_send import NamesNotAvailable
from mask_before_send.service.app import Limits, create_app
from mask_before_send.service.model import Ollama

PORT = 8765
HOME = f"http://127.0.0.1:{PORT}"
TOKEN = "a-token"
CNIC = "35202-0000000-0"
PHONE = "0300-0000000"
TEXT = f"CNIC {CNIC}, call {PHONE}"
HIDDEN = "CNIC [CNIC_1], call [PHONE_1]"


class FakeOllama(httpx.AsyncBaseTransport):
    """Answers with these pieces, and remembers what it was asked."""

    def __init__(self, *pieces, end=({"done": True, "done_reason": "stop"},), status=200):
        self.lines = [{"message": {"content": piece}, "done": False} for piece in pieces]
        self.lines += end
        self.status = status
        self.asked = []

    async def handle_async_request(self, request):
        self.asked.append(json.loads(await request.aread()))
        lines = "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in self.lines)
        return httpx.Response(self.status, text=lines)


@pytest.fixture
def start():
    opened = []

    def start(transport=None, hide=mask_with_rules, page=Path("none"), **limits):
        ollama = Ollama("http://127.0.0.1:11434", "test", transport=transport or FakeOllama("Hi"))
        app = create_app(TOKEN, PORT, ollama, hide=hide, limits=Limits(**limits), page=page)
        client = TestClient(app, base_url=HOME, headers={"Authorization": f"Bearer {TOKEN}"})
        client.__enter__()
        opened.append(client)
        return client

    yield start
    for client in opened:
        client.__exit__(None, None, None)


def hide(client, text=TEXT):
    response = client.post("/mask", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def chat(client, text=TEXT):
    response = client.post("/chat", json={"session": hide(client, text)["session"]})
    assert response.status_code == 200, response.text
    lines = [json.loads(line) for line in response.text.splitlines()]
    return "".join(line.get("text", "") for line in lines), lines[-1]


def test_hides_and_restores(start):
    client = start()
    hidden = hide(client)
    assert hidden["text"] == HIDDEN
    assert hidden["finds"][0] == {"kind": "PK_CNIC", "start": 5, "end": 20, "label": "[CNIC_1]"}
    assert CNIC not in json.dumps(hidden)
    body = {"session": hidden["session"], "text": "I called [PHONE_1], not [PHONE_2]."}
    assert client.post("/restore", json=body).json() == {
        "text": f"I called {PHONE}, not [PHONE_2]."
    }


def test_the_model_gets_the_text_that_was_shown_and_nothing_else(start):
    ollama = FakeOllama("Ok")
    chat(start(ollama))
    [asked] = ollama.asked
    assert [message["role"] for message in asked["messages"]] == ["system", "user"]
    assert asked["messages"][1]["content"] == HIDDEN
    assert CNIC not in json.dumps(asked) and PHONE not in json.dumps(asked)


def test_an_answer_with_labels_in_pieces_is_restored(start):
    client = start(FakeOllama("Call [PHO", "NE_", "1] about ", "[CNIC_1", "]."))
    assert chat(client) == (f"Call {PHONE} about {CNIC}.", {"done": True})


def test_an_answer_that_ends_inside_a_label_is_still_complete(start):
    """The held back end has to be passed on, or the last words disappear."""
    assert chat(start(FakeOllama("See [PHONE"))) == ("See [PHONE", {"done": True})


@pytest.mark.parametrize(
    ("end", "error"),
    [
        ((), "model_failed"),
        (({"error": f"bad {CNIC}"},), "model_failed"),
        (("not json",), "model_failed"),
        (("[1]",), "model_failed"),
        (({"message": {"content": 5}},), "model_failed"),
        (({"message": None},), "model_failed"),
        (({"done": True, "done_reason": "length"},), "too_long"),
    ],
)
def test_an_answer_that_breaks_off_says_so(start, end, error):
    text, last = chat(start(FakeOllama("Call [PHONE_1] [CN", end=end)))
    assert text == f"Call {PHONE} [CN"
    assert last["error"] == error
    assert CNIC not in last["message"]


@pytest.mark.parametrize(
    ("status", "error"), [(404, "no_model"), (500, "model_failed"), (302, "model_failed")]
)
def test_a_model_that_cannot_answer(start, status, error):
    client = start(FakeOllama(status=status))
    response = client.post("/chat", json={"session": hide(client)["session"]})
    assert (response.status_code, response.json()["error"]) == (502, error)


def test_ollama_not_running(start):
    def refuse(request):
        raise httpx.ConnectError("refused")

    client = start(httpx.MockTransport(refuse))
    response = client.post("/chat", json={"session": hide(client)["session"]})
    assert (response.status_code, response.json()["error"]) == (502, "no_ollama")


def test_an_endless_answer_is_cut_off(start):
    text, last = chat(start(FakeOllama(*["word "] * 50), answer_characters=100))
    assert (len(text), last["error"]) == (100, "too_long")


def test_nothing_is_returned_or_logged_when_hiding_fails(start, caplog):
    def fail(text, **_):
        raise ValueError(f"cannot read {text}")

    ollama = FakeOllama("Hi")
    with caplog.at_level(logging.DEBUG):
        response = start(ollama, hide=fail).post("/mask", json={"text": TEXT})
    assert (response.status_code, response.json()["error"]) == (500, "not_hidden")
    assert CNIC not in response.text + caplog.text
    assert "ValueError" in caplog.text
    assert ollama.asked == []


def test_says_when_names_cannot_be_found(start):
    def no_names(text, **_):
        raise NamesNotAvailable

    response = start(hide=no_names).post("/mask", json={"text": TEXT})
    assert (response.status_code, response.json()["error"]) == (503, "no_names")


def test_slow_hiding_is_refused_and_does_not_pile_up(start):
    release = threading.Event()
    began = []

    def slow(text, **_):
        began.append(text)
        release.wait(20)
        return mask_with_rules(text)

    client = start(hide=slow, mask_seconds=0.05, waiting=1)
    errors = [client.post("/mask", json={"text": TEXT}).json()["error"] for _ in range(2)]
    assert errors == ["too_slow", "busy"]
    roomy = start(hide=slow, mask_seconds=0.05, waiting=2)
    errors = [roomy.post("/mask", json={"text": TEXT}).json()["error"] for _ in range(4)]
    assert errors == ["too_slow"] * 4
    assert len(began) == 2, "a text that was given up on while waiting was still worked on"
    release.set()
    for _ in range(100):
        response = client.post("/mask", json={"text": TEXT})
        if response.status_code == 200:
            break
        time.sleep(0.02)
    assert response.json()["text"] == HIDDEN


def test_the_details_never_reach_the_log(start, caplog):
    with caplog.at_level(logging.DEBUG):
        client = start(FakeOllama("Call [PHONE_1]"))
        hidden = hide(client)
        chat(client)
        client.post("/restore", json={"session": hidden["session"], "text": "[CNIC_1]"})
        client.post("/restore", json={"session": hidden["session"], "text": [TEXT]})
    assert "PK_CNIC" in caplog.text
    for secret in (CNIC, PHONE, TOKEN, hidden["session"]):
        assert secret not in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        {"text": [CNIC]},
        {"text": TEXT, "recognizers": CNIC},
        {"txt": CNIC},
        {"text": ""},
        [CNIC],
        CNIC,
    ],
)
def test_a_bad_request_is_not_repeated_back(start, body):
    response = start().post("/mask", json=body)
    assert (response.status_code, response.json()["error"]) == (422, "not_understood")
    assert CNIC not in response.text


def test_a_lone_half_of_a_character_does_not_break_it(start):
    """JSON can carry half an emoji, which can't be written as UTF-8."""
    body = b'{"text": "\\ud83d ' + TEXT.encode() + b'"}'
    response = start().post("/mask", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code in (200, 422)
    assert CNIC not in response.text


def test_size_limits(start):
    client = start(characters=100)
    assert client.post("/mask", json={"text": "a" * 101}).json()["error"] == "too_large"
    assert client.post("/mask", json={"text": "ع" * 100}).status_code == 200
    assert client.post("/mask", json={"text": "a" * 5_000}).status_code == 413
    # Without a length up front.
    assert client.post("/mask", content=(b"a" * 500 for _ in range(10))).status_code == 413


def test_details_are_forgotten(start):
    client = start(keep_seconds=0)
    response = client.post(
        "/restore", json={"session": hide(client)["session"], "text": "[CNIC_1]"}
    )
    assert (response.status_code, response.json()["error"]) == (404, "forgotten")
    client = start(sessions=2)
    first, second, third = (hide(client)["session"] for _ in range(3))
    client.post("/forget", json={"session": second})

    def status(session):
        return client.post("/restore", json={"session": session, "text": ""}).status_code

    assert [status(first), status(second), status(third)] == [404, 404, 200]


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Authorization": ""}, 401),
        ({"Authorization": "Bearer wrong"}, 401),
        ({"Authorization": TOKEN}, 401),
        ({"Authorization": "Bearer é".encode()}, 401),
        ({"Host": "evil.example"}, 403),
        ({"Host": f"evil.example:{PORT}"}, 403),
        ({"Host": "127.0.0.1"}, 403),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),
        ({"Origin": "http://127.0.0.1:3000"}, 403),
        ({"Origin": HOME}, 200),
        ({"Host": f"localhost:{PORT}", "Origin": f"http://localhost:{PORT}"}, 200),
    ],
)
def test_who_may_use_it(start, headers, status):
    response = start().post("/mask", json={"text": TEXT}, headers=headers)
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("path", ["/docs", "/openapi.json", "/mask", "/../pyproject.toml"])
def test_nothing_else_to_look_at(start, path):
    response = start().get(path, headers={"Authorization": ""})
    assert response.status_code in (404, 405)


@pytest.fixture
def page(tmp_path):
    (tmp_path / "index.html").write_text("<title>Mask</title>")
    return tmp_path


def test_the_page_needs_no_token_but_the_right_host(start, page):
    client = start(page=page)
    response = client.get("/", headers={"Authorization": ""})
    assert (response.status_code, response.text) == (200, "<title>Mask</title>")
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 403
    assert client.post("/", headers={"Authorization": ""}).status_code == 401
    assert hide(client)["text"] == HIDDEN


def test_corrections(start):
    client = start()
    text = f"Sana 😀 says call {PHONE}, not {CNIC}. sana agrees, Sanaullah not."
    body = {"text": text, "also": [{"text": "Sana", "kind": "PERSON"}], "leave": [PHONE]}
    hidden = client.post("/mask", json=body).json()
    assert hidden["text"] == (
        f"[PERSON_1] 😀 says call {PHONE}, not [CNIC_1]. [PERSON_2] agrees, [PERSON_1]ullah not."
    )
    answer = {"session": hidden["session"], "text": "[PERSON_1], [PERSON_2]"}
    assert client.post("/restore", json=answer).json() == {"text": "Sana, sana"}


@pytest.mark.parametrize(
    "wrong",
    [
        {"also": [{"text": "a", "kind": "PERSON"}]},
        {"also": [{"text": "Sana", "kind": "LABEL_LOOKALIKE"}]},
        {"also": [{"text": "Sana"}]},
        {"also": [{"text": "Sana", "kind": "PERSON"}] * 101},
        {"leave": ["x"] * 101},
        {"leave": [5]},
    ],
)
def test_corrections_that_make_no_sense(start, wrong):
    response = start().post("/mask", json={"text": TEXT, **wrong})
    assert response.json()["error"] == "not_understood"


@pytest.mark.parametrize(
    ("url", "model"),
    [
        ("http://example.com:11434", "m"),
        ("http://192.168.1.5:11434", "m"),
        ("http://127.0.0.1.evil.example", "m"),
        ("http://127.0.0.1@evil.example", "m"),
        ("https://127.0.0.1:11434", "m"),
        ("http://127.0.0.1:11434/v1", "m"),
        ("127.0.0.1:11434", "m"),
        ("", "m"),
        ("http://127.0.0.1:11434", "big:cloud"),
        ("http://127.0.0.1:11434", "big:120b-cloud"),
    ],
)
def test_the_model_has_to_be_on_this_computer(url, model):
    with pytest.raises(ValueError):
        Ollama(url, model)


@pytest.mark.parametrize(
    "url", ["http://127.0.0.1:11434/", "http://localhost:1234", "http://[::1]:11434"]
)
def test_models_on_this_computer_are_fine(url):
    Ollama(url, "m")


def test_a_long_text_gets_room_in_the_model(start):
    ollama = FakeOllama("Ok")
    chat(start(ollama), "لفظ " * 4_000)
    assert ollama.asked[0]["truncate"] is False
    assert ollama.asked[0]["options"]["num_ctx"] >= 8_000 + 2_000
