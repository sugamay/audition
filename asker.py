"""Asks another agent a question over the Agent Chat Protocol and waits for its complete answer.

Handles agents that send "working on it…" notes before answering, late follow-up messages, and agents
that never answer. Shared by Pulse (tryouts, health checks) and the Trusted Desk (calling bought agents).
"""

import asyncio
import re
import time
from collections import defaultdict

from uagents import Context
from uagents_core.contrib.protocols.chat import ChatMessage

from config import QUESTION_TIMEOUT, REPLY_GRACE
from messages import ends_session, extract_text, text_message

LATE_REPLY_WINDOW = 1.5  # seconds after an answer during which extra messages still belong to it
# Short progress notes ("Running now, fetching the data… usually takes 10 s") aren't answers; keep waiting.
_PROGRESS = re.compile(r"\b(processing|thinking|working on|one moment|please wait|hang tight|give me a (sec|second|moment)"
                       r"|let me (check|look)|fetching|running|searching|loading|reading your message|looking (that|this|it) up"
                       r"|this (usually|may|might|will|should) take|on it|getting (the|your) )", re.I)


def _only_progress(texts: list[str]) -> bool:
    return all(len(t) < 240 and _PROGRESS.search(t) for t in texts)


class Asker:
    def __init__(self):
        self.inboxes: dict[str, asyncio.Queue] = {}  # one question in flight per target
        self.tested: set[str] = set()  # never auto-reply to these: two agents answering each other loop forever
        self.locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)  # replies can't say which question

    def busy(self, target: str) -> bool:
        return target in self.inboxes

    def deliver(self, sender: str, msg: ChatMessage) -> bool:
        """Routes a chat message to a waiting ask(). Returns False if nobody was waiting for this sender."""
        inbox = self.inboxes.get(sender)
        if inbox is None:
            return False
        inbox.put_nowait((extract_text(msg), ends_session(msg), time.monotonic()))
        return True

    async def ask(self, ctx: Context, target: str, question: str, timeout: float = QUESTION_TIMEOUT,
                  until_end: bool = False) -> dict:
        """until_end: keep collecting messages until one ends the session (our agents send "started…" first).
        Questions to the same target wait their turn: chat replies don't say which question they answer."""
        async with self.locks[target]:
            return await self._ask(ctx, target, question, timeout, until_end)

    async def _ask(self, ctx: Context, target: str, question: str, timeout: float, until_end: bool) -> dict:
        inbox: asyncio.Queue = asyncio.Queue()
        self.inboxes[target] = inbox
        self.tested.add(target)
        started = time.monotonic()
        deadline = started + timeout
        texts: list[str] = []
        first_at = None
        try:
            status = await ctx.send(target, text_message(question, new_session=True))
            if str(getattr(status.status, "value", status.status)).lower() == "failed":
                return {"answer": "", "latency": None, "status": "unreachable", "detail": status.detail}
            while until_end and (remaining := deadline - time.monotonic()) > 0:
                try:
                    text, ended, at = await asyncio.wait_for(inbox.get(), timeout=remaining)
                except asyncio.TimeoutError:
                    break
                if text:
                    texts.append(text)
                    first_at = first_at or at
                if ended:
                    break
            while not until_end and (remaining := deadline - time.monotonic()) > 0:
                still_waiting = not texts or _only_progress(texts)
                try:
                    text, ended, at = await asyncio.wait_for(
                        inbox.get(), timeout=remaining if still_waiting else min(REPLY_GRACE, remaining))
                except asyncio.TimeoutError:
                    if still_waiting:
                        continue
                    break
                if text:
                    texts.append(text)
                    first_at = first_at or at
                if ended and texts and not _only_progress(texts):
                    break
            # Absorb late follow-ups so they aren't credited to the next question.
            drain_until = time.monotonic() + LATE_REPLY_WINDOW
            while texts and not until_end and (left := drain_until - time.monotonic()) > 0:
                try:
                    text, _, _ = await asyncio.wait_for(inbox.get(), timeout=left)
                except asyncio.TimeoutError:
                    break
                if text:
                    texts.append(text)
        finally:
            self.inboxes.pop(target, None)
        answer = "\n".join(texts).strip()
        if not answer:
            return {"answer": "", "messages": [], "latency": None, "status": "timeout"}
        return {"answer": answer, "messages": texts, "latency": round(first_at - started, 2), "status": "answered"}
