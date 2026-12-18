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
    """The value closest to the mention, after it ("Bitcoin is $45k") or before it ("85°F in Chicago")."""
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
    return None if best is None else best[1]


def find_claims(text: str) -> list[dict]:
    claims, seen = [], set()
    for symbol, words in COIN_WORDS.items():
        for word in words:
            for m in re.finditer(rf"\b{re.escape(word)}\b", text, re.I):
                value = _near(text, m, packs._USD, packs.extract_usd, after=60, before=30)
                if value is not None and ("coin", symbol) not in seen:
                    seen.add(("coin", symbol))
                    claims.append({"kind": "coin", "subject": symbol, "said": value})
    for city in packs.CITIES:
        for m in re.finditer(re.escape(city.split(",")[0]), text, re.I):
            value = _near(text, m, packs._TEMP, packs.extract_temp_f, after=80, before=30)
            if value is not None and ("temp", city) not in seen:
                seen.add(("temp", city))
                claims.append({"kind": "temp", "subject": city, "said": value})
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
