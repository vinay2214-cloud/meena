"""TwiML builders. Pure functions: no I/O and no request state."""

from twilio.twiml.voice_response import Connect, VoiceResponse

LANGUAGE = "en-IN"


def relay_twiml(public_host: str, disclosure: str) -> str:
    """Connect the call to ConversationRelay; the disclosure plays first and in full."""
    connect = Connect(action=f"https://{public_host}/connect-action")
    connect.conversation_relay(
        url=f"wss://{public_host}/ws/relay",
        language=LANGUAGE,
        tts_language=LANGUAGE,
        transcription_language=LANGUAGE,
        welcome_greeting=disclosure,
        welcome_greeting_interruptible="none",
        interruptible="any",
        interrupt_sensitivity="medium",
        dtmf_detection=True,
        application_reconnect=True,
    )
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
