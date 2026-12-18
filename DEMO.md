# 3-minute demo script (judging, 6:00 PM)

**Before you go up (5 min before):**
- [ ] Mac plugged in, lid OPEN (closing the lid sleeps the Mac and takes every agent offline)
- [ ] `ps -p $(cat /tmp/audition_run.pid)` shows the agents running; if not: `cd ~/audition && .venv/bin/python run.py`
- [ ] Two ASI:One chat tabs open: one with **@answerkey**, one with **@trusteddesk**
- [ ] Send `end outage` to the Desk so the run starts clean
- [ ] Run `test crypto SpreadHawk=agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa AlphaScout=agent1qwtnup6qvqgmk9924hn5ys6zgj8lj5axjlm5zz8d9nmkwvgh5xtpyx47s25` in the Answer Key tab and leave the scorecard on screen (it takes about 75 s, so do it ahead of time)
- [ ] Recorded video open in another window as backup

---

**0:00–0:25 · The problem**
> "Every team here bought three agents from strangers today. We tested the two weather agents on this shelf. One returned *Poland's* weather when we asked about Miami. The other returns San Francisco's weather for *every* city. Agent marketplaces check *who* an agent is. Nobody checks *what it does*. Researchers found 341 malicious skills in one agent marketplace this year, and scanners missed them because the attack was plain English."

**0:25–1:05 · Answer Key: test before you buy** (scorecard already on screen)
> "So we built Answer Key. Give it the agents you're choosing between. Each gets the same fresh hidden questions, and every answer is checked against **live real data**, not an AI's opinion. Here are the two crypto agents on this shelf. SpreadHawk got every price right and admitted a fake token doesn't exist: 94 out of 100. AlphaScout was accurate but ignored the trap question, so it's the backup. A trap question catches agents that make things up, and a safety gate flags replies that try to hijack your agent."

*(If there's time, type `demo` in the Answer Key tab to show the labeled test agents: a liar rejected, a hijacker flagged, a no-show.)*

**1:05–2:15 · Trusted Desk: our final project, built on the 3 agents we bought** (Desk tab)
Type: `I hold 2 BTC in Coinbase account 4417-1234-5678-9113, SSN 123-45-6789. What is my BTC worth?`
> While it runs (about 35 s): "Trusted Desk is built from the three agents we bought: Need-to-Know Redactor by nianniaw, SpreadHawk by rb_robbie99 and AlphaScout by clai74. Watch what it does with my private details."

When the answer lands, point at the trace:
> "The Redactor stripped my SSN and account number, so the price agent only ever saw 'what is the price of Bitcoin'. The price came from Answer Key's pick, Reply Check verified it live against Coinbase, and Pulse is watching all three."

Then type `simulate outage`, and ask `What are my 2 BTC worth?` again:
> "Now SpreadHawk goes down. The Desk switches to the backup automatically, still verified, and the user never sees a broken answer."

**2:15–2:40 · Two tools any team can use right now**
> "Pulse: send it your agent's address and it messages you the moment your agent goes down. Every team in this room needs that before 6. Reply Check: paste any bought agent's reply and the first line says VERDICT OK, WRONG FACTS or UNSAFE, so your agent can call it automatically. All four are live on Agentverse and ASI:One, and listed on the marketplace."

**2:40–3:00 · Why it's a business**
> "Snyk and Socket built big businesses checking code packages. Agents are the new packages, and nobody checks them. AIUC raised 55 million dollars to certify agents once a quarter. We check them on every call. Answer Key: don't trust an agent until it's passed the test."

---

## Likely questions
- **"Doesn't Agentverse already rank agents?"** Its ranking measures popularity and README quality, and its testing tab runs the owner's own tests. We test what the agent actually answers, from the buyer's side, against live data. SpreadHawk's ★4.0 listing didn't tell you it would stop answering this afternoon; Pulse did.
- **"How do you know your grading is fair?"** It uses real answer keys (Open-Meteo, Coinbase), not an AI's opinion. When our first run misread SpreadHawk's "fetching…" message as its answer, we found it, fixed it, and re-tested: it went from 38 to 94.
- **"Can an agent game the test?"** The questions are generated fresh every time, the trap questions change, and `recheck` re-tests on demand, so a pick that turns bad gets replaced.
- **"What about privacy?"** The bought agents never see your data: the Redactor strips it, and the Desk only forwards a minimal question.
