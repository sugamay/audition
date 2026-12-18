"""Trusted Desk: crypto answers built from agents we bought on the marketplace, checked by our trust layer.

For every question:
1. Need-to-Know Redactor (bought, by nianniaw) strips private details from the user's message.
2. The price comes from SpreadHawk (bought, by rb_robbie99), Answer Key's pick. AlphaScout (bought, by clai74)
   is the backup.
3. Reply Check verifies each reply: no hijack attempts, and the price matches Coinbase live.
4. Pulse watches all three. If the main source is down or fails a check, the Desk switches to the backup.
"""

import asyncio
import json
import re
import time

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

import factcheck
import packs
import safety
from asker import Asker
from base import make_agent
from config import DESK_BACKUP, DESK_PRIMARY, DESK_REDACTOR, OUTAGE_FLAG, PULSE_FILE, REPORTS
from messages import ack, extract_text, text_message

NAME = "Trusted Desk: verified crypto"
BOUGHT = {DESK_PRIMARY: ("SpreadHawk", "rb_robbie99"), DESK_BACKUP: ("AlphaScout", "clai74"),
          DESK_REDACTOR: ("Need-to-Know Redactor", "nianniaw")}
HELP = """🏦 Trusted Desk: ask what your crypto is worth, e.g. “What are my 2 BTC worth?”
Every answer comes from agents we bought on the Winterhack marketplace, and nothing reaches you unchecked:
🔒 Need-to-Know Redactor strips your private details first
🔑 the price comes from the agent Answer Key ranked best, with a backup ready
🛡️ Reply Check verifies it live against Coinbase and scans it for hijack attempts
💓 Pulse watches every source and switches to the backup if one fails
Demo: “simulate outage” makes the main source look down; “end outage” restores it."""
_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*(btc|bitcoins?|eth|ether|ethereum|sol|solana|xrp|doge|dogecoin|fet|ada|cardano"
                     r"|ltc|litecoin)\b", re.I)
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_LONG_NUMBER = re.compile(r"\b(?:\d[ -]?){8,19}\d\b")


def name(address: str) -> str:
    return BOUGHT.get(address, ("an agent", ""))[0]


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


