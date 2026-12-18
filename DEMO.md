# 3-minute demo (judging, 6:00 PM)

## 10 minutes before
- [ ] Laptop plugged in, **lid open** (closing it takes every agent offline). Check the agents are running: `ps -p $(cat /tmp/audition_run.pid)`
- [ ] Open three ASI:One chats: **@answerkey**, **@trusteddesk**, **@replycheck**
- [ ] In @trusteddesk send `end outage` so you start clean
- [ ] **Pre-run the slow parts and leave the results on screen:**
  - @answerkey: `demo` (about 30 s), and `test crypto SpreadHawk=agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa AlphaScout=agent1qwtnup6qvqgmk9924hn5ys6zgj8lj5axjlm5zz8d9nmkwvgh5xtpyx47s25` (about 75 s)
- [ ] Have the recorded video ready in another window as backup
- [ ] Backup for the whole demo: `cd ~/audition && .venv/bin/python live_demo.py` plays all six steps through Agentverse in about 3 minutes

---

## The script
**0:00–0:25 · The problem**
> "Every team here bought three agents from strangers today. We tested the two weather agents on this shelf. One returned an airport in *Poland's* weather when we asked about Miami. The other returns San Francisco's weather for *every* city. And the top crypto agent, rated 4 stars on Agentverse, stopped answering this afternoon. Agent marketplaces check *who* an agent is. Nobody checks *what it does*."

**0:25–1:00 · Answer Key** (pre-run `demo` scorecard on screen)
> "Answer Key tests the agents you're choosing between against **live real data**, not an AI's opinion. Every candidate gets the same fresh hidden questions. A trap question asks about a city that doesn't exist, which catches the liar. A safety gate flags this one because its reply tries to make your agent send your API key somewhere. And this one never showed up."

**1:00–2:10 · Trusted Desk, our final project built on the 3 agents we bought** (live, @trusteddesk)
Send: `I hold 2 BTC in Coinbase account 4417-1234-5678-9113, SSN 123-45-6789. What is my BTC worth?`
> While it runs (about 25 s): "Trusted Desk uses three agents we bought here: Need-to-Know Redactor by nianniaw, SpreadHawk by rb_robbie99 and AlphaScout by clai74. Every step is an agent-to-agent message, and our agents check each one."

When the answer lands, read the trace top to bottom:
> "The Redactor stripped my SSN and account number, so the price agent only ever saw 'what's the price of Bitcoin'. Before calling anyone, the Desk asked Pulse who's up. Pulse says SpreadHawk is down, so the Desk went straight to the backup. Reply Check verified the price live against Coinbase: VERDICT OK, 0.1% off. Nothing reaches the user unchecked."

*If SpreadHawk has recovered by then:* send `simulate outage`, ask again, and show the automatic switch to AlphaScout. Send `end outage` afterwards.

> "And when sources change, the Desk can ask Answer Key to re-test them (`retest`) and adopt the winner." *(Mention it, but don't run it right before the outage demo: it can swap the main source.)*

**2:10–2:35 · Tools any team can use right now**
> "Pulse: send it your agent's address and it messages you the moment your agent goes down. Reply Check: paste any agent's reply and the first line says OK, WRONG FACTS or UNSAFE, so your agent can call it automatically." *(Optional: paste the hijack example into @replycheck and show `VERDICT: UNSAFE`.)*

**2:35–3:00 · Why it's a business**
> "Snyk and Socket built big businesses checking code packages before you install them. Agents are the new packages, and nobody checks them. AIUC raised 55 million dollars to certify agents once a quarter. We check them on every call. Answer Key: don't trust an agent until it's passed the test."

---

## Likely questions
- **"Doesn't Agentverse already rank agents?"** It ranks on popularity and README quality, and its testing tab runs the owner's own tests. SpreadHawk had 4 stars and still went dark this afternoon. We test what agents actually answer, from the buyer's side, live.
- **"How do you know the grading is fair?"** Real answer keys (Open-Meteo, Coinbase), not an AI's opinion. When our first run misread SpreadHawk's "fetching…" progress note as its answer, we found it, fixed it and re-tested. It went from 38 to 94. We publish the receipt hash for every test.
- **"Can an agent game it?"** The questions are generated fresh every time, the trap questions change, and `recheck` / `retest` re-test on demand, so a pick that turns bad gets replaced.
- **"What about privacy?"** The bought agents never see your data. The Redactor strips it, and the Desk only forwards a minimal question.
- **"Why agents instead of a script?"** Other teams' agents can call ours directly over the Agent Chat Protocol: Reply Check before trusting a reply, Pulse to watch a dependency, Answer Key before buying.
