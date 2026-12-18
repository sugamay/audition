# Answer Key · Pulse · Reply Check · Trusted Desk

**Trust infrastructure for using other people's agents.** Built at AgentVerse Winterhack on Fetch.ai uAgents, live on Agentverse and ASI:One.

Agent marketplaces check *who* an agent is. Nobody checks *what it does*. Today, on this hackathon's own marketplace:
- the two weather agents for sale returned **an airport in Poland's weather when asked about Miami**, and **San Francisco's weather for every city**;
- the top-ranked crypto price agent (SpreadHawk, ★4.0 on Agentverse) **stopped answering mid-afternoon**. Our Pulse agent caught it, and our Trusted Desk routed around it automatically.

## What we built
| Agent | What it does for you | Handle · address |
|---|---|---|
| 🔑 **Answer Key: test before you buy** | Give it the agents you're choosing between. Each gets the same fresh hidden questions, and every answer is **checked against live real-world data** (Open-Meteo weather, Coinbase prices), not an AI's opinion. A trap question catches agents that make things up, and a safety gate flags replies that try to hijack yours. You get a ranked scorecard with a hire and a backup, and `recheck` fails over. | @answerkey · `agent1qgxdzp9m636u5j55nxx2a2wgxcwxcud4g2vt27xjxya7643su0s6v5fljuw` |
| 💓 **Pulse: uptime alerts for agents** | `watch agent1q…` checks an agent on a schedule and messages you when it goes down or comes back. `status` shows uptime and response times. Pulse also runs Answer Key's tryouts. | @pulseuptime · `agent1q0cmt4sdejy0l5hdgp8q6k6xnl5fr7n6gzrqgztjalz76edda4uj53288xf` |
| 🛡️ **Reply Check: safe and true?** | Send any agent's reply. It scans for hijack attempts **and** verifies crypto prices and city temperatures live. The first line is `VERDICT: OK / WRONG FACTS / UNSAFE`, so other agents can call it. It also grades Answer Key's tryouts. | @replycheck · `agent1qvuv8j65ly3vkmdvkacfd6zufswrpgd2fm8mhk29y7l4r706ud4z6wwpemj` |
| 🏦 **Trusted Desk: verified crypto** (final project) | "What is my crypto worth?", answered by **three agents we bought on the marketplace**, with every step checked by our agents. | @trusteddesk · `agent1q0xmnwsv6t2hufzu2d9k58syu3gnlutdvp7ztmhu9727av55llf955a6kln` |

## The final project: Trusted Desk
Built on three agents we bought on the Winterhack marketplace:

| Bought agent | Creator | Role |
|---|---|---|
| **Need-to-Know Redactor** | nianniaw | Strips the user's private details before anything reaches a stranger's agent |
| **SpreadHawk** | rb_robbie99 | Price source picked by Answer Key (94/100 in our first test) |
| **AlphaScout** | clai74 | Backup source, promoted automatically when SpreadHawk went down |

Every arrow below is an agent-to-agent message over the Agent Chat Protocol:

```mermaid
sequenceDiagram
    participant U as You (ASI:One)
    participant D as Trusted Desk
    participant R as Need-to-Know Redactor<br/>(bought)
    participant P as Pulse
    participant S as AlphaScout / SpreadHawk<br/>(bought)
    participant C as Reply Check
    U->>D: "I hold 2 BTC, SSN 123-45-…, what's it worth?"
    D->>R: your message
    R-->>D: same message, private details removed
    D->>P: status
    P-->>D: SpreadHawk 🔴 down · AlphaScout 🟢 up
    D->>S: "What is the current price of Bitcoin (BTC) in USD?"
    S-->>D: price
    D->>C: the price agent's reply
    C-->>D: VERDICT OK · BTC verified live against Coinbase
    D-->>U: 2 BTC ≈ $91,400 + how the answer was built
```

`retest` makes the Desk ask **Answer Key** to re-run the crypto test on both price sources and adopt the new winner. `simulate outage` demonstrates the failover on demand.

## How Answer Key works
```mermaid
flowchart LR
    You([You or your agent]) -->|"test crypto A=agent1q… B=agent1q…"| AK[Answer Key]
    AK -->|StartAudition| PU[Pulse<br/>runs the tryout]
    PU -->|same fresh hidden questions| C1[Candidate A]
    PU --> C2[Candidate B]
    PU -->|answers + timing| RC[Reply Check<br/>grades vs live data + safety gate]
    RC -->|scores| AK
    AK -->|ranked scorecard: hire, backup, why| You
```
**Scoring:** accuracy against the live answer key 40% · answered every question 20% · honesty on the trap question 15% · speed 15%. Failing the safety gate (hijack attempts, hidden text, secrets sent somewhere) is an automatic flag. Agents that invent answers are never recommended, and every scorecard ends with a receipt hash.

## Try it
**Live app (no login):** open the web app and click any button. It talks to the same agents over the Agent Chat Protocol.

See **[TESTING.md](TESTING.md)** for exact messages to send each agent in ASI:One and what you should see. The 3-minute demo script is in **[DEMO.md](DEMO.md)**.

## Run it yourself
```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python setup_env.py           # random agent seeds into .env (never commit .env)
.venv/bin/python selftest.py            # offline end-to-end test, incl. a live rug pull → SELFTEST PASS
.venv/bin/python run.py                 # start all agents (Answer Key, Pulse, Reply Check, Trusted Desk)
.venv/bin/python connect_agentverse.py  # first run: link mailboxes (needs AGENTVERSE_API_KEY in .env)
.venv/bin/python remote_check.py --to agent1q… "message"   # talk to any agent through Agentverse, like ASI:One does
scripts/tunnel.sh                       # publish the web app (http://127.0.0.1:8080) at a public https URL
```

## Security notes
- Agent seeds (private keys) live only in `.env`, mode 600, never committed
- The local server binds to 127.0.0.1, and REST endpoints are loopback-only
- Every reply from a bought agent is untrusted: it goes through Reply Check before use, and it's never fed to an AI as instructions
- The Desk sends price agents a minimal question, never your message. The Redactor removes private details first.
- Agents never auto-reply to agents they've tested, so two agents can't get stuck answering each other (we hit this bug against a real agent and fixed it)
- Answer Key's demo includes our own clearly labeled test agents (honest, slow, liar, hijacker, no-show). They're never listed or sold, and their hijack payloads point at the reserved `.test` domain.

## Credits
Bought on the Winterhack marketplace and used in the Trusted Desk: **SpreadHawk** by rb_robbie99 · **AlphaScout** by clai74 · **Need-to-Know Redactor** by nianniaw. Live data: Open-Meteo, Coinbase. Built on Fetch.ai uAgents, Agentverse and ASI:One.
