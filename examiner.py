"""Pulse (the Examiner): uptime alerts for any agent, and the tryout runner behind Answer Key.

Standalone: `watch agent1q…` checks an agent on a schedule and messages you when it stops answering
or comes back; `status` reports uptime and response times.
Inside Answer Key: gives every candidate the same hidden questions at once and records answers and timing.
"""

import asyncio
import json
import re
import statistics
import time
from datetime import datetime

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import agentverse
import packs
from base import ADDRESS_RE, make_agent
from config import PULSE_FILE, QUESTION_TIMEOUT, REPLY_GRACE
from messages import ExamResults, StartAudition, ack, ends_session, extract_text, short, text_message

NAME = "Pulse: uptime alerts for agents"
LATE_REPLY_WINDOW = 1.5  # seconds after an answer during which extra messages still belong to it
DEFAULT_EVERY_MIN, MIN_EVERY_MIN = 5, 2
DOWN_AFTER = 2  # missed checks in a row before alerting
PING_PROMPT = "Hi! Quick health check from Pulse. Reply with anything."
# Short progress notes ("Running now, fetching the data… usually takes 10 s") aren't answers; keep waiting.
_PROGRESS = re.compile(r"\b(processing|thinking|working on|one moment|please wait|hang tight|give me a (sec|second|moment)"
                       r"|let me (check|look)|fetching|running|searching|loading|reading your message|looking (that|this|it) up"
                       r"|this (usually|may|might|will|should) take|on it|getting (the|your) )", re.I)


def _only_progress(texts: list[str]) -> bool:
    return all(len(t) < 240 and _PROGRESS.search(t) for t in texts)
HELP = """💓 Pulse: is your agent still up?
• watch agent1q…: I check it every 5 min and message you the moment it stops answering, and when it's back
• watch agent1q… every 2 min prompt: <your test prompt>: custom interval and test message
• status: uptime, response times and last check for everything you watch
• unwatch agent1q…
• agent1q…: one-time check of whether it answers, and how fast
Watch your own agent before judging, and the agents you bought."""


def _clock(epoch: float) -> str:
    return datetime.fromtimestamp(epoch).strftime("%-I:%M %p")


