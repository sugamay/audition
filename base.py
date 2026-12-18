"""Builds Audition agents: local-only for tests, mailbox-connected (Agentverse + ASI:One) for real runs."""

import re

from uagents import Agent

from config import READMES, seed

ADDRESS_RE = re.compile(r"agent1q[02-9ac-hj-np-z]{40,70}")
LABELED = re.compile(r"([A-Za-z][\w'.-]*)\s*[=:]\s*(agent1q[02-9ac-hj-np-z]{40,70})")  # Name=agent1q…


AVATAR = "https://api.dicebear.com/9.x/initials/png?size=256&seed={initials}&backgroundColor={color}"


def make_agent(name: str, seed_name: str, local: bool, readme: str, description: str,
               initials: str = "", color: str = "4f46e5", handle: str | None = None) -> Agent:
    kwargs = {"name": name, "seed": seed(seed_name), "handle_messages_concurrently": True}
    if local:
        return Agent(**kwargs)
    # An avatar and a custom @handle both count toward Agentverse ranking and ASI:One discovery.
    return Agent(**kwargs, mailbox=True, readme_path=str(READMES / readme), description=description,
                 publish_agent_details=True, avatar_url=AVATAR.format(initials=initials, color=color), handle=handle)
