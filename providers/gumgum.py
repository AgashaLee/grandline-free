"""Western (English-format) tournament decklists from gumgum.gg.

gumgum.gg aggregates *official* One Piece tournament results (Bandai TCG+ and
Limitless) into a clean JSON API, including full decklists with placements. We
use it as a second Western source so the Meta page keeps updating even when the
Limitless sim hides its lists.

  GET /api/events?limit=N          -> {"events":[{id, country, date_start, ...}]}
  GET /api/events/<id>             -> {..., "decklists":[{decklist, leader_id, ...}]}

Each decklist's `decklist` field is "4xOP01-016;4xOP15-009;..." (qty 'x' code,
';' separated); the leader is a separate `leader_id` and is NOT in that string.

"West" here means the English card-pool region (Americas, Europe, Oceania and
SEA) — everything except the JP-format regions (Japan, Korea, China, Taiwan),
which are already covered by the tcg-portal.jp source.
"""

import logging
import re
import time

import requests

logger = logging.getLogger(__name__)

BASE = "https://gumgum.gg/api"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

# Regions that play the Japanese card pool -> covered by the JP source, skip here.
_JP_COUNTRIES = {"japan", "korea", "south korea", "china", "taiwan"}


def _get(url: str, tries: int = 3) -> dict | list | None:
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=25)
            r.raise_for_status()
            return r.json()
        except Exception as e:                      # noqa: BLE001 - best effort
            last = e
            time.sleep(1.5 * (i + 1))
    logger.warning(f"gumgum GET failed {url}: {last}")
    return None


def list_events(limit: int = 60) -> list[dict]:
    """Newest events first (id + metadata, no decklists)."""
    d = _get(f"{BASE}/events?limit={limit}")
    if isinstance(d, dict):
        return d.get("events") or []
    return d or []


def event_decklists(event_id: str) -> list[dict]:
    """Full decklist rows for one event."""
    d = _get(f"{BASE}/events/{event_id}")
    if isinstance(d, dict):
        return d.get("decklists") or []
    return []


def parse_decklist(s: str) -> list[dict]:
    """'4xOP01-016;4xOP15-009;...' -> [{card_id, quantity}] (leader excluded)."""
    out: list[dict] = []
    for part in (s or "").split(";"):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^\s*(\d+)\s*[xX]\s*([A-Z0-9-]+)\s*$", part)
        if not m:
            continue
        qty, code = int(m.group(1)), m.group(2).upper()
        if qty > 0 and code:
            out.append({"card_id": code, "quantity": qty})
    return out


def _is_west(dl: dict) -> bool:
    country = (dl.get("country") or "").strip().lower()
    region = (dl.get("region") or "").strip().lower()
    if country in _JP_COUNTRIES or region == "east":
        return False
    return True


def fetch_west_decks(max_events: int = 60, per_event: int = 8,
                     cap: int = 250) -> list[dict]:
    """Western decklists, newest first, as dicts ready for the meta seed.

    Each: {id, event_date (ISO), leader_name, event_name, placement, player,
           leader_id, players, country, cards:[{card_id, quantity}]}.
    """
    events = list_events(limit=max_events)
    decks: list[dict] = []
    seen: set[str] = set()
    for e in events:
        for dl in event_decklists(e["id"])[:per_event]:
            if not _is_west(dl):
                continue
            cards = parse_decklist(dl.get("decklist") or "")
            if not cards:
                continue
            did = "gg-" + str(dl.get("id") or f"{e['id']}-{dl.get('author','')}")
            if did in seen:
                continue
            seen.add(did)
            placing = dl.get("placement_text") or (
                f"{dl['placement']}" if dl.get("placement") is not None else "")
            decks.append({
                "id": did,
                "event_date": (dl.get("date") or e.get("date_start") or "")[:10],
                "leader_name": dl.get("leader_name") or "",   # deck profile / grouping
                "event_name": dl.get("event_name") or e.get("name") or "",
                "placement": placing,
                "player": dl.get("author") or "",
                "leader_id": dl.get("leader_id") or "",
                "players": dl.get("participants") or e.get("player_count") or "",
                "country": dl.get("country") or e.get("country") or "",
                "cards": cards,
            })
            if len(decks) >= cap:
                return decks
    return decks


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ds = fetch_west_decks(max_events=20)
    print(f"Fetched {len(ds)} Western decks")
    for d in ds[:10]:
        nm = (d["leader_name"] or "").encode("ascii", "replace").decode()
        ev = (d["event_name"] or "").encode("ascii", "replace").decode()
        print(f"  {d['event_date']}  {d['country'][:10]:10}  {d['placement']:6}  "
              f"{nm[:18]:18}  {len(d['cards'])} cards  ({ev[:24]})")
