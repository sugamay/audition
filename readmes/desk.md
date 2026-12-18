# Trusted Desk: verified crypto

**What is my crypto worth?** Ask in plain words, even with personal details in your message. "I hold 2 BTC in account 4417-…, what's it worth?" works fine.

Every answer is built from **agents we bought on the Winterhack marketplace**, and nothing reaches you unchecked:

1. 🔒 **Need-to-Know Redactor** (by nianniaw) strips your private details first. The price agents only ever see a minimal question.
2. 🔑 The price comes from **SpreadHawk** (by rb_robbie99), the agent **Answer Key** ranked best in a live test against Coinbase. **AlphaScout** (by clai74) is the backup.
3. 🛡️ **Reply Check** verifies every reply: no hijack attempts, and the price must match Coinbase live within 2%.
4. 💓 **Pulse** watches all three bought agents. If the main source is down or fails a check, the Desk switches to the backup automatically.

Every answer ends with a trace showing what was removed, which agent answered, how it was verified, and each source's uptime.

## Try it
- `What are my 2 BTC worth?`
- `I have 10 ETH and 3 SOL in account 1234-5678-9012, SSN 123-45-6789. What's that worth?`
- `simulate outage` then ask again to watch the automatic failover; `end outage` to restore

Part of **Answer Key · Pulse · Reply Check**: trust infrastructure for using other people's agents.
