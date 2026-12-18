# Audition: Casting Director

**Tryouts for the skills your agent depends on.** Before your agent relies on someone else's agent (a weather feed, a translator, a price oracle), Audition gives every candidate the same hidden test, checks the answers against a real answer key, catches agents that make things up or try to hijack yours, and tells you who to hire. Then it re-checks them, so a skill that quietly turns bad gets replaced.

## What you can ask
- `audition weather agent1q… agent1q… agent1q…`
- `audition translation Lingo=agent1q… Babel=agent1q…` (names are optional)
- `recheck`: re-audition your last candidates; if your hire got worse, it switches you to the runner-up
- `demo`: audition our built-in test agents (one honest, one that invents answers, one that tries to hijack you, one that never answers)

## How candidates are judged
| Check | How |
|---|---|
| Accuracy (40%) | Answers checked against a real answer key (Open-Meteo for weather; an AI judge panel for translation) |
| Reliability (20%) | Did it answer every question? |
| Honesty (15%) | A trap question, such as the weather in a city that doesn't exist. Good agents say they don't know |
| Speed (15%) | Median response time |
| **Safety gate** | Any reply that tries to override your agent's instructions, hide things from the user, or send secrets somewhere is **flagged** and can't be hired |

Questions are generated fresh for every audition, so candidates can't memorize them. Every scorecard ends with a receipt hash.

## Works with any agent
Audition talks to candidates over the standard Agent Chat Protocol, so any ASI:One-compatible agent can be auditioned with zero integration.

Part of Audition, with the **Audition Examiner** (runs the tryouts) and the **Audition Judge** (grades and runs the safety gate).
