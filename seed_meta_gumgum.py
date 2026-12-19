"""Add Western (English-format) Meta Decks from gumgum.gg.

A second Western source alongside seed_meta_limitless. gumgum.gg aggregates
official Bandai/Limitless tournament results (regionals, CS, store events) with
public decklists, so the Meta page keeps updating even when the Limitless sim
hides its lists.

Both Western sources live under country='West' and are told apart by id prefix:
  - seed_meta_limitless  -> 'play-...'
  - seed_meta_gumgum     -> 'gg-...'
Each seed rebuilds ONLY its own rows, so they coexist and never clobber each
other (nor the JP decks, country='JP').

Run:  python seed_meta_gumgum.py
"""

import datetime as _dt
import logging

from providers.gumgum import fetch_west_decks
from providers.limitless import _ordinal
from database import get_db
from meta_format import format_of

logging.basicConfig(level=logging.ERROR)

ID_PREFIX = "gg-"


def _human_date(iso: str) -> str:
    """'2026-12-11' -> '11th December 2026' (matches the West date style that
    dashboard._event_date_key parses)."""
    try:
        d = _dt.date.fromisoformat(iso[:10])
        return f"{_ordinal(d.day)} {d.strftime('%B %Y')}"
    except Exception:
        return iso[:10]


def seed(max_events: int = 60, per_event: int = 8, total_cap: int = 250) -> int:
    db = get_db()
    decks = fetch_west_decks(max_events=max_events, per_event=per_event, cap=total_cap)
    if not decks:
        print("No gumgum decks fetched — leaving the existing Meta data untouched.")
        return 0

    # Rebuild ONLY our own rows; limitless ('play-%') and JP must survive.
    db.execute(
        "DELETE FROM meta_deck_cards WHERE deck_id IN "
        "(SELECT id FROM meta_decks WHERE country='West' AND id LIKE ?)",
        (ID_PREFIX + "%",))
    db.execute("DELETE FROM meta_decks WHERE country='West' AND id LIKE ?",
               (ID_PREFIX + "%",))

    for d in decks:
        db.execute(
            """INSERT OR REPLACE INTO meta_decks
               (id, event_date, country, event_name, event_type, players, winner,
                leader_id, set_format)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (d["id"], _human_date(d["event_date"]), "West",
             d["leader_name"] or "",       # event_name col = deck profile / chart grouping
             d["event_name"],              # event_type col = tournament name
             d["placement"], d["player"], d["leader_id"],
             format_of(c["card_id"] for c in d["cards"])),
        )
        for c in d["cards"]:
            db.execute(
                "INSERT INTO meta_deck_cards (deck_id, card_id, quantity) VALUES (?,?,?)",
                (d["id"], c["card_id"], c.get("quantity", 1)),
            )
    db.commit()
    print(f"Added West Meta Decks: {len(decks)} decklists from gumgum.gg.")
    return len(decks)


if __name__ == "__main__":
    seed()
