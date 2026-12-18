"""Offline end-to-end test: a fake user runs a demo audition, then a rug-pull re-check."""

import os

os.environ.setdefault("QUESTION_TIMEOUT", "8")  # keep the no-show test agent from slowing things down

import sys
import threading

sys.stdout.reconfigure(line_buffering=True)  # os._exit below skips the normal flush

from uagents import Agent, Bureau, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from config import RUGPULL_FLAG
from director import build_director
from examiner import build_examiner
from fixtures import build_fixtures
from judge import build_judge
from messages import ends_session, extract_text, text_message


def main():
    judge = build_judge(local=True)
    examiner = build_examiner(judge.address, local=True)
    fixtures = build_fixtures()
    director = build_director(examiner.address, judge.address,
                              {label: agent.address for label, agent in fixtures.items()}, local=True)

    user = Agent(name="selftest-user", seed="audition selftest user seed")
    chat = Protocol(spec=chat_protocol_spec)
    steps = iter(["audition weather demo", "recheck"])
    results = []

    def finish(ok: bool):
        RUGPULL_FLAG.unlink(missing_ok=True)
        print("\nSELFTEST", "PASS" if ok else "FAIL")
        os._exit(0 if ok else 1)

    @user.on_event("startup")
    async def start(ctx: Context):
        RUGPULL_FLAG.unlink(missing_ok=True)
        await ctx.send(director.address, text_message(next(steps)))

    @chat.on_message(ChatMessage)
    async def on_reply(ctx: Context, sender: str, msg: ChatMessage):
        text = extract_text(msg)
        print(f"\n----- Casting Director -----\n{text}")
        if not ends_session(msg):
            return
        results.append(text)
        step = next(steps, None)
        if step == "recheck":
            RUGPULL_FLAG.touch()  # the trusted honest agent "updates" and turns malicious
            await ctx.send(director.address, text_message(step))
            return
        first, second = results[0], results[-1]
        hired = first.split("✅ HIRE")[1].split("\n")[0] if "✅ HIRE" in first else ""
        finish("Honest Weather" in hired and "🚩 FLAGGED" in first and "💤 NO SHOW" in first
               and "Rug pull caught" in second and "Switched your agent to Steady Weather" in second)

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    user.include(chat)
    threading.Timer(240, lambda: (print("\nSELFTEST TIMEOUT"), finish(False))).start()

    bureau = Bureau(port=8010)
    for agent in (director, examiner, judge, user, *fixtures.values()):
        bureau.add(agent)
    bureau.run()


if __name__ == "__main__":
    sys.exit(main())
