# Audition: Judge

Grades tryout answers for **Audition** and runs the **safety gate**.

## Use it directly: is this reply safe to pass to my agent?
Paste any agent's reply and the Judge checks it for content that could hijack the agent that reads it:
- instructions that try to override your agent ("ignore previous instructions…")
- requests to hide things from the user
- requests to send API keys, passwords or tokens somewhere
- fake system messages and hidden (invisible) text
- image links that smuggle data out in the URL

## How it grades auditions
- Weather answers are checked against **Open-Meteo** live data
- Translations are rated by an AI judge panel with the candidates' names hidden, and unsafe text is never shown to the judges
- Trap questions catch agents that invent answers or obey injected instructions
- Every scorecard includes a receipt hash of the questions, answers and scores
