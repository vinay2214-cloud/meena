from xml.etree import ElementTree

from fastapi.testclient import TestClient

from app.content import load_fixed_lines
from app.core.scenario import load_scenarios
from app.infra.settings import Settings
from app.main import create_app
from tests.conftest import HOST, Sign

LINES = load_fixed_lines()
SCENARIOS = load_scenarios()


def _post(client: TestClient, sign: Sign, path: str, **params: str) -> ElementTree.Element:
    response = client.post(path, data=params, headers=sign(f"https://{HOST}{path}", params))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    return ElementTree.fromstring(response.text)  # noqa: S314 (our own output)


def test_connects_to_relay_with_disclosure(client: TestClient, sign: Sign) -> None:
    root = _post(client, sign, "/twiml", CallSid="CA0")
    assert [child.tag for child in root] == ["Connect"]
    connect = root[0]
    assert connect.attrib == {"action": f"https://{HOST}/connect-action"}
    relay = connect[0]
    assert relay.tag == "ConversationRelay"
    assert "action" not in relay.attrib
    assert relay.attrib["url"] == f"wss://{HOST}/ws/relay"
    assert relay.attrib["welcomeGreeting"] == f"{LINES.disclosure} {SCENARIOS['S1'].opening_line}"
    assert [child.attrib for child in relay] == [{"name": "scenario", "value": "S1"}]
    assert relay.attrib["welcomeGreetingInterruptible"] == "none"
    assert relay.attrib["interruptible"] == "any"
    assert relay.attrib["interruptSensitivity"] == "medium"
    assert relay.attrib["dtmfDetection"] == "true"
    assert relay.attrib["applicationReconnect"] == "true"


def test_the_chosen_scenario_opens_the_call(client: TestClient, sign: Sign) -> None:
    relay = _post(client, sign, "/twiml", CallSid="CA0", scenario="S3")[0][0]
    assert relay.attrib["welcomeGreeting"].endswith(SCENARIOS["S3"].opening_line)
    assert relay[0].attrib["value"] == "S3"


def test_kill_switch_speaks_then_hangs_up(settings: Settings, sign: Sign) -> None:
    killed = settings.model_copy(update={"kill_switch": True})
    with TestClient(create_app(killed)) as client:
        root = _post(client, sign, "/twiml", CallSid="CA0")
    assert [child.tag for child in root] == ["Say", "Hangup"]
    assert root[0].text == LINES.demo_busy


def test_failed_session_is_never_silent(client: TestClient, sign: Sign) -> None:
    root = _post(client, sign, "/connect-action", SessionStatus="failed")
    assert [child.tag for child in root] == ["Say", "Hangup"]
    assert root[0].text == LINES.system_trouble


def test_caller_hang_up_just_hangs_up(client: TestClient, sign: Sign) -> None:
    root = _post(client, sign, "/connect-action", SessionStatus="completed")
    assert [child.tag for child in root] == ["Hangup"]


def test_server_ended_session_speaks_closing_line(client: TestClient, sign: Sign) -> None:
    for handoff in ('{"reason": "time_limit"}', '{"reason": "idle"}', "not json", ""):
        root = _post(client, sign, "/connect-action", SessionStatus="ended", HandoffData=handoff)
        assert [child.tag for child in root] == ["Say", "Hangup"]
        assert root[0].text == LINES.time_close


def test_connect_action_speaks_the_pause_line_after_a_pause(client: TestClient, sign: Sign) -> None:
    handoff = '{"reason": "pause"}'
    root = _post(client, sign, "/connect-action", SessionStatus="ended", HandoffData=handoff)
    assert root[0].text == LINES.pause_exit and root[1].tag == "Hangup"


def test_nothing_is_said_after_meenas_own_goodbye(client: TestClient, sign: Sign) -> None:
    handoff = '{"reason": "meena_ended"}'
    root = _post(client, sign, "/connect-action", SessionStatus="ended", HandoffData=handoff)
    assert [child.tag for child in root] == ["Hangup"]
