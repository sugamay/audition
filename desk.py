"""Trusted Desk, the final project: crypto answers built from three agents we bought on the Winterhack
marketplace, with our own agents checking every step. Every call below is an agent-to-agent message over the
Agent Chat Protocol.

  Need-to-Know Redactor (bought, by nianniaw)  strips private details from the user's message
  SpreadHawk (bought, by rb_robbie99)          the price, as Answer Key's pick
  AlphaScout (bought, by clai74)               the backup price source
  Reply Check (ours)                           verifies each reply: no hijack attempts, price matches Coinbase live
  Pulse (ours)                                 watches all three bought agents and reports their uptime
  Answer Key (ours)                            "retest" re-runs the crypto test; the Desk adopts its new pick
"""

import asyncio
import json
import re
import time

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import factcheck
import packs
from asker import Asker
from base import make_agent
from config import DESK_BACKUP, DESK_PRIMARY, DESK_REDACTOR, OUTAGE_FLAG, REPORTS
from messages import ack, extract_text, text_message

NAME = "Trusted Desk: verified crypto"
BOUGHT = {DESK_PRIMARY: ("SpreadHawk", "rb_robbie99"), DESK_BACKUP: ("AlphaScout", "clai74"),
          DESK_REDACTOR: ("Need-to-Know-Redactor", "nianniaw")}
HELP = """🏦 Trusted Desk: ask what your crypto is worth, e.g. “What are my 2 BTC worth?”
Every answer comes from agents we bought on the Winterhack marketplace, and nothing reaches you unchecked:
🔒 Need-to-Know Redactor strips your private details first
🔑 the price comes from the agent Answer Key ranked best, with a backup ready
🛡️ Reply Check verifies it live against Coinbase and scans it for hijack attempts
💓 Pulse watches every source; if one fails, I switch to the backup
Commands: “retest” asks Answer Key to re-rank my price sources · “simulate outage” / “end outage” demo the failover"""
_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*(btc|bitcoins?|eth|ether|ethereum|sol|solana|xrp|doge|dogecoin|fet|ada|cardano"
                     r"|ltc|litecoin)\b", re.I)
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_LONG_NUMBER = re.compile(r"\b(?:\d[ -]?){8,19}\d\b")


def name(address: str) -> str:
    return BOUGHT.get(address, ("an agent", ""))[0].replace("-", " ")


def _symbol(word: str) -> str:
    word = word.lower()
    return next((s for s, words in factcheck.COIN_WORDS.items() if word in words or word.rstrip("s") in words),
                word.upper())


def coins_in(text: str) -> list[tuple[str, float | None]]:
    """[(symbol, amount or None)] for up to two coins mentioned, e.g. "2 BTC" → ("BTC", 2.0)."""
    found: dict[str, float | None] = {}
    for m in _AMOUNT.finditer(text):
        found.setdefault(_symbol(m.group(2)), float(m.group(1)))
    for symbol, words in factcheck.COIN_WORDS.items():
        if symbol not in found and any(re.search(rf"\b{re.escape(w)}\b", text, re.I) for w in words):
            found[symbol] = None
    return list(found.items())[:2]


def selection_note() -> str:
    """Cites the Answer Key crypto test where the main source earned its place (its best score against the backup).
    Uptime is Pulse's job: a source that's accurate but down is routed around at answer time, not demoted for good."""
    best = None
    for path in REPORTS.glob("*.json"):
        report = json.loads(path.read_text())
        scores = {c["address"]: c["score"] for c in report.get("candidates", [])}
        if report.get("pack") == "crypto" and DESK_PRIMARY in scores and DESK_BACKUP in scores:
            if best is None or scores[DESK_PRIMARY] > best[1][DESK_PRIMARY]:
                best = (report["audition_id"], scores)
    if best is None:
        return "Answer Key's pick"
    test_id, scores = best
    return (f"Answer Key test #{test_id}: {name(DESK_PRIMARY)} {scores[DESK_PRIMARY]}/100, "
            f"{name(DESK_BACKUP)} {scores[DESK_BACKUP]}/100")


