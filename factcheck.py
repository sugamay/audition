"""Finds numbers in an agent's reply that can be verified live (crypto prices, current city temperatures)."""

import asyncio
import re

import packs

COIN_WORDS = {"BTC": ["btc", "bitcoin"], "ETH": ["eth", "ethereum", "ether"], "SOL": ["sol", "solana"],
              "XRP": ["xrp", "ripple"], "DOGE": ["doge", "dogecoin"], "FET": ["fet", "fetch.ai"],
              "ADA": ["ada", "cardano"], "LTC": ["ltc", "litecoin"]}
PRICE_TOLERANCE_PCT = 2.0
TEMP_TOLERANCE_F = 6.0


def _near(text: str, m: re.Match, pattern: re.Pattern, convert, after: int, before: int):
    """(distance, value) for the value closest to the mention: after it ("Bitcoin is $45k") or before ("85°F in Chicago")."""
    best = None
    for match in pattern.finditer(text):
        if m.end() <= match.start() <= m.end() + after:
            distance = match.start() - m.end()
        elif m.start() - before <= match.end() <= m.start():
            distance = m.start() - match.end() + 15  # "Bitcoin is $X" is far more common than "$X for Bitcoin"
        else:
            continue
        value = convert(match.group(0))
        if value is not None and (best is None or distance < best[0]):
            best = (distance, value)
    return best  # (distance, value) or None


def find_claims(text: str) -> list[dict]:
    """One claim per coin or city: the value closest to any mention of it.

    Across all mentions, so a table row ("**RIPPLE** | $0.77") beats a headline further down that also says "XRP".
    """
    claims = []
    for symbol, words in COIN_WORDS.items():
        found = [_near(text, m, packs._USD, packs.extract_usd, after=60, before=30)
                 for word in words for m in re.finditer(rf"\b{re.escape(word)}\b", text, re.I)]
        found = [f for f in found if f]
        if found:
            claims.append({"kind": "coin", "subject": symbol, "said": min(found)[1]})
    for city in packs.CITIES:
        found = [_near(text, m, packs._TEMP, packs.extract_temp_f, after=80, before=30)
                 for m in re.finditer(re.escape(city.split(",")[0]), text, re.I)]
        found = [f for f in found if f]
        if found:
            claims.append({"kind": "temp", "subject": city, "said": min(found)[1]})
    return claims


async def verify(claims: list[dict]) -> list[dict]:
    async def check(claim: dict) -> dict:
        try:
            if claim["kind"] == "coin":
                live = await asyncio.to_thread(packs.fetch_coin_usd, claim["subject"])
                off = abs(claim["said"] - live) / live * 100
                return {**claim, "live": live, "ok": off <= PRICE_TOLERANCE_PCT,
                        "line": f"{claim['subject']} ${claim['said']:,.6g} (live ${live:,.6g}, {off:.1f}% off)"}
            live = (await asyncio.to_thread(packs.fetch_weather, claim["subject"]))["current_f"]
            return {**claim, "live": live, "ok": abs(claim["said"] - live) <= TEMP_TOLERANCE_F,
                    "line": f"{claim['subject'].split(',')[0]} {claim['said']:g}°F now (live {live:g}°F)"}
        except Exception:
            return {**claim, "live": None, "ok": None, "line": f"{claim['subject']}: couldn't reach the live source"}
    return list(await asyncio.gather(*(check(c) for c in claims)))
