"""Links the Audition agents to Agentverse mailboxes using AGENTVERSE_API_KEY from .env.

Run this while run.py is running. It does the same thing as clicking Connect → Mailbox in each
agent's inspector page.
"""

import requests
from uagents.crypto import Identity

from config import AGENTVERSE_API_KEY, PORT, seed

ROLES = {"DIRECTOR": "Answer Key", "EXAMINER": "Pulse", "JUDGE": "Reply Check", "DESK": "Trusted Desk"}


def main():
    if not AGENTVERSE_API_KEY:
        raise SystemExit("Add AGENTVERSE_API_KEY to .env first (Agentverse → Profile → API Keys).")
    for role, label in ROLES.items():
        address = Identity.from_seed(seed(role), 0).address
        response = requests.post(f"http://127.0.0.1:{PORT}/connect",
                                 headers={"x-uagents-address": address},
                                 json={"user_token": AGENTVERSE_API_KEY, "agent_type": "mailbox"}, timeout=60)
        ok = response.ok and response.json().get("success")
        detail = "" if ok else f" ({response.status_code}: {response.text[:200]})"
        print(f"{'✅' if ok else '❌'} {label:17} {address}{detail}")


if __name__ == "__main__":
    main()
