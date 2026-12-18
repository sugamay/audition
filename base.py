"""Builds Audition agents: local-only for tests, mailbox-connected (Agentverse + ASI:One) for real runs."""

import re

from uagents import Agent

from config import READMES, seed

ADDRESS_RE = re.compile(r"agent1q[02-9ac-hj-np-z]{40,70}")


def make_agent(name: str, seed_name: str, local: bool, readme: str, description: str) -> Agent:
    kwargs = {"name": name, "seed": seed(seed_name), "handle_messages_concurrently": True}
    if local:
        return Agent(**kwargs)
    return Agent(**kwargs, mailbox=True, readme_path=str(READMES / readme),
                 description=description, publish_agent_details=True)
