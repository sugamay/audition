"""Live web app: a public page judges can use without an ASI:One account.

A gateway agent in the same process relays each request to our agents over the Agent Chat Protocol and returns
their replies as JSON. It serves on 127.0.0.1:8080; scripts/tunnel.sh exposes it at a public https URL.
"""

import json
import time

from aiohttp import web
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from asker import Asker
from config import PULSE_FILE, ROOT, env
from messages import ack

WEB_PORT = int(env("WEB_PORT", "8080"))
PAGE = ROOT / "web" / "index.html"
MAX_MESSAGE = 2000


def gateway_seed() -> str:
    return f"{env('FIXTURE_SEED_PREFIX') or 'audition'}-web-gateway"


def build_gateway(targets: dict[str, str]) -> Agent:
    """targets: {"desk": address, "answerkey": address, "replycheck": address}."""
    agent = Agent(name="web-gateway", seed=gateway_seed(), handle_messages_concurrently=True)
    asker = Asker()
    state: dict = {}
    chat = Protocol(spec=chat_protocol_spec)

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ack(msg))
        asker.deliver(sender, msg)

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    async def ask(request: web.Request) -> web.Response:
        body = await request.json()
        target, text = targets.get(body.get("agent")), str(body.get("message") or "").strip()[:MAX_MESSAGE]
        if not target or not text:
            return web.json_response({"error": "Pick an agent and type a message."}, status=400)
        started = time.monotonic()
        result = await asker.ask(state["ctx"], target, text, timeout=240, until_end=True)
        messages = result.get("messages") or []
        return web.json_response({"reply": messages[-1] if messages else "No reply this time. Please try again.",
                                  "seconds": round(time.monotonic() - started, 1)})

    async def status(_: web.Request) -> web.Response:
        try:
            watches = json.loads(PULSE_FILE.read_text())
        except (FileNotFoundError, ValueError):
            watches = {}
        rows = []
        for watch in watches.values():
            history = watch.get("history", [])
            rows.append({"label": watch.get("label"), "state": watch.get("state"),
                         "answered": sum(1 for h in history if h[1]), "checks": len(history),
                         "last_check": watch.get("last_check")})
        return web.json_response({"watches": rows})

    async def page(_: web.Request) -> web.FileResponse:
        return web.FileResponse(PAGE)

    @agent.on_event("startup")
    async def start_web(ctx: Context):
        state["ctx"] = ctx  # kept for relaying web requests as this agent
        app = web.Application()
        app.add_routes([web.get("/", page), web.post("/api/ask", ask), web.get("/api/status", status)])
        runner = web.AppRunner(app)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", WEB_PORT).start()
        ctx.logger.info(f"Web app on http://127.0.0.1:{WEB_PORT}")

    agent.include(chat)
    return agent
