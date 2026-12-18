"""Answer Key (the Casting Director): which agent should I buy? Hidden tests checked against live data.

Finds candidates (pasted addresses or Agentverse search), runs the tryout through Pulse, gets scores from
Reply Check, recommends a hire and a backup, and re-checks on request with automatic failover.
"""

import asyncio
import json
import re
import time
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents.crypto import Identity
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import agentverse
import scoring
from base import ADDRESS_RE, LABELED, make_agent
from config import QUESTION_TIMEOUT, REPORTS, seed
from messages import AuditionReport, StartAudition, ack, extract_text, text_message
from packs import detect_pack

NAME = "Answer Key: test before you buy"
MAX_CANDIDATES = 8
COMMANDS = re.compile(r"\b(audition|test|tryout|compare|demo|recheck|re-check|re-audition|reaudition)\b|agent1q", re.I)
SEARCH_QUERIES = {"weather": "weather", "crypto": "crypto price", "translation": "translation"}

HELP = """🔑 Answer Key: which agent should I buy?

Other testers ask an AI whether an answer sounds right. I check it against live real-world data. Give me the agents you're deciding between: each gets the same fresh hidden questions, every answer is checked against the real data, a trap question catches agents that make things up, and a safety gate flags replies that try to hijack yours. You get a ranked scorecard with who to buy and a backup.

• test weather agent1q… agent1q…: answers checked against Open-Meteo live weather
• test crypto agent1q… agent1q…: prices checked against Coinbase live spot prices
• test translation Lingo=agent1q… Babel=agent1q…: AI judge panel, names hidden (names optional)
• test weather: no addresses, so I find candidates on Agentverse myself
• recheck: re-test your last candidates; if your pick got worse, I switch you to the backup
• demo: watch it on our labeled test agents (honest, slow, liar, hijacker, no-show)"""


def build_director(examiner_address: str, judge_address: str, fixtures: dict[str, str] | None = None,
                   local: bool = False) -> Agent:
    agent = make_agent(NAME, "DIRECTOR", local, "director.md",
                       "Which agent should I buy? Give me the candidates: same hidden questions, answers checked "
                       "against live data (weather, crypto prices), trap questions, safety gate, ranked scorecard.",
                       initials="AK", color="4f46e5", handle="answerkey")
    fixtures = fixtures or {}
    ours = {Identity.from_seed(seed(r), 0).address for r in ("DIRECTOR", "EXAMINER", "JUDGE", "DESK")}
    waiting: dict[str, asyncio.Future] = {}
    help_sent: dict[str, float] = {}
    last: dict = {}  # most recent audition: candidates, labels, pack, hire, backup
    chat = Protocol(spec=chat_protocol_spec)
    reports = Protocol(name="audition-reports", version="0.1.0")

    def parse_request(text: str) -> tuple[str, list[str], dict[str, str]]:
        pack = detect_pack(text)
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
            f"🔑 Test #{audition_id} started: {len(candidates)} candidates, 4 hidden questions each "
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
            return "🔁 Re-test complete."
        row = next((c for c in report["candidates"] if c["address"] == previous), None)
        name = scoring.name_of(previous, labels)
        if row and row["verdict"] == "HIRE":
            return f"🔁 Re-test: {name} still passes. No change."
        reason = (row["reasons"][0] if row and row["reasons"] else "it no longer passes")
        replacement = report["hire"]
        if replacement:
            return (f"🚨 Rug pull caught: {name} failed its re-test ({reason}).\n"
                    f"Switched your agent to {scoring.name_of(replacement, labels)}.")
        return (f"🚨 Rug pull caught: {name} failed its re-test ({reason}).\n"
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
                    found = await asyncio.to_thread(agentverse.search, SEARCH_QUERIES[pack], 8)
                    found = {a: n for a, n in found.items() if a not in ours}  # never test ourselves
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
                    *(asyncio.to_thread(agentverse.label, c) for c in unlabeled))):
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
