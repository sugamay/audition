"""Runs all our agents in one process: Answer Key, Pulse, Reply Check and the Trusted Desk (on Agentverse via
mailbox), plus the local test agents used by Answer Key's demo."""

from uagents import Bureau
from uagents.crypto import Identity

from config import PORT, seed
from desk import build_desk
from director import build_director
from examiner import build_examiner
from fixtures import build_fixtures
from judge import build_judge


def main():
    desk_address = Identity.from_seed(seed("DESK"), 0).address
    judge = build_judge(trusted={desk_address})
    examiner = build_examiner(judge.address)
    fixtures = build_fixtures()
    director = build_director(examiner.address, judge.address,
                              {label: agent.address for label, agent in fixtures.items()})
    desk = build_desk(director.address, examiner.address, judge.address)
    assert desk.address == desk_address

    bureau = Bureau(port=PORT, host="127.0.0.1")  # mailbox agents need no inbound access; stay off venue Wi-Fi
    for agent in (director, examiner, judge, desk, *fixtures.values()):
        bureau.add(agent)

    print("\n=== Audition agents ===")
    for role, agent in (("Answer Key", director), ("Pulse", examiner), ("Reply Check", judge), ("Trusted Desk", desk)):
        print(f"{role:17} {agent.address}")
    print("\nFirst run only: python connect_agentverse.py (links mailboxes). Then chat with them in ASI:One.\n")
    bureau.run()


if __name__ == "__main__":
    main()
