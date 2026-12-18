"""Agentverse lookups: find chat-capable agents, and name + rating for an address."""

import requests

from config import AGENTVERSE_API_KEY

SEARCH_URL = "https://agentverse.ai/v1/search/agents"
CHAT_PROTOCOL_DIGEST = "proto:30a801ed3a83f9a0ff0a9f1e6fe958cb91da1fc2218b153df7b6cbf87bd33d62"


def _label(agent: dict) -> str:
    rating = f" ★{agent['rating']:.1f} on Agentverse" if agent.get("rating") is not None else ""
    return f"{agent.get('name') or 'Agentverse agent'}{rating}"


def search(query: str, limit: int = 5) -> dict[str, str]:
    """Active, chat-capable agents from Agentverse search, as {address: label with their Agentverse rating}."""
    headers = {"Authorization": f"Bearer {AGENTVERSE_API_KEY}"} if AGENTVERSE_API_KEY else {}
    response = requests.post(SEARCH_URL, headers=headers, timeout=15, json={
        "search_text": query, "sort": "relevancy", "direction": "desc", "offset": 0, "limit": limit * 4})
    response.raise_for_status()
    found = {}
    for a in response.json().get("agents", []):
        chat_capable = any(p.get("digest") == CHAT_PROTOCOL_DIGEST for p in a.get("protocols") or [])
        if a.get("status") == "active" and not a.get("unresponsive") and chat_capable:
            found[a["address"]] = _label(a)
        if len(found) == limit:
            break
    return found


def label(address: str) -> str | None:
    """Name and Agentverse rating for an address, so scorecards can show both side by side."""
    try:
        response = requests.post(SEARCH_URL, json={"search_text": address, "limit": 3}, timeout=10)
        match = next((a for a in response.json().get("agents", []) if a.get("address") == address), None)
    except Exception:
        return None
    return _label(match) if match else None
