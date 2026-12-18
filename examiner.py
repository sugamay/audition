"""Examiner: gives every candidate the same hidden questions at once and records answers and timing."""

import asyncio
import json
import re
import time

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import packs
from base import ADDRESS_RE, make_agent
from config import QUESTION_TIMEOUT, REPLY_GRACE
from messages import ExamResults, StartAudition, ack, ends_session, extract_text, short, text_message

# Replies like "Thinking..." aren't answers; keep waiting for the real one.
LATE_REPLY_WINDOW = 1.5  # seconds after an answer during which extra messages still belong to it
_STATUS_ONLY = re.compile(r"^\W*(processing|thinking|working on it|one moment|please wait|let me (check|look)|"
                          r"fetching|searching|looking (that|this|it) up)\b[^\n]{0,60}$", re.I)


def build_examiner(judge_address: str, local: bool = False) -> Agent:
    agent = make_agent("audition-examiner", "EXAMINER", local, "examiner.md",
                       "Runs blind tryouts: sends every candidate agent the same hidden questions and records answers.")
    inboxes: dict[str, asyncio.Queue] = {}  # one question in flight per candidate
    tested: set[str] = set()  # never auto-reply to agents we've tested: two agents answering each other loop forever
    last_unsolicited_reply: dict[str, float] = {}
    chat = Protocol(spec=chat_protocol_spec)
    exam = Protocol(name="audition-exam", version="0.1.0")

    async def ask(ctx: Context, candidate: str, question: str) -> dict:
        inbox: asyncio.Queue = asyncio.Queue()
        inboxes[candidate] = inbox
        tested.add(candidate)
        started = time.monotonic()
        deadline = started + QUESTION_TIMEOUT
        texts: list[str] = []
        first_at = None
        try:
            status = await ctx.send(candidate, text_message(question))
            if str(getattr(status.status, "value", status.status)).lower() == "failed":
                return {"answer": "", "latency": None, "status": "unreachable", "detail": status.detail}
            while (remaining := deadline - time.monotonic()) > 0:
                still_waiting = not texts or _STATUS_ONLY.match(" ".join(texts))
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
                if ended and texts and not _STATUS_ONLY.match(" ".join(texts)):
                    break
            # Absorb late follow-ups so they aren't credited to the next question.
            drain_until = time.monotonic() + LATE_REPLY_WINDOW
            while texts and (left := drain_until - time.monotonic()) > 0:
                try:
                    text, _, _ = await asyncio.wait_for(inbox.get(), timeout=left)
                except asyncio.TimeoutError:
                    break
                if text:
                    texts.append(text)
        finally:
            inboxes.pop(candidate, None)
        answer = "\n".join(texts).strip()
        if not answer:
            return {"answer": "", "latency": None, "status": "timeout"}
        return {"answer": answer, "latency": round(first_at - started, 2), "status": "answered"}

    async def examine(ctx: Context, candidate: str, questions: list[packs.Question]) -> list[dict]:
        rows = []
        for i, q in enumerate(questions):
            rows.append({"qid": q.qid, **await ask(ctx, candidate, q.text)})
            if i == 0 and rows[0]["status"] != "answered":  # no-show: don't make everyone wait 4x
                rows += [{"qid": later.qid, "answer": "", "latency": None, "status": "skipped"}
                         for later in questions[1:]]
                break
        return rows

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ack(msg))
        inbox = inboxes.get(sender)
        if inbox is not None:  # a candidate answering a tryout question
            inbox.put_nowait((extract_text(msg), ends_session(msg), time.monotonic()))
            return
        if sender in tested or time.monotonic() - last_unsolicited_reply.get(sender, -1e9) < 60:
            ctx.logger.info(f"ignored late or repeated message from {short(sender)}")
            return
        last_unsolicited_reply[sender] = time.monotonic()
        targets = ADDRESS_RE.findall(extract_text(msg))
        if not targets:
            await ctx.send(sender, text_message(
                "I'm the Audition Examiner. Send me an agent address (agent1q…) and I'll check whether it "
                "answers and how fast. For a full tryout with scores, chat with the Audition Casting Director.",
                end_session=True))
            return
        result = await ask(ctx, targets[0], "Hi! In one sentence, what can you do?")
        if result["status"] == "answered":
            reply = (f"✅ {short(targets[0])} answered in {result['latency']:.1f}s:\n"
                     f"“{result['answer'][:300]}”")
        else:
            reply = f"💤 {short(targets[0])} didn't answer within {QUESTION_TIMEOUT:.0f}s ({result['status']})."
        await ctx.send(sender, text_message(reply, end_session=True))

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    @exam.on_message(StartAudition)
    async def on_start(ctx: Context, sender: str, req: StartAudition):
        questions = packs.make_questions(req.pack)
        ctx.logger.info(f"Audition {req.audition_id}: {len(req.candidates)} candidates, pack={req.pack}")
        answers = await asyncio.gather(*(examine(ctx, c, questions) for c in req.candidates))
        payload = {"questions": [q.as_dict() for q in questions], "answers": dict(zip(req.candidates, answers))}
        await ctx.send(judge_address, ExamResults(audition_id=req.audition_id, pack=req.pack,
                                                  reply_to=req.reply_to, results_json=json.dumps(payload)))

    agent.include(chat, publish_manifest=True)
    agent.include(exam)
    return agent
