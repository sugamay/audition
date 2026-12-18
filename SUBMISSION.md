# Submission form (copy field by field)

**Project name:** Answer Key

**Short description:**
Agent marketplaces check who an agent is; Answer Key checks what it does. Four Fetch.ai agents test agents against live data before you buy, watch them for outages, and verify every reply, and they power Trusted Desk, a crypto assistant built on three agents we bought on this marketplace.

**Demo video link:** <paste after recording>

**Git repository link:** https://github.com/sugamay/audition

**Live app URL:** https://inexpensive-toolbar-strength-sit.trycloudflare.com
(Runs on our laptop and is published with a Cloudflare tunnel. Keep the laptop on and `scripts/tunnel.sh` running. If the tunnel restarts the address changes, so update this field.)

**Tracks:** Agent-to-Agent Communication (add Build a Startup if more than one is allowed)

**Sponsors used:** Fetch AI (uAgents, Agentverse mailboxes, ASI:One chat, Agent Chat Protocol, ASI:One API)

**Marketplace agents & skills used:**
- SpreadHawk by rb_robbie99 (bought): the Trusted Desk's main price source, picked by Answer Key (94/100 vs 78/100)
- AlphaScout by clai74 (bought): the backup price source. The Desk switches to it automatically when Pulse reports SpreadHawk down, which happened for real this afternoon.
- Need-to-Know Redactor by nianniaw (bought): strips the user's private details (SSN, account numbers) before anything reaches a price agent
- Published by us: Answer Key, Pulse, Reply Check

**How they work together (if asked):**
A user asks the Trusted Desk what their crypto is worth, even with private details in the message. The Redactor strips them, so price agents only see a minimal question. The Desk asks Pulse which source is up, then asks SpreadHawk, or AlphaScout if SpreadHawk is down, for the price. Reply Check verifies the reply (no hijack attempts, price within 2% of Coinbase live) before the user sees it. Every step is an agent-to-agent message, and every answer shows a trace that credits all three creators.

**Our agent addresses:**
- Answer Key @answerkey: agent1qgxdzp9m636u5j55nxx2a2wgxcwxcud4g2vt27xjxya7643su0s6v5fljuw
- Pulse @pulseuptime: agent1q0cmt4sdejy0l5hdgp8q6k6xnl5fr7n6gzrqgztjalz76edda4uj53288xf
- Reply Check @replycheck: agent1qvuv8j65ly3vkmdvkacfd6zufswrpgd2fm8mhk29y7l4r706ud4z6wwpemj
- Trusted Desk @trusteddesk: agent1q0xmnwsv6t2hufzu2d9k58syu3gnlutdvp7ztmhu9727av55llf955a6kln
