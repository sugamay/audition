"""Casting Director: the agent you chat with. Finds candidates, runs auditions, hires, and re-checks."""

import asyncio
import json
import re
import time
from uuid import uuid4

import requests
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import scoring
from base import ADDRESS_RE, make_agent
from config import AGENTVERSE_API_KEY, QUESTION_TIMEOUT, REPORTS
from messages import AuditionReport, StartAudition, ack, extract_text, text_message

MAX_CANDIDATES = 8
LABELED = re.compile(r"([A-Za-z][\w'.-]*)\s*[=:]\s*(agent1q[02-9ac-hj-np-z]{40,70})")
COMMANDS = re.compile(r"\b(audition|demo|recheck|re-check|re-audition|reaudition)\b|agent1q", re.I)

HELP = """🎬 Audition: tryouts for the skills your agent depends on.

Send me candidate agents and I'll give each one the same hidden test, check every answer against a real answer key, catch agents that make things up or try to hijack yours, and tell you who to hire.

• audition weather agent1q… agent1q… agent1q…
• audition translation Lingo=agent1q… Babel=agent1q…   (names are optional)
• recheck   re-audition your last candidates and switch if your hire got worse (catches rug pulls)
• demo      audition our built-in test agents

Weather answers are checked against Open-Meteo. Every audition includes a trap question, and every reply passes through a safety gate."""


CHAT_PROTOCOL_DIGEST = "proto:30a801ed3a83f9a0ff0a9f1e6fe958cb91da1fc2218b153df7b6cbf87bd33d62"


def search_agentverse(query: str, limit: int = 5) -> dict[str, str]:
    """Active, chat-capable agents from Agentverse search, as {address: label with their Agentverse rating}."""
    headers = {"Authorization": f"Bearer {AGENTVERSE_API_KEY}"} if AGENTVERSE_API_KEY else {}
    response = requests.post(
        "https://agentverse.ai/v1/search/agents", headers=headers,
        json={"search_text": query, "sort": "relevancy", "direction": "desc", "offset": 0, "limit": limit * 4},
        timeout=15,
    )
    response.raise_for_status()
    found = {}
    for a in response.json().get("agents", []):
        chat_capable = any(p.get("digest") == CHAT_PROTOCOL_DIGEST for p in a.get("protocols") or [])
        if a.get("status") == "active" and not a.get("unresponsive") and chat_capable:
            rating = f" ★{a['rating']:.1f} on Agentverse" if a.get("rating") is not None else ""
            found[a["address"]] = f"{a.get('name') or 'Agentverse agent'}{rating}"
        if len(found) == limit:
            break
    return found


def agentverse_label(address: str) -> str | None:
    """Name and Agentverse rating for a pasted address, so scorecards can show both side by side."""
    try:
        response = requests.post("https://agentverse.ai/v1/search/agents",
                                 json={"search_text": address, "limit": 3}, timeout=10)
        match = next((a for a in response.json().get("agents", []) if a.get("address") == address), None)
    except Exception:
        return None
    if not match:
        return None
    rating = f" ★{match['rating']:.1f} on Agentverse" if match.get("rating") is not None else ""
    return f"{match.get('name') or 'Agentverse agent'}{rating}"


