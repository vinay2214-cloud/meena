"""TwiML builders. Pure functions: no I/O and no request state."""

from twilio.twiml.voice_response import Connect, VoiceResponse

from app.content import FixedLines
from app.core.scenario import Scenario

LANGUAGE = "en-IN"


def greeting(lines: FixedLines, scenario: Scenario) -> str:
    """The disclosure, then Meena. One greeting, so her line can neither overtake it nor cut it."""
    return f"{lines.disclosure} {scenario.opening_line}"


def relay_twiml(public_host: str, lines: FixedLines, scenario: Scenario) -> str:
    """Connect the call to ConversationRelay; the disclosure plays first and in full."""
    connect = Connect(action=f"https://{public_host}/connect-action")
    noun = connect.conversation_relay(
        url=f"wss://{public_host}/ws/relay",
        language=LANGUAGE,
        tts_language=LANGUAGE,
        transcription_language=LANGUAGE,
        welcome_greeting=greeting(lines, scenario),
        welcome_greeting_interruptible="none",
        interruptible="any",
        interrupt_sensitivity="medium",
        dtmf_detection=True,
        application_reconnect=True,
    )
    noun.parameter(name="scenario", value=scenario.id)  # comes back in the setup message
    response = VoiceResponse()
    response.append(connect)
    return str(response)


def say_and_hangup_twiml(line: str) -> str:
    response = VoiceResponse()
    response.say(line, language=LANGUAGE)
    response.hangup()
    return str(response)


def hangup_twiml() -> str:
    response = VoiceResponse()
    response.hangup()
    return str(response)