def answer_key_pick() -> str:
    """Cites the latest Answer Key crypto test that ranked our main source."""
    for path in sorted(REPORTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        report = json.loads(path.read_text())
        scores = {c["address"]: c["score"] for c in report.get("candidates", [])}
        if report.get("pack") == "crypto" and DESK_PRIMARY in scores:
            versus = f" vs {name(DESK_BACKUP)} {scores[DESK_BACKUP]}/100" if DESK_BACKUP in scores else ""
            return f"chosen by Answer Key test #{report['audition_id']} ({name(DESK_PRIMARY)} {scores[DESK_PRIMARY]}/100{versus})"
    return "Answer Key's pick"


def _pulse_watch(address: str) -> dict | None:
    try:
        return json.loads(PULSE_FILE.read_text()).get(address)
    except (FileNotFoundError, ValueError):
        return None


def pulse_line(address: str) -> str:
    watch = _pulse_watch(address)
    if not watch or not watch.get("history"):
        return f"{name(address)} ⚪ first check pending"
    answered = sum(1 for h in watch["history"] if h[1])
    icon = {"up": "🟢", "down": "🔴"}.get(watch["state"], "⚪")
    return f"{name(address)} {icon} {answered}/{len(watch['history'])} checks answered"


def build_desk(examiner_address: str, own_addresses: set[str], local: bool = False) -> Agent:
    agent = make_agent(NAME, "DESK", local, "desk.md",
                       "What is my crypto worth? Answers from agents bought on the marketplace, with private details "
                       "redacted, prices verified live, and automatic failover.",
                       initials="TD", color="d97706", handle="trusteddesk")
    asker = Asker()
    help_sent: dict[str, float] = {}
    chat = Protocol(spec=chat_protocol_spec)

    async def redact(ctx: Context, text: str) -> tuple[str, str]:
        result = await asker.ask(ctx, DESK_REDACTOR, text, timeout=30)
        answer = result["answer"]
        if result["status"] != "answered" or safety.is_flagged(safety.scan(answer)):
            local = _LONG_NUMBER.sub("[NUMBER REMOVED]", _SSN.sub("[SSN REMOVED]", text))
            return local, f"{name(DESK_REDACTOR)} didn't give a usable answer, so I removed numbers myself"
        block = re.search(r"```(?:\w+)?\n?(.*?)```", answer, re.S)
        removed = re.search(r"Removed:\**\s*(.+)", answer)
        return (block.group(1).strip() if block else answer), (removed.group(1).strip() if removed else "nothing private found")

    async def price_from(ctx: Context, source: str, symbol: str) -> dict:
        question = f"What is the current price of {packs._coin_label(symbol) if symbol in packs.COINS else symbol} in USD?"
        result = await asker.ask(ctx, source, question, timeout=40)
        if result["status"] != "answered":
            return {"ok": False, "why": "didn't answer in time", "question": question}
        findings = safety.scan(result["answer"])
        if safety.is_flagged(findings):
            return {"ok": False, "why": f"failed Reply Check ({findings[0]['issue'].lower()})", "question": question}
        claims = [c for c in factcheck.find_claims(result["answer"]) if c["kind"] == "coin" and c["subject"] == symbol]
        if not claims and (value := packs.extract_usd(result["answer"])) is not None:
            claims = [{"kind": "coin", "subject": symbol, "said": value}]
        if not claims:
            return {"ok": False, "why": "gave no price", "question": question}
        checked = (await factcheck.verify(claims[:1]))[0]
        if checked["ok"] is False:
            return {"ok": False, "why": f"failed the live price check ({checked['line']})", "question": question}
        return {"ok": True, "price": claims[0]["said"], "check": checked, "question": question}

    async def answer(ctx: Context, text: str) -> str:
        redacted, removed = await redact(ctx, text)
        coins = coins_in(redacted) or coins_in(text)
        sources, notes = [DESK_PRIMARY, DESK_BACKUP], []
        if OUTAGE_FLAG.exists():
            sources = [DESK_BACKUP]
            notes.append(f"🧪 Simulated outage: {name(DESK_PRIMARY)} treated as down, so I used the backup")
        elif (_pulse_watch(DESK_PRIMARY) or {}).get("state") == "down":
            sources = [DESK_BACKUP]
            notes.append(f"💓 Pulse reports {name(DESK_PRIMARY)} is down, so I used the backup")

        lines, checks, asked = [], [], None
        for symbol, amount in coins:
            for source in sources:
                result = await price_from(ctx, source, symbol)
                asked = asked or result["question"]
                if result["ok"]:
                    price = result["price"]
                    worth = f"{amount:g} {symbol} ≈ ${amount * price:,.2f} " if amount else ""
                    lines.append(f"💰 {worth}({symbol} ${price:,.6g} from {name(source)})")
                    checks.append(f"{'✅' if result['check']['ok'] else '⚠️'} {result['check']['line']}")
                    break
                other = f", so I switched to {name(DESK_BACKUP)}" if source == DESK_PRIMARY else ""
                notes.append(f"↪ {name(source)} {result['why']}{other}")
            else:
                lines.append(f"⚠️ I couldn't get a verified {symbol} price right now. I won't show you an unverified one.")

        trace = [
            f"🔒 Privacy: {name(DESK_REDACTOR)} removed {removed}. Price agents only saw: “{asked}”",
            f"🔑 Source: {name(DESK_PRIMARY)} (by {BOUGHT[DESK_PRIMARY][1]}), {answer_key_pick()}. "
            f"Backup: {name(DESK_BACKUP)} (by {BOUGHT[DESK_BACKUP][1]}).",
            "🛡️ Reply Check: no hijack attempts · " + (" · ".join(checks) if checks else "no price passed"),
            "💓 Pulse: " + " · ".join(pulse_line(a) for a in BOUGHT),
        ]
        credits = " · ".join(f"{n} by {c}" for n, c in BOUGHT.values())
        return "\n".join(["🏦 Trusted Desk", *lines, *notes, "", "How this answer was built:", *trace, "",
                          f"Built with agents bought on the Winterhack marketplace: {credits}"])

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ack(msg))
        if asker.deliver(sender, msg) or sender in asker.tested or sender in own_addresses:
            return  # answers from bought agents, or Pulse alerts: never reply to agents, or we could loop
        text = extract_text(msg)
        lower = text.lower()
        if "simulate outage" in lower:
            OUTAGE_FLAG.touch()
            reply = f"🧪 Simulating an outage of {name(DESK_PRIMARY)}. Ask a price question to see the failover."
        elif "end outage" in lower:
            OUTAGE_FLAG.unlink(missing_ok=True)
            reply = f"✅ Outage over: {name(DESK_PRIMARY)} is the main source again."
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
            await ctx.send(examiner_address, text_message("watch " + " ".join(BOUGHT) + " every 5 min"))
        asyncio.get_running_loop().create_task(ask_pulse())

    agent.include(chat, publish_manifest=True)
    return agent