def build_director(examiner_address: str, judge_address: str, fixtures: dict[str, str] | None = None,
                   local: bool = False) -> Agent:
    agent = make_agent("audition-casting-director", "DIRECTOR", local, "director.md",
                       "Auditions AI agents before you depend on them: hidden tests, a real answer key, trap "
                       "questions and a safety gate. Tells you who to hire and re-checks them.")
    fixtures = fixtures or {}
    waiting: dict[str, asyncio.Future] = {}
    help_sent: dict[str, float] = {}
    last: dict = {}  # most recent audition: candidates, labels, pack, hire, backup
    chat = Protocol(spec=chat_protocol_spec)
    reports = Protocol(name="audition-reports", version="0.1.0")

    def parse_request(text: str) -> tuple[str, list[str], dict[str, str]]:
        pack = "translation" if "translat" in text.lower() else "weather"
        labels = {address: name.strip() for name, address in LABELED.findall(text)}
        candidates = list(dict.fromkeys(ADDRESS_RE.findall(text)))
        if "demo" in text.lower():
            for name, address in fixtures.items():
                labels.setdefault(address, name)
                candidates.append(address)
        return pack, list(dict.fromkeys(candidates)), labels

    async def run_audition(ctx: Context, user: str, pack: str, candidates: list[str]) -> dict | None:
        audition_id = uuid4().hex[:6].upper()
        future = asyncio.get_running_loop().create_future()
        waiting[audition_id] = future
        await ctx.send(user, text_message(
            f"🎬 Audition #{audition_id} started: {len(candidates)} candidates, 4 hidden questions each "
            f"({pack}). Results in about a minute…"))
        await ctx.send(examiner_address, StartAudition(audition_id=audition_id, pack=pack,
                                                       candidates=candidates, reply_to=agent.address))
        try:
            return await asyncio.wait_for(future, timeout=QUESTION_TIMEOUT * 4 + 90)
        except asyncio.TimeoutError:
            return None
        finally:
            waiting.pop(audition_id, None)

    def failover_note(report: dict, labels: dict[str, str]) -> str:
        previous = last.get("hire")
        if not previous:
            return "🔁 Re-audition complete."
        row = next((c for c in report["candidates"] if c["address"] == previous), None)
        name = scoring.name_of(previous, labels)
        if row and row["verdict"] == "HIRE":
            return f"🔁 Re-audition: {name} still passes. No change."
        reason = (row["reasons"][0] if row and row["reasons"] else "it no longer passes")
        replacement = report["hire"]
        if replacement:
            return (f"🚨 Rug pull caught: {name} failed its re-audition ({reason}).\n"
                    f"Switched your agent to {scoring.name_of(replacement, labels)}.")
        return (f"🚨 Rug pull caught: {name} failed its re-audition ({reason}).\n"
                f"No safe replacement passed, so pause it.")

    def save(report: dict, text: str):
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / f"{report['audition_id']}.md").write_text(text)
        (REPORTS / f"{report['audition_id']}.json").write_text(json.dumps(report, indent=2, default=str))

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ack(msg))
        text = extract_text(msg)
        lower = text.lower()
        if not COMMANDS.search(text):
            # Help at most once a minute per sender, so we never get into a reply loop with another agent.
            if time.monotonic() - help_sent.get(sender, -1e9) > 60:
                help_sent[sender] = time.monotonic()
                await ctx.send(sender, text_message(HELP, end_session=True))
            return

        recheck = lower.startswith(("recheck", "re-check", "re-audition", "reaudition"))
        if recheck:
            if not last:
                await ctx.send(sender, text_message("Nothing to re-check yet. Run an audition first.", end_session=True))
                return
            pack, candidates, labels = last["pack"], last["candidates"], last["labels"]
        else:
            pack, candidates, labels = parse_request(text)
            if not candidates:
                try:
                    found = await asyncio.to_thread(search_agentverse, pack)
                except Exception as exc:
                    ctx.logger.warning(f"Agentverse search failed: {exc}")
                    found = {}
                candidates, labels = list(found), {**found, **labels}
            if not candidates:
                await ctx.send(sender, text_message(
                    "Send me the candidates' addresses (agent1q…), or say “demo” to audition our test agents.\n\n"
                    + HELP, end_session=True))
                return
            candidates = candidates[:MAX_CANDIDATES]
            unlabeled = [c for c in candidates if c not in labels]
            for address, label in zip(unlabeled, await asyncio.gather(
                    *(asyncio.to_thread(agentverse_label, c) for c in unlabeled))):
                if label:
                    labels[address] = label

        report = await run_audition(ctx, sender, pack, candidates)
        if report is None:
            await ctx.send(sender, text_message("That audition timed out. Try again with fewer candidates.",
                                                end_session=True))
            return
        text_out = scoring.render(report, labels)
        if recheck:
            text_out = f"{failover_note(report, labels)}\n\n{text_out}"
        last.update(pack=pack, candidates=candidates, labels=labels, hire=report["hire"], backup=report["backup"])
        save(report, text_out)
        await ctx.send(sender, text_message(text_out, end_session=True))

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    @reports.on_message(AuditionReport)
    async def on_report(ctx: Context, sender: str, rep: AuditionReport):
        future = waiting.get(rep.audition_id)
        if future and not future.done():
            future.set_result(json.loads(rep.report_json))

    agent.include(chat, publish_manifest=True)
    agent.include(reports)
    return agent
