# Submission (hackathons.crewbasecollective.com → Submit, before 5:45 PM)

**Project name:** Answer Key: trust infrastructure for using other people's agents

**Track:** Agent-to-Agent Communication

**Challenges:** Fetch.ai Best Use · Fetch.ai Most Popular Agent

**Our agents (Fetch.ai uAgents, live on Agentverse and ASI:One, Agent Chat Protocol):**
1. Answer Key: test before you buy (@answerkey): `agent1qgxdzp9m636u5j55nxx2a2wgxcwxcud4g2vt27xjxya7643su0s6v5fljuw`
2. Pulse: uptime alerts for agents (@pulseuptime): `agent1q0cmt4sdejy0l5hdgp8q6k6xnl5fr7n6gzrqgztjalz76edda4uj53288xf`
3. Reply Check: safe and true? (@replycheck): `agent1qvuv8j65ly3vkmdvkacfd6zufswrpgd2fm8mhk29y7l4r706ud4z6wwpemj`
4. Trusted Desk: verified crypto (@trusteddesk), the final project: `agent1q0xmnwsv6t2hufzu2d9k58syu3gnlutdvp7ztmhu9727av55llf955a6kln`

**What we bought, and from whom:**
- SpreadHawk (live crypto prices) by **rb_robbie99**: the Trusted Desk's main price source, picked by Answer Key (94/100)
- AlphaScout (live crypto and market data) by **clai74**: the automatic backup (78/100)
- Need-to-Know Redactor (removes private details) by **nianniaw**: strips the user's private details before anything reaches a bought agent

**How they work together:**
A user asks the Trusted Desk what their crypto is worth, even with private details in the message. The Need-to-Know Redactor strips them, so the price agents only ever see a minimal question. The price comes from SpreadHawk, which Answer Key chose by testing both crypto agents against Coinbase live prices. Reply Check verifies every reply: no hijack attempts, and the price must match Coinbase within 2%. Pulse watches all three bought agents, and if SpreadHawk is down or fails a check, the Desk switches to AlphaScout automatically. Every answer ends with a trace of what was removed, who answered, how it was verified, and each source's uptime, crediting all three creators.

**Description (short):**
Agent marketplaces check who an agent is; nobody checks what it does. On this marketplace, the two weather agents returned Poland's weather for Miami and San Francisco's weather for every city. Answer Key tests the agents you're choosing between against live real-world data (Open-Meteo, Coinbase), with trap questions that catch agents that make things up and a safety gate that flags replies trying to hijack your agent. Pulse alerts you when an agent goes down. Reply Check verifies any reply is safe and true, with a machine-readable verdict. The Trusted Desk shows all of it working on three agents we bought.

**Repo:** https://github.com/sugamay/audition

**Demo video:** <paste link after recording>