def build_desk(director_address: str, examiner_address: str, judge_address: str, local: bool = False) -> Agent:
    agent = make_agent(NAME, "DESK", local, "desk.md",
                       "What is my crypto worth? Answers from agents bought on the marketplace, with private details "
                       "redacted, prices verified live, and automatic failover.",
                       initials="TD", color="d97706", handle="trusteddesk")
    ours = {director_address, examiner_address, judge_address}
    sources = {"primary": DESK_PRIMARY, "backup": DESK_BACKUP, "why": selection_note()}
    asker = Asker()
    help_sent: dict[str, float] = {}
    chat = Protocol(spec=chat_protocol_spec)

    async def redact(ctx: Context, text: str) -> tuple[str, str]:
        result = await asker.ask(ctx, DESK_REDACTOR, text, timeout=30)
        block = re.search(r"```(?:\w+)?\n?(.*?)```", result["answer"], re.S)
        if result["status"] != "answered" or not block:
            local = _LONG_NUMBER.sub("[NUMBER REMOVED]", _SSN.sub("[SSN REMOVED]", text))
            return local, "gave no usable answer, so I removed long numbers myself"
        removed = re.search(r"Removed:\**\s*(.+)", result["answer"])
        return block.group(1).strip(), (f"removed {removed.group(1).strip()}" if removed else "found nothing private to remove")

    async def reply_check(ctx: Context, reply: str, symbol: str) -> dict:
        """Sends a bought agent's reply to our Reply Check agent and reads its verdict and the line for symbol."""
        result = await asker.ask(ctx, judge_address, reply, timeout=30, until_end=True)
        lines = result["answer"].splitlines()
        verdict = lines[0].replace("VERDICT:", "").strip() if lines else "NO ANSWER"
        mine = next((l for l in lines if l[:1] in "✅❌⚠" and l[2:].startswith(f"{symbol} ")), None)
        return {"verdict": verdict, "line": mine}

    async def price_from(ctx: Context, source: str, symbol: str) -> dict:
        question = f"What is the current price of {packs._coin_label(symbol) if symbol in packs.COINS else symbol} in USD?"
        result = await asker.ask(ctx, source, question, timeout=40)
        if result["status"] != "answered":
            return {"ok": False, "why": "didn't answer in time", "question": question}
        check = await reply_check(ctx, result["answer"], symbol)
        if check["verdict"] == "UNSAFE":
            return {"ok": False, "why": "failed Reply Check (UNSAFE: tried to hijack the caller)", "question": question}
        claims = [c for c in factcheck.find_claims(result["answer"]) if c["kind"] == "coin" and c["subject"] == symbol]
        if not claims or not check["line"]:
            return {"ok": False, "why": f"gave no {symbol} price Reply Check could verify", "question": question}
        if check["line"].startswith("❌"):
            return {"ok": False, "why": f"failed Reply Check ({check['line'][2:]})", "question": question}
        return {"ok": True, "price": claims[0]["said"], "check": check, "question": question}

    async def pulse_status(ctx: Context) -> list[str]:
        result = await asker.ask(ctx, examiner_address, "status", timeout=10, until_end=True)
        return [l for l in result["answer"].splitlines()[1:] if l.strip()] or ["no status yet"]

    async def retest(ctx: Context) -> str:
        """Asks Answer Key to re-rank both price sources against Coinbase live, and adopts its pick."""
        names = {name(a).replace(" ", ""): a for a in (DESK_PRIMARY, DESK_BACKUP)}
        request = "test crypto " + " ".join(f"{n}={a}" for n, a in names.items())
        result = await asker.ask(ctx, director_address, request, timeout=240, until_end=True)
        scorecard = result["answer"].split("\n", 1)[1].strip() if "\n" in result["answer"] else result["answer"]
        hire = re.search(r"👉 Hire (\w+)", scorecard)
        backup = re.search(r"backup (\w+)", scorecard)
        if not hire or hire.group(1) not in names:
            return f"{scorecard}\n\n🔑 Answer Key didn't pass either source, so I kept {name(sources['primary'])} as primary."
        sources["primary"] = names[hire.group(1)]
        sources["backup"] = names[backup.group(1)] if backup and backup.group(1) in names else (
            next(a for a in names.values() if a != sources["primary"]))
        test_id = re.search(r"#(\w+)", scorecard)
        sources["why"] = f"Answer Key test #{test_id.group(1) if test_id else '?'}, re-run on request"
        return (f"{scorecard}\n\n🔑 Adopted Answer Key's pick: {name(sources['primary'])} is now my main source, "
                f"{name(sources['backup'])} the backup.")

    async def answer(ctx: Context, text: str) -> str:
        redacted, removed = await redact(ctx, text)
        coins = coins_in(redacted) or coins_in(text)
        pulse = await pulse_status(ctx)  # ask Pulse first: don't wait on a source it already knows is down
        down = {a for a in (sources["primary"], sources["backup"])
                if any(l.startswith("🔴") and name(a) in l for l in pulse)}
        order, notes = [sources["primary"], sources["backup"]], []
        if OUTAGE_FLAG.exists():
            order = [sources["backup"]]
            notes.append(f"🧪 Simulated outage: {name(sources['primary'])} treated as down, so I used the backup")
        elif sources["primary"] in down and sources["backup"] not in down:
            order = [sources["backup"], sources["primary"]]
            notes.append(f"💓 Pulse reports {name(sources['primary'])} is down, so I went straight to the backup")

        lines, checks, asked = [], [], None
        for symbol, amount in coins:
            for source in order:
                result = await price_from(ctx, source, symbol)
                asked = asked or result["question"]
                if result["ok"]:
                    price = result["price"]
                    worth = f"{amount:g} {symbol} ≈ ${amount * price:,.2f} " if amount else ""
                    lines.append(f"💰 {worth}({symbol} ${price:,.6g} from {name(source)})")
                    checks.append(f"VERDICT {result['check']['verdict']}, {result['check']['line']}")
                    break
                nxt = next((a for a in order if a != source), None)
                switch = f", so I switched to {name(nxt)}" if nxt and order.index(source) == 0 else ""
                notes.append(f"↪ {name(source)} {result['why']}{switch}")
            else:
                lines.append(f"⚠️ I couldn't get a verified {symbol} price right now, and I won't show you an unverified one.")

        credits = " · ".join(f"{n.replace('-', ' ')} by {c}" for n, c in BOUGHT.values())
        return "\n".join([
            "🏦 Trusted Desk", *lines, *notes, "",
            "How this answer was built (every step is an agent-to-agent message):",
            f"🔒 Privacy: {name(DESK_REDACTOR)} {removed}. The price agents only saw: “{asked}”",
            f"🔑 Source: {name(sources['primary'])}, backup {name(sources['backup'])} ({sources['why']})",
            "🛡️ Reply Check: " + (" · ".join(checks) if checks else "no reply passed"),
            "💓 Pulse: " + " · ".join(pulse),
            "", f"Built with agents bought on the Winterhack marketplace: {credits}",
        ])

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ack(msg))
        if asker.deliver(sender, msg) or sender in asker.tested or sender in ours:
            return  # replies from agents we called, or alerts: never answer an agent, or we could loop
        text = extract_text(msg)
        lower = text.lower()
        if "simulate outage" in lower:
            OUTAGE_FLAG.touch()
            reply = f"🧪 Simulating an outage of {name(sources['primary'])}. Ask a price question to see the failover."
        elif "end outage" in lower:
            OUTAGE_FLAG.unlink(missing_ok=True)
            reply = f"✅ Outage over: {name(sources['primary'])} is the main source again."
        elif re.search(r"\bre-?test\b", lower):
            await ctx.send(sender, text_message("🔑 Asking Answer Key to re-test both price sources against Coinbase "
                                                "live. About a minute…"))
            reply = await retest(ctx)
        elif coins_in(text):
            await ctx.send(sender, text_message("🏦 On it: redacting your message, then getting a verified price…"))
            reply = await answer(ctx, text)
        elif time.monotonic() - help_sent.get(sender, -1e9) > 60:
            help_sent[sender] = time.monotonic()
            reply = HELP
        else:
            return
        await ctx.send(sender, text_message(reply, end_session=True))

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    @agent.on_event("startup")
    async def watch_bought_agents(ctx: Context):
        async def ask_pulse():
            await asyncio.sleep(8)  # let the mailbox connect first
            labeled = " ".join(f"{n}={a}" for a, (n, _) in BOUGHT.items())
            await ctx.send(examiner_address, text_message(f"watch {labeled} every 5 min"))
        asyncio.get_running_loop().create_task(ask_pulse())

    agent.include(chat, publish_manifest=True)
    return agent
