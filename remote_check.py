"""Chats with the Casting Director through Agentverse, the same path ASI:One uses, and prints the replies.

Usage (with run.py running):  python remote_check.py audition weather
A temporary checker agent is linked to Agentverse for the test and unlinked afterwards.
"""

import os
import sys

os.environ.setdefault("REMOTE_CHECK_PORT", "8011")

import asyncio
import threading
import time

import requests
from uagents import Agent, Context, Protocol
from uagents.crypto import Identity
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from config import AGENTVERSE_API_KEY, env, seed
from messages import ends_session, extract_text, text_message

sys.stdout.reconfigure(line_buffering=True)
PORT = int(os.environ["REMOTE_CHECK_PORT"])
ARGS = sys.argv[1:]
# "--to agent1q…" talks to any agent directly instead of the Casting Director.
TARGET = ARGS[ARGS.index("--to") + 1] if "--to" in ARGS else Identity.from_seed(seed("DIRECTOR"), 0).address
MESSAGE = " ".join(a for i, a in enumerate(ARGS) if a != "--to" and (i == 0 or ARGS[i - 1] != "--to")) or "help"


def _rest(path: str, address: str) -> dict:
    response = requests.post(f"http://127.0.0.1:{PORT}/{path}", headers={"x-uagents-address": address},
                             json={"user_token": AGENTVERSE_API_KEY, "agent_type": "mailbox"}, timeout=60)
    return response.json()


def main():
    if not AGENTVERSE_API_KEY:
        raise SystemExit("Needs AGENTVERSE_API_KEY in .env")
    checker = Agent(name="audition-remote-check", seed=f"{env('FIXTURE_SEED_PREFIX')}-remote-check",
                    port=PORT, mailbox=True)
    chat = Protocol(spec=chat_protocol_spec)

    sent_at = {}

    def finish(code: int):  # called from the timer thread, so blocking here is fine
        try:
            _rest("disconnect", checker.address)
        finally:
            os._exit(code)

    async def finish_async(code: int):  # called from handlers: keep the loop free to serve /disconnect
        try:
            await asyncio.wait_for(asyncio.to_thread(_rest, "disconnect", checker.address), timeout=20)
        finally:
            os._exit(code)

    @checker.on_event("startup")
    async def start(ctx: Context):
        async def go():
            await asyncio.sleep(3)
            print("link checker:", await asyncio.to_thread(_rest, "connect", checker.address))
            await asyncio.sleep(6)
            print(f">>> {MESSAGE}")
            sent_at["t"] = time.monotonic()
            status = await ctx.send(TARGET, text_message(MESSAGE))
            print(f"send status: {status.status} {status.detail or ''}")
        asyncio.get_running_loop().create_task(go())

    def elapsed() -> str:
        return f"{time.monotonic() - sent_at['t']:.1f}s" if "t" in sent_at else "?"

    @chat.on_message(ChatMessage)
    async def on_reply(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(timestamp=msg.timestamp, acknowledged_msg_id=msg.msg_id))
        print(f"\n<<< {sender[:16]}… after {elapsed()}\n{extract_text(msg)}")
        if ends_session(msg) or "--to" in ARGS:
            asyncio.get_running_loop().create_task(finish_async(0))

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        print(f"(ack from {sender[:16]}… after {elapsed()})")

    checker.include(chat)
    threading.Timer(90 if "--to" in ARGS else 300, lambda: (print("\nTIMEOUT"), finish(1))).start()
    checker.run()


if __name__ == "__main__":
    main()
