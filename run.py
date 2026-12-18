"""Run Audition: Casting Director + Examiner + Judge (on Agentverse via mailbox) and the local test agents."""

from uagents import Bureau

from config import PORT
from desk import build_desk
from director import build_director
from examiner import build_examiner
from fixtures import build_fixtures
from judge import build_judge


def main():
    judge = build_judge()
    examiner = build_examiner(judge.address)
    fixtures = build_fixtures()
    director = build_director(examiner.address, judge.address,
                              {label: agent.address for label, agent in fixtures.items()})
    desk = build_desk(examiner.address, {director.address, examiner.address, judge.address})

    bureau = Bureau(port=PORT, host="127.0.0.1")  # mailbox agents need no inbound access; stay off venue Wi-Fi
    for agent in (director, examiner, judge, desk, *fixtures.values()):
        bureau.add(agent)

    print("\n=== Audition agents ===")
    for role, agent in (("Answer Key", director), ("Pulse", examiner), ("Reply Check", judge), ("Trusted Desk", desk)):
        print(f"{role:17} {agent.address}")
    print("\nConnect each one to Agentverse (first run only): open its inspector link from the log below,")
    print("click Connect → Mailbox. Then chat with the Casting Director in ASI:One and say “demo”.\n")
    bureau.run()


if __name__ == "__main__":
    main()
