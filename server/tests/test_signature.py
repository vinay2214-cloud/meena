import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.conftest import HOST, Sign

PARAMS = {"CallSid": "CA0", "Digits": "", "SessionStatus": "ended"}
WSS = f"wss://{HOST}/ws/relay"


@pytest.mark.parametrize("path", ["/twiml", "/connect-action"])
class TestWebhooks:
    def test_rejects_missing_signature(self, client: TestClient, path: str) -> None:
        response = client.post(path, data=PARAMS)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "INVALID_SIGNATURE"

    def test_rejects_wrong_token(self, client: TestClient, sign: Sign, path: str) -> None:
        headers = sign(f"https://{HOST}{path}", PARAMS, token="not-the-token")
        assert client.post(path, data=PARAMS, headers=headers).status_code == 403

    def test_rejects_tampered_params(self, client: TestClient, sign: Sign, path: str) -> None:
        headers = sign(f"https://{HOST}{path}", PARAMS)
        tampered = PARAMS | {"CallSid": "CA1"}
        assert client.post(path, data=tampered, headers=headers).status_code == 403

    def test_accepts_valid_signature(self, client: TestClient, sign: Sign, path: str) -> None:
        headers = sign(f"https://{HOST}{path}", PARAMS)
        assert client.post(path, data=PARAMS, headers=headers).status_code == 200

    def test_query_string_is_signed(self, client: TestClient, sign: Sign, path: str) -> None:
        headers = sign(f"https://{HOST}{path}?a=1", PARAMS)
        assert client.post(f"{path}?a=1", data=PARAMS, headers=headers).status_code == 200
        assert client.post(f"{path}?a=2", data=PARAMS, headers=headers).status_code == 403


def test_handshake_rejects_missing_signature(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/relay"):
        pass


def test_handshake_rejects_wrong_token(client: TestClient, sign: Sign) -> None:
    headers = sign(WSS, token="not-the-token")
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws/relay", headers=headers),
    ):
        pass


def test_handshake_rejects_unsigned_query_string(client: TestClient, sign: Sign) -> None:
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws/relay?x=1", headers=sign(WSS)),
    ):
        pass


def test_handshake_query_string_is_signed(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay?x=1", headers=sign(f"{WSS}?x=1")):
        pass


@pytest.mark.parametrize("url", [WSS, f"{WSS}/"])
def test_handshake_accepts_valid_signature(client: TestClient, sign: Sign, url: str) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(url)):
        pass
