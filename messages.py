"""Messages the three Audition agents send each other, plus chat helpers."""

from datetime import datetime, timezone
from uuid import uuid4

from uagents import Model
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    StartSessionContent,
    TextContent,
)


class StartAudition(Model):
    """Casting Director -> Examiner: run a tryout on these candidates."""

    audition_id: str
    pack: str
    candidates: list[str]
    reply_to: str


class ExamResults(Model):
    """Examiner -> Judge: raw answers, timings and the questions asked."""

    audition_id: str
    pack: str
    reply_to: str
    results_json: str


class AuditionReport(Model):
    """Judge -> Casting Director: scored results."""

    audition_id: str
    report_json: str


def text_message(text: str, end_session: bool = False, new_session: bool = False) -> ChatMessage:
    # new_session tells stateful agents this is a fresh question, not an update to the last one.
    content = [StartSessionContent(type="start-session")] if new_session else []
    content.append(TextContent(type="text", text=text))
    if end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content)


def ack(msg: ChatMessage) -> ChatAcknowledgement:
    return ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id)


def extract_text(msg: ChatMessage) -> str:
    return "\n".join(c.text for c in msg.content if isinstance(c, TextContent)).strip()


def ends_session(msg: ChatMessage) -> bool:
    return any(isinstance(c, EndSessionContent) for c in msg.content)


def short(address: str) -> str:
    return f"{address[:10]}…{address[-4:]}" if len(address) > 16 else address