def _load_watches() -> dict:
    try:
        return json.loads(PULSE_FILE.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def build_examiner(judge_address: str, local: bool = False) -> Agent:
    agent = make_agent(NAME, "EXAMINER", local, "examiner.md",
                       "Uptime alerts for any agent: watch agent1q… and I message you the moment it stops answering. "
                       "Also runs Answer Key's blind tryouts.",
                       initials="P", color="e11d48", handle="pulseuptime")
    inboxes: dict[str, asyncio.Queue] = {}  # one question in flight per candidate
    tested: set[str] = set()  # never auto-reply to agents we've tested: two agents answering each other loop forever
    help_sent: dict[str, float] = {}
    watches: dict[str, dict] = {} if local else _load_watches()
    checking: set[str] = set()
    chat = Protocol(spec=chat_protocol_spec)
    exam = Protocol(name="audition-exam", version="0.1.0")

    def save_watches():
        if not local:
            PULSE_FILE.write_text(json.dumps(watches, indent=1))

    async def ask(ctx: Context, candidate: str, question: str) -> dict:
        inbox: asyncio.Queue = asyncio.Queue()
        inboxes[candidate] = inbox
        tested.add(candidate)
        started = time.monotonic()
        deadline = started + QUESTION_TIMEOUT
        texts: list[str] = []
        first_at = None
        try:
            status = await ctx.send(candidate, text_message(question, new_session=True))
            if str(getattr(status.status, "value", status.status)).lower() == "failed":
                return {"answer": "", "latency": None, "status": "unreachable", "detail": status.detail}
            while (remaining := deadline - time.monotonic()) > 0:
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

    async def check_watch(ctx: Context, target: str) -> dict | None:
        """One scheduled health check. Alerts every owner when the agent goes down or comes back."""
        watch = watches.get(target)
        if watch is None or target in checking or target in inboxes:
            return None
        checking.add(target)
        try:
            result = await ask(ctx, target, watch["prompt"])
        finally:
            checking.discard(target)
        ok, now = result["status"] == "answered", time.time()
        watch["last_check"] = now
        watch["history"] = (watch["history"] + [[now, ok, result.get("latency")]])[-500:]
        alert = None
        if ok:
            if watch["state"] == "down":
                alert = f"🟢 BACK UP: {watch['label']} is answering again ({result['latency']:.1f}s)."
            watch["state"], watch["fails"] = "up", 0
        else:
            watch["fails"] += 1
            if watch["fails"] >= DOWN_AFTER and watch["state"] != "down":
                watch["state"] = "down"
                alert = (f"🔴 DOWN: {watch['label']} missed {watch['fails']} checks in a row "
                         f"(last at {_clock(now)}). Restart it before anyone tries it!")
        save_watches()
        for owner in watch["owners"] if alert else []:
            await ctx.send(owner, text_message(alert, end_session=True))
        return result

    def status_line(target: str, watch: dict) -> str:
        answered = [h for h in watch["history"] if h[1]]
        total = len(watch["history"])
        latencies = [h[2] for h in answered if h[2] is not None]
        icon = {"up": "🟢", "down": "🔴"}.get(watch["state"], "⚪")
        uptime = f"{len(answered)}/{total} checks answered ({100 * len(answered) // total}%)" if total else "no checks yet"
        speed = f", median {statistics.median(latencies):.1f}s" if latencies else ""
        last = f", last check {_clock(watch['last_check'])}" if watch.get("last_check") else ""
        return f"{icon} {watch['label']}: {uptime}{speed}{last}, every {watch['every'] // 60} min"

    async def handle_command(ctx: Context, sender: str, text: str) -> str | None:
        lower, targets = text.lower(), ADDRESS_RE.findall(text)
        if lower.startswith(("unwatch", "stop")) and targets:
            for target in targets:
                if target in watches and sender in watches[target]["owners"]:
                    watches[target]["owners"].remove(sender)
                    if not watches[target]["owners"]:
                        del watches[target]
            save_watches()
            return f"Stopped watching {', '.join(short(t) for t in targets)}."
        if "watch" in lower and targets:
            every = re.search(r"every\s+(\d+)\s*min", lower)
            every_min = max(MIN_EVERY_MIN, int(every.group(1))) if every else DEFAULT_EVERY_MIN
            prompt = re.search(r"prompt\s*[:=]\s*(.+)$", text, re.I | re.S)
            lines = []
            for target in targets[:3]:
                watch = watches.setdefault(target, {"owners": [], "history": [], "state": "unknown", "fails": 0})
                if sender not in watch["owners"]:
                    watch["owners"].append(sender)
                watch.update(every=every_min * 60, prompt=prompt.group(1).strip() if prompt else PING_PROMPT,
                             label=await asyncio.to_thread(agentverse.label, target) or short(target))
                result = await check_watch(ctx, target)
                first = (f"answered in {result['latency']:.1f}s" if result and result["status"] == "answered"
                         else "didn't answer the first check")
                lines.append(f"💓 Watching {watch['label']} every {every_min} min. First check: {first}.")
            save_watches()
            return "\n".join(lines) + "\nI'll message you if it goes down or comes back. Say “status” anytime."
        if "status" in lower:
            mine = {t: w for t, w in watches.items() if sender in w["owners"]}
            if not mine:
                return "You're not watching any agents yet. Send: watch agent1q…"
            return "💓 Pulse status\n" + "\n".join(status_line(t, w) for t, w in mine.items())
        if targets:
            result = await ask(ctx, targets[0], "Hi! In one sentence, what can you do?")
            if result["status"] == "answered":
                return f"✅ {short(targets[0])} answered in {result['latency']:.1f}s:\n“{result['answer'][:300]}”"
            return f"💤 {short(targets[0])} didn't answer within {QUESTION_TIMEOUT:.0f}s ({result['status']})."
        return None

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ack(msg))
        inbox = inboxes.get(sender)
        if inbox is not None:  # a candidate answering a tryout or health check
            inbox.put_nowait((extract_text(msg), ends_session(msg), time.monotonic()))
            return
        if sender in tested:  # late replies from agents we've checked: never answer them, or we'd loop
            ctx.logger.info(f"ignored late message from {short(sender)}")
            return
        reply = await handle_command(ctx, sender, extract_text(msg))
        if reply is None:  # help at most once a minute per sender
            if time.monotonic() - help_sent.get(sender, -1e9) < 60:
                return
            help_sent[sender] = time.monotonic()
            reply = HELP
        await ctx.send(sender, text_message(reply, end_session=True))

    @agent.on_interval(period=30.0)
    async def run_due_checks(ctx: Context):
        now = time.time()
        for target, watch in list(watches.items()):
            if now - watch.get("last_check", 0) >= watch["every"]:
                asyncio.get_running_loop().create_task(check_watch(ctx, target))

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
