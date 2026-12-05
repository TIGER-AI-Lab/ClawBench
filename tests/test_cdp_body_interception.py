"""Exercise the runtime CDP loop without a browser or runtime dependencies."""

import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def server(monkeypatch):
    class FakeApp:
        def __init__(self, **kwargs):
            pass

        def __getattr__(self, name):
            return lambda *args, **kwargs: lambda func: func

    fastapi = types.ModuleType("fastapi")
    setattr(fastapi, "FastAPI", FakeApp)
    setattr(fastapi, "WebSocket", type("WebSocket", (), {}))
    setattr(
        fastapi, "WebSocketDisconnect", type("WebSocketDisconnect", (Exception,), {})
    )
    responses = types.ModuleType("fastapi.responses")
    setattr(responses, "HTMLResponse", type("HTMLResponse", (), {}))
    setattr(responses, "JSONResponse", type("JSONResponse", (), {}))
    websocket = types.ModuleType("websocket")
    setattr(websocket, "create_connection", lambda *args: None)
    monkeypatch.setitem(sys.modules, "fastapi", fastapi)
    monkeypatch.setitem(sys.modules, "fastapi.responses", responses)
    monkeypatch.setitem(sys.modules, "websocket", websocket)
    path = (
        Path(__file__).resolve().parents[1]
        / "src/clawbench/runtime/runtime-server/server.py"
    )
    spec = importlib.util.spec_from_file_location("runtime_server_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("request_data", "reply", "expected", "captured", "network_id"),
    [
        (
            {"postData": '{"op":"submit"}'},
            {"postData": '{"op":"submit"}'},
            "Fetch.failRequest",
            True,
            "network-id",
        ),
        (
            {"hasPostData": True},
            {"postData": '{"op":"submit"}'},
            "Fetch.failRequest",
            True,
            "network-id",
        ),
        (
            {"hasPostData": True, "postData": '{"op":"incomplete'},
            {"postData": '{"op":"submit"}'},
            "Fetch.failRequest",
            True,
            "network-id",
        ),
        (
            {"hasPostData": True},
            {"postData": '{"op":"search"}'},
            "Fetch.continueRequest",
            False,
            "network-id",
        ),
        (
            {"hasPostData": True},
            {"postData": "eyJvcCI6InN1Ym1pdCJ9", "base64Encoded": True},
            "Fetch.failRequest",
            True,
            "network-id",
        ),
        (
            {"hasPostData": True},
            {"error": "unavailable"},
            "Fetch.failRequest",
            False,
            "network-id",
        ),
        ({"hasPostData": True}, None, "Fetch.failRequest", False, None),
        (
            {
                "hasPostData": True,
                "headers": {"Content-Type": "multipart/form-data; boundary=x"},
            },
            None,
            "Fetch.failRequest",
            False,
            "network-id",
        ),
        ({}, None, "Fetch.continueRequest", False, "network-id"),
    ],
)
def test_body_interception(
    server, monkeypatch, tmp_path, request_data, reply, expected, captured, network_id
):
    request = {"url": "https://example.com/graphql", "method": "POST", **request_data}
    paused = {
        "method": "Fetch.requestPaused",
        "sessionId": "session",
        "params": {
            "requestId": "fetch-id",
            "networkId": network_id,
            "request": request,
        },
    }

    class Socket:
        def __init__(self):
            self.messages = [paused]
            self.sent = []

        def send(self, raw):
            command = json.loads(raw)
            self.sent.append(command)
            if command["method"] == "Network.getRequestPostData":
                response = {"id": command["id"], "sessionId": "session"}
                response.update(
                    {"error": {"message": reply["error"]}}
                    if "error" in reply
                    else {"result": reply}
                )
                self.messages.append(response)

        def recv(self):
            if not self.messages:
                raise EOFError
            return json.dumps(self.messages.pop(0))

        def close(self):
            pass

    socket = Socket()
    monkeypatch.setattr(server, "CDP_URL", "ws://example")
    monkeypatch.setattr(server.websocket, "create_connection", lambda *_: socket)
    monkeypatch.setattr(server, "REQUESTS_FILE", tmp_path / "requests.jsonl")
    monkeypatch.setattr(server, "ACTIONS_FILE", tmp_path / "actions.jsonl")
    monkeypatch.setattr(server, "INTERCEPTION_FILE", tmp_path / "interception.json")
    monkeypatch.setattr(server.urllib.request, "urlopen", lambda *_: None)
    server.start_cdp_handler("example.com/graphql", "POST", {"op": "submit"})

    actions = [c for c in socket.sent if c["method"].startswith("Fetch.")]
    assert [c["method"] for c in actions] == [expected]
    assert (tmp_path / "interception.json").exists() is captured
    if captured:
        data = json.loads((tmp_path / "interception.json").read_text())
        assert data["request"]["body"] == {"op": "submit"}
    if reply is not None:
        retrieval = next(
            c for c in socket.sent if c["method"] == "Network.getRequestPostData"
        )
        assert retrieval["params"] == {"requestId": "network-id"}
        assert retrieval["sessionId"] == "session"
