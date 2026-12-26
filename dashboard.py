"""Web dashboard -- same shape as tennis_predictor.py.

Pure standard library (no flask). Serves ``dashboard.html`` at ``/`` and the
portfolio as JSON at ``/api/data``.

    python main.py dashboard    ->  http://127.0.0.1:8802

This is a *presentation* module, exactly like report.py: it reads the same
PricedHolding objects and knows nothing about HTTP price sources, caching or
currency conversion. Adding it required no change to the business logic.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import re
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
import fx
import auth
import indexnow
from cache import JsonCache
from cli import _parse_idr, _looks_like_card_code
from guides_content import GUIDES
from portfolio import (
    CollectionChanged,
    Holding,
    append_holding,
    compute_totals,
    load_collection,
    price_collection,
    remove_holding,
    update_holding,
)
from providers.base import BASE_VARIANT, ProviderPool, get_provider_for

HTML_PATH = config.BASE_DIR / "dashboard.html"

# --- Free site -> paid tracker funnel ---------------------------------------
#: The free pages (home, database, meta) are public and ad/affiliate supported;
#: they exist to send visitors to the paid tracker. Both links are
#: env-overridable so a deploy can retarget them without a code change.
TRACKER_URL = os.environ.get("TRACKER_URL", "https://optcg-app.up.railway.app")
WHOP_STORE_URL = os.environ.get("WHOP_STORE_URL", "https://whop.com/grand-line-store")

#: Pages anyone may read without a Whop membership. Everything else (the
#: tracker itself and the collection APIs) stays behind the gate.
PUBLIC_PAGES = {"/", "/database", "/meta", "/news", "/market", "/deck-builder", "/spoilers", "/guides", "/privacy", "/terms", "/about"}
PUBLIC_API = {"/api/database", "/api/meta", "/api/meta_ranking", "/api/news", "/api/market", "/api/price_history"}
#: Collection-mutating endpoints. They only make sense for a logged-in user, so
#: on the public (Whop-disabled) free deploy they are refused outright — the
#: free site must expose no unauthenticated write surface.
WRITE_API = {"/api/add", "/api/update", "/api/remove", "/api/settings"}

#: Rebuilding hits the price cache, not the network, but there is no reason to
#: redo it for every browser poll.
PAYLOAD_TTL_SECONDS = 60

#: Refuse absurd request bodies outright rather than reading them into memory.
MAX_BODY_BYTES = 64 * 1024

_LOCK = threading.Lock()
#: Payload cache, keyed by user (so one customer never sees another's data).
#: In single-user mode there is one key, "".
_CACHE: dict[str, dict] = {}
#: Serialises writes to a collection file (ThreadingHTTPServer handles requests
#: concurrently, and read-modify-write on a CSV is not atomic).
_WRITE_LOCK = threading.Lock()

#: Per-request context: which user's data this request operates on. Set by the
#: Handler from the session cookie before any endpoint runs.
_ctx = threading.local()


from database import get_db

def _current_user_key() -> str:
    """Cache/identity key for the request: the user id, or "" single-user."""
    return getattr(_ctx, "user_key", "") or ""


def _invalidate() -> None:
    """Drop the cached payload for the current user (after they change data)."""
    with _LOCK:
        _CACHE.pop(_current_user_key(), None)


def _read_user_currency(user_id: str) -> str | None:
    db = get_db()
    row = db.execute("SELECT display_currency FROM users WHERE id = ?", (user_id,)).fetchone()
    return (row["display_currency"] or "").upper() if row and row["display_currency"] else None


def _write_user_currency(user_id: str, code: str) -> None:
    db = get_db()
    db.execute("INSERT INTO users (id, display_currency) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET display_currency=excluded.display_currency", (user_id, code))
    db.commit()


def _current_display_currency() -> str:
    """Currency for the request in flight -- the logged-in user's own choice in
    multi-user mode, or the site-wide setting locally."""
    return getattr(_ctx, "display_currency", None) or config.DISPLAY_CURRENCY


def _meta() -> dict:
    """Settings the page needs regardless of whether there are any cards yet
    (currency list, grades, regions) -- so the pickers work even when empty."""
    cur = _current_display_currency()
    return {
        "regions": sorted(config.PROVIDER_BY_REGION),
        "default_region": config.DEFAULT_REGION,
        "grades": list(config.GRADE_CHOICES),
        "display_currency": cur,
        "currencies": sorted(config.CURRENCY_FORMAT),
        "currency_symbol": config.currency_format(cur)[0],
        "currency_decimals": config.currency_format(cur)[1],
        "multi_user": auth.WHOP_ENABLED,
        "username": getattr(_ctx, "username", "") or "",
    }


def _static(name: str) -> bytes:
    """Read a file from disk."""
    return (config.BASE_DIR / name).read_bytes()


# --- Same-origin card-image proxy -------------------------------------------
#: Card art lives on optcgapi.com, which sends no CORS header. The Deck Builder's
#: "Share as image" (html2canvas) can only draw card art onto an exportable
#: canvas when the images are same-origin, so it loads them through /img. To
#: avoid any SSRF, this proxy ONLY ever fetches https://optcgapi.com/... and
#: refuses everything else. Read-only, cached in memory.
_IMG_HOST = "optcgapi.com"
_IMG_CACHE: dict[str, tuple[bytes, str]] = {}
_IMG_CACHE_MAX = 4000


def _proxy_card_image(url: str) -> tuple[bytes, str] | None:
    """Fetch a card image from the one allowed host; None if not allowed/failed."""
    import urllib.request
    try:
        parts = urllib.parse.urlparse(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc != _IMG_HOST:
        return None  # host-locked: never fetch anything but optcgapi.com over https
    if url in _IMG_CACHE:
        return _IMG_CACHE[url]
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GrandLine/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                return None
            body = resp.read()
            ctype = resp.headers.get("Content-Type", "image/jpeg")
    except Exception:
        return None
    if not ctype.startswith("image/"):
        return None
    if len(_IMG_CACHE) >= _IMG_CACHE_MAX:
        _IMG_CACHE.clear()  # crude cap; card art is small and re-fetchable
    _IMG_CACHE[url] = (body, ctype)
    return _IMG_CACHE[url]


# Cloudflare Web Analytics beacon — injected into every page so pageviews are
# tracked even though the apex is DNS-only (grey cloud), where Cloudflare's
# automatic injection can't reach. Cookieless/privacy-friendly; loads from
# Cloudflare's CDN.
_CF_ANALYTICS = (
    "<!-- Cloudflare Web Analytics -->"
    "<script type=\"module\" src=\"https://static.cloudflareinsights.com/beacon.min.js\" "
    "data-cf-beacon='{\"token\": \"0d429c31874d480896ab0579c4160e42\"}'></script>"
    "<!-- End Cloudflare Web Analytics -->"
)

# Google AdSense publisher snippet — injected into the <head> of every public
# page for site verification and ad serving. Free site only (the paid tracker
# is a separate deploy). Publisher: ca-pub-6273450671668512.
_ADSENSE = (
    '<script async src="https://pagead2.googlesyndication.com/pagead/js/'
    'adsbygoogle.js?client=ca-pub-6273450671668512" crossorigin="anonymous"></script>'
)
# ads.txt — authorizes Google to sell this site's inventory (served at /ads.txt).
_ADS_TXT = b"google.com, pub-6273450671668512, DIRECT, f08c47fec0942fa0\n"


def _page(name: str) -> bytes:
    """Read an HTML page, filling in the site-wide funnel links.

    Keeps the Whop/tracker URLs in one place (and env-overridable) instead of
    hard-coded into three templates. Also injects the Cloudflare Web Analytics
    beacon before </body> so every page is tracked from one spot.
    """
    html = (config.BASE_DIR / name).read_text(encoding="utf-8")
    html = (html.replace("{{TRACKER_URL}}", TRACKER_URL)
                .replace("{{WHOP_URL}}", WHOP_STORE_URL))
    html = html.replace("</head>", _ADSENSE + "</head>", 1)
    html = html.replace("</body>", _CF_ANALYTICS + "</body>")
    return html.encode("utf-8")


def build_payload() -> dict:
    """Price the collection and return everything the page needs."""
    try:
        holdings = load_collection(_current_user_key())
    except Exception as exc:
        return {"error": str(exc), "rows": [], "totals": None, "empty": True, **_meta()}

    if not holdings:
        return {"error": "No cards yet — click “+ Add card” to add your first one.",
                "rows": [], "totals": None, "empty": True, **_meta()}

    cur = _current_display_currency()
    cache = JsonCache(config.CACHE_FILE, config.CACHE_TTL_HOURS)
    providers, rates = ProviderPool(cache), fx.RateBook(cache, cur)

    try:
        priced = price_collection(holdings, providers, rates, display_currency=cur)
    except fx.FxError as exc:
        return {"error": str(exc), "rows": [], "totals": None}
    totals = compute_totals(priced, display_currency=cur)

    rows = []
    for i, p in enumerate(priced):
        h = p.holding
        rows.append({
            # Position in collection.csv; edits send it back with the card id
            # and variant so a stale tab cannot modify the wrong row.
            "index": i,
            "variant_key": h.variant,
            "name": h.name,
            "card_id": h.card_id,
            "region": h.region,
            "grade": "" if h.grade == "raw" else h.grade,
            "condition": h.condition,
            "variant": "" if h.variant == BASE_VARIANT else h.variant,
            "qty": h.quantity,
            "buy": round(p.invested, 2),
            "buy_price": round(h.buy_price, 2),
            "buy_currency": h.buy_currency,
            "ok": p.ok,
            "currency": p.currency,
            "market_price": None if not p.ok else round(p.market_native, 2),
            "market_value": None if not p.ok else round(p.value, 2),
            "pl": None if not p.ok else round(p.pl, 2),
            "pl_pct": None if p.pl_pct is None else round(p.pl_pct, 2),
            # Trade-in (買取) value in the display currency, and the source's
            # stock flag (False = sold out = a demand signal). Both may be None.
            "buyback": None if p.buyback_value is None else round(p.buyback_value, 2),
            "buyback_native": None if p.buyback_native is None else round(p.buyback_native, 2),
            "in_stock": p.in_stock,
            "buy_url": p.buy_url,
        })

    return {
        "error": None,
        "rows": rows,
        **_meta(),
        "totals": {
            "invested": round(totals.invested, 2),
            "value": round(totals.value, 2),
            "pl": round(totals.pl, 2),
            "pl_pct": None if totals.pl_pct is None else round(totals.pl_pct, 2),
            "cards": sum(r["qty"] for r in rows if r["ok"]),
            "errors": totals.error_count,
            # Realistic "sell it all today" figure: sum of trade-in values for
            # the cards that have one (0 when no source offers a buy side).
            "sell_value": round(totals.sell_value, 2),
        },
        # Keep small rates meaningful: IDR->USD is ~0.0000589, which rounds to
        # zero at 4dp. Significant figures preserve it whatever the pair.
        "rates": {c: float(f"{r:.6g}") for c, r in rates.rates.items()},
        "fx_source": ", ".join(sorted(set(rates.sources.values()))) or "n/a",
        "provider": ", ".join(sorted({p.name for p in providers._by_region.values()})),
    }


def cached_payload(force: bool = False) -> dict:
    key = _current_user_key()
    with _LOCK:
        entry = _CACHE.get(key)
        if entry and not force and (time.time() - entry["built_at"]) < PAYLOAD_TTL_SECONDS:
            return dict(entry["payload"], built_at=entry["built_at"])

    fresh = build_payload()  # built outside the lock: pricing can be slow
    with _LOCK:
        _CACHE[key] = {"payload": fresh, "built_at": time.time()}
        return dict(fresh, built_at=_CACHE[key]["built_at"])


def _provider(region: str | None = None):
    """A provider for lookups, sharing the same on-disk price cache."""
    return get_provider_for(region or config.DEFAULT_REGION,
                            JsonCache(config.CACHE_FILE, config.CACHE_TTL_HOURS))


def _grade(payload: dict) -> str:
    """Read and validate a grade from a request, defaulting to raw."""
    grade = str(payload.get("grade") or "raw").strip().lower()
    if grade not in config.GRADE_CHOICES:
        raise ValueError(f"Unknown grade {grade!r}.")
    return grade


def _condition(payload: dict) -> str:
    cond = str(payload.get("condition") or "nm").strip().lower()
    if cond not in ("nm", "played"):
        raise ValueError(f"Unknown condition {cond!r}.")
    return cond


def _int(payload: dict, key: str, default: int | None = None) -> int | None:
    value = payload.get(key, default)
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must be a whole number.") from None


def api_lookup(payload: dict) -> dict:
    """Return every printing of a card, so the browser can offer the choice."""
    code = str(payload.get("card_id", "")).strip().upper()
    if not _looks_like_card_code(code):
        raise ValueError("That doesn't look like a card code. They look like OP15-118.")

    region = str(payload.get("region") or config.DEFAULT_REGION).lower()
    provider = _provider(region)
    printings = provider.list_printings(code)
    if not printings:
        raise ValueError(f"No {region.upper()} card found for {code}.")

    rate = fx.RateBook(JsonCache(config.CACHE_FILE, config.CACHE_TTL_HOURS))(provider.currency)
    return {
        "card_id": code,
        "region": region,
        "currency": provider.currency,
        "rate": rate,
        "printings": [
            {"variant": p.variant, "label": p.label, "price": p.price_usd, "name": p.name}
            for p in printings
        ],
    }


def api_add(payload: dict) -> dict:
    """Add a card. The variant must be one the provider actually lists."""
    code = str(payload.get("card_id", "")).strip().upper()
    if not _looks_like_card_code(code):
        raise ValueError("That doesn't look like a card code. They look like OP15-118.")

    buy = _parse_idr(str(payload.get("buy_price_idr") or payload.get("buy_price") or ""))
    if buy is None:
        raise ValueError("Enter what you paid, e.g. 220000 or 220k.")
    quantity = _int(payload, "quantity", 1)
    if quantity is None or quantity < 1:
        raise ValueError("Quantity must be at least 1.")

    region = str(payload.get("region") or config.DEFAULT_REGION).lower()
    if region not in config.PROVIDER_BY_REGION:
        raise ValueError(f"Unknown region {region!r}.")

    variant = str(payload.get("variant") or BASE_VARIANT).strip()
    printings = {p.variant: p for p in _provider(region).list_printings(code)}
    if printings and variant not in printings:
        raise ValueError("Pick which version of the card you own.")
    name = printings[variant].name if variant in printings else code
    grade = _grade(payload)
    condition = _condition(payload)

    with _WRITE_LOCK:
        append_holding(_current_user_key(),
                       Holding(name, code, buy, quantity, variant, region, grade, condition, config.DISPLAY_CURRENCY))
    _invalidate()
    return {"added": {"card_id": code, "variant": variant, "region": region, "grade": grade, "condition": condition, "quantity": quantity}}


def api_update(payload: dict) -> dict:
    """Change the buy price and/or quantity of an existing row."""
    index = _int(payload, "index")
    if index is None:
        raise ValueError("Missing row.")

    buy_raw = payload.get("buy_price_idr") or payload.get("buy_price")
    buy = None
    if buy_raw not in (None, ""):
        buy = _parse_idr(str(buy_raw))
        if buy is None:
            raise ValueError("Enter a valid amount, e.g. 220000 or 220k.")

    # grade is optional on update: only re-validate it if the field was sent.
    grade = _grade(payload) if "grade" in payload else None
    condition = _condition(payload) if "condition" in payload else None

    with _WRITE_LOCK:
        updated = update_holding(
            _current_user_key(),
            index,
            str(payload.get("card_id", "")),
            str(payload.get("variant") or BASE_VARIANT),
            buy_price=buy,
            quantity=_int(payload, "quantity"),
            grade=grade,
            condition=condition,
        )
    _invalidate()
    return {"updated": {"quantity": updated.quantity, "buy_price": updated.buy_price, "grade": updated.grade, "condition": updated.condition}}


def api_remove(payload: dict) -> dict:
    """Sell all or part of a row."""
    index = _int(payload, "index")
    if index is None:
        raise ValueError("Missing row.")

    with _WRITE_LOCK:
        kept = remove_holding(
            _current_user_key(),
            index,
            str(payload.get("card_id", "")),
            str(payload.get("variant") or BASE_VARIANT),
            quantity=_int(payload, "quantity"),
        )
    _invalidate()
    return {"remaining": None if kept is None else kept.quantity}


def api_settings(payload: dict) -> dict:
    """Change the reporting currency. Takes effect on the next refresh.

    In multi-user mode the choice is saved per-user (each member sees their own
    currency); locally it sets the single site-wide currency."""
    code = config.normalize_currency(str(payload.get("display_currency", "")))
    if auth.WHOP_ENABLED:
        user_id = _current_user_key()
        if not user_id:
            raise ValueError("Please log in to change your currency.")
        _write_user_currency(user_id, code)
        _ctx.display_currency = code
    else:
        config.set_display_currency(code)
    _invalidate()  # every figure on the page is now in a different currency
    return {"display_currency": code}


def api_image(payload: dict) -> dict:
    """Return a card's picture URL, fetched on demand when a name is clicked.

    The URL is cached so repeat clicks don't re-hit the source. Grade doesn't
    change the art, so it's ignored -- we look up by card + variant only.
    """
    code = str(payload.get("card_id", "")).strip().upper()
    if not _looks_like_card_code(code):
        raise ValueError("That doesn't look like a card code.")
    region = str(payload.get("region") or config.DEFAULT_REGION).lower()
    variant = str(payload.get("variant") or BASE_VARIANT)

    cache = JsonCache(config.CACHE_FILE, config.CACHE_TTL_HOURS)
    provider = get_provider_for(region, cache)
    key = f"img:{provider.name}:{code}:{variant}"

    cached = cache.get(key) or cache.get_stale(key)  # image URLs rarely change
    if isinstance(cached, str):
        return {"card_id": code, "variant": variant, "image": cached}

    printings = provider.list_printings(code)
    match = next((p for p in printings if p.variant == variant), None)
    image = (match.image_url if match else None) or (printings[0].image_url if printings else None)
    if image:
        cache.set(key, image)
    return {"card_id": code, "variant": variant, "image": image}


def api_deck_cost(payload: dict) -> dict:
    """Parse a decklist and calculate the cost to finish it based on the user's collection."""
    decklist_text = str(payload.get("decklist") or "").strip()
    if not decklist_text:
        raise ValueError("Please provide a decklist.")
        
    # Accept the common decklist formats: "4x OP01-016", "4 OP01-016",
    # "OP01-016 x4", and code + quantity on SEPARATE lines (what most deck
    # exporters and onepiecetopdecks produce).
    QTY = re.compile(r"^x?(\d+)x?$", re.IGNORECASE)
    CODE = re.compile(r"^([A-Za-z]{1,4}\d{0,2}-\d{1,4})$")
    tokens = decklist_text.replace(",", " ").split()
    required: dict[str, int] = {}
    pending_qty = None
    i = 0
    while i < len(tokens):
        mc = CODE.match(tokens[i])
        mq = QTY.match(tokens[i])
        if mc:
            code = mc.group(1).upper()
            if pending_qty is not None:
                qty, pending_qty = pending_qty, None
            elif i + 1 < len(tokens) and QTY.match(tokens[i + 1]):
                qty = int(QTY.match(tokens[i + 1]).group(1)); i += 1
            else:
                qty = 1
            required[code] = required.get(code, 0) + qty
        elif mq:
            pending_qty = int(mq.group(1))
        i += 1

    if not required:
        raise ValueError("Could not find any cards in the decklist. Use format '4x OP01-016'.")

    owned: dict[str, int] = {}
    holdings = load_collection(_current_user_key())
    for h in holdings:
        owned[h.card_id] = owned.get(h.card_id, 0) + h.quantity

    missing: dict[str, int] = {}
    for code, req_qty in required.items():
        own = owned.get(code, 0)
        if own < req_qty:
            missing[code] = req_qty - own

    cur = _current_display_currency()
    cache = JsonCache(config.CACHE_FILE, config.CACHE_TTL_HOURS)
    providers, rates = ProviderPool(cache), fx.RateBook(cache, cur)
    
    region = config.DEFAULT_REGION
    provider = providers(region)
    rate = rates(provider.currency)

    def _price_card(item):
        """Best-effort price for one card; a slow/failed lookup yields no price."""
        code, qty = item
        try:
            price = provider.get_price(code)
        except Exception:
            price = None
        try:
            buy_url = provider.get_buy_url(code)
        except Exception:
            buy_url = None
        try:
            name = provider.get_card_name(code) or code
        except Exception:
            name = code
        return {
            "card_id": code,
            "name": name,
            "missing_qty": qty,
            "unit_price": None if price is None else price * rate,
            "total_cost": None if price is None else price * rate * qty,
            "buy_url": buy_url,
        }

    # Price missing cards in parallel so a full deck finishes fast instead of
    # timing out ("Failed to fetch") on sequential live scrapes.
    import concurrent.futures as _cf
    with _cf.ThreadPoolExecutor(max_workers=8) as ex:
        missing_details = list(ex.map(_price_card, missing.items()))
    missing_details.sort(key=lambda r: r["card_id"])
    total_cost = sum(r["total_cost"] for r in missing_details if r["total_cost"])

    return {
        "required_cards": sum(required.values()),
        "owned_cards": sum(required.values()) - sum(missing.values()),
        "missing_cards_total": sum(missing.values()),
        "total_cost": total_cost,
        "missing_details": missing_details,
    }

#: Redundant collector-number / card-code OPTCGAPI puts in card names, in either
#: format it uses -- parenthesised "(OP02-093)"/"(112)" or dash-prefixed
#: " - OP14-041"/" - P-075" -- anywhere in the string (a variant word can follow
#: it). The card code is shown separately, so strip it. Word parentheticals like
#: "(Alternate Art)"/"(Manga)"/"(SP)" are kept.
_NAME_SUFFIX_RE = re.compile(
    r"\s*(?:-\s*[A-Za-z]{1,4}\d{0,2}-\d{1,4}"
    r"|\(\s*(?:[A-Za-z]{1,4}\d{0,2}-\d{1,4}|\d{1,4})\s*\))")
#: The errata note OPTCGAPI tacks on ("This card has been officially errata'd.").
#: Removed entirely from the effect text.
_ERRATA_SENTENCE_RE = re.compile(
    r"\s*This card has (?:been officially errata['’]?d|received an official errata)\.?",
    re.IGNORECASE)

#: A trailing "Disclaimer: ..." (reprint/border/copyright notes the data source
#: appends) is not part of the card's effect and isn't printed on the card, so
#: strip everything from that word to the end.
_DISCLAIMER_RE = re.compile(r"\s*Disclaimer\s*:.*$", re.IGNORECASE | re.DOTALL)


#: Bare rarity tag some names carry, e.g. "Enel (SPR)" -- not a descriptive
#: variant word, and the rarity is shown separately, so strip it from the name.
_NAME_RARITY_RE = re.compile(r"\s*\(\s*SPR\s*\)", re.IGNORECASE)

#: Printing/variant descriptor a card name carries, e.g. "Belo Betty (Alternate
#: Art)" or "Crocodile (Parallel)". The printing is shown by its own tag/badge,
#: so strip the parenthetical from the display name to leave the base name.
_NAME_VARIANT_RE = re.compile(
    r"\s*\(\s*(?:Alternate Art|Super Alternate Art|Super Leader Alternate Art"
    r"|Full Art|Manga|Parallel|Sp|Box Topper|Wanted Poster|Jolly Roger Foil"
    r"|Textured Foil)\s*\)", re.IGNORECASE)


def _clean_card_name(name: str | None) -> str:
    if not name:
        return name or ""
    name = _NAME_VARIANT_RE.sub(
        "", _NAME_RARITY_RE.sub("", _NAME_SUFFIX_RE.sub("", name)))
    return re.sub(r"\s{2,}", " ", name).strip()


def _clean_effect_text(text: str | None) -> str | None:
    if not text:
        return text
    t = _ERRATA_SENTENCE_RE.sub("", text)
    t = _DISCLAIMER_RE.sub("", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def api_database(payload: dict) -> dict:
    """Return the global card catalog for the public Database page.

    A single ``set=OP-01`` filter narrows it to one set (lighter payload).

    ``card_text`` is included for the click-to-zoom detail view. Prices are NOT
    sent here: the free site hides them (the Buy button goes to Indonesian
    marketplaces), and market prices stay a paid-tracker feature only.
    """
    db = get_db()
    set_id = (payload.get("set") or "").strip() if isinstance(payload, dict) else ""
    cols = ("card_id, name, set_id, set_name, rarity, card_type, card_color, "
            "card_cost, card_power, card_text, attribute, counter, sub_types, "
            "life, image_url")
    if set_id:
        rows = db.execute(f"SELECT {cols} FROM cards WHERE set_id=? ORDER BY card_id", (set_id,)).fetchall()
    else:
        rows = db.execute(f"SELECT {cols} FROM cards ORDER BY set_id, card_id").fetchall()
    cards = [dict(r) for r in rows]

    # Attach event/bonus alternate artwork (shown in the card's zoom, not the grid).
    # Table may not exist yet if seed_alt_arts.py hasn't been run -- treat as none.
    try:
        alt: dict[str, list[str]] = {}
        seen_alt: dict[str, set] = {}
        for cid, url in db.execute("SELECT card_id, image_url FROM card_alt_arts"):
            # De-dupe case-insensitively: the same art saved under two casings
            # (e.g. ...EB24.png / ...eb24.png) 404s on the case-sensitive server.
            key = (url or "").lower()
            if not url or key in seen_alt.setdefault(cid, set()):
                continue
            seen_alt[cid].add(key)
            alt.setdefault(cid, []).append(url)
        for c in cards:
            arts = alt.get(c["card_id"])
            if arts:
                c["alt_arts"] = arts
    except Exception:
        pass

    # Attach per-printing prices (base + alt-art/parallel) so the detail modal can
    # show a price for each version. Table may not exist yet -> treat as none.
    try:
        vmap: dict[str, list[dict]] = {}
        for r in db.execute(
                """SELECT card_id, variant_label, rarity, market_price, is_base, image_url
                     FROM card_variants WHERE market_price IS NOT NULL"""):
            vmap.setdefault(r["card_id"], []).append({
                "label": r["variant_label"] or "Base", "rarity": r["rarity"],
                "price": r["market_price"], "is_base": r["is_base"],
                "image": r["image_url"],
            })
        # The catalog's image_url can be a parallel by mistake; show the same
        # featured print the card page does (plain base, else dearest with art)
        # so the grid, set/leader thumbnails and the detail page all match.
        base_img = _base_image_map(db, [c["card_id"] for c in cards])
        for c in cards:
            if base_img.get(c["card_id"]):
                c["image_url"] = base_img[c["card_id"]]
            vs = vmap.get(c["card_id"])
            if vs:
                # Base first, then priciest variants.
                vs.sort(key=lambda v: (0 if v["is_base"] else 1, -(v["price"] or 0)))
                # Number repeated labels so identical-looking rows are
                # distinguishable (e.g. two "Alternate Art" -> "Alternate Art" +
                # "Alternate Art 2").
                counts: dict = {}
                for v in vs:
                    counts[v["label"]] = counts.get(v["label"], 0) + 1
                seen: dict = {}
                for v in vs:
                    if counts[v["label"]] > 1:
                        seen[v["label"]] = seen.get(v["label"], 0) + 1
                        if seen[v["label"]] > 1:
                            v["label"] = f'{v["label"]} {seen[v["label"]]}'
                c["variants"] = vs
    except Exception:
        pass

    # Tidy the display name (drop the redundant "(OP02-093)"/"(112)" suffix) and
    # remove OPTCGAPI's errata sentence from the effect text.
    for c in cards:
        c["name"] = _clean_card_name(c.get("name"))
        if "card_text" in c:
            c["card_text"] = _clean_effect_text(c.get("card_text"))

    return {"cards": cards}

def api_meta(payload: dict) -> dict:
    """Return all meta decks with their cards."""
    import portfolio
    decks = portfolio.get_meta_decks()
    return {"decks": decks}


#: Leader tier by share of tournament decks in the window (tuned to the sample).
_TIER_CUTS = (("S", 10.0), ("A", 5.0), ("B", 2.0), ("C", 0.0))


def _placement_rank(p) -> int:
    """Numeric finish from a placement label; 1 = win, 99 = unknown."""
    s = (p or "").strip().lower()
    if not s:
        return 99
    if "winner" in s or "champion" in s or s.startswith("1st"):
        return 1
    if "runner" in s or s.startswith("2nd"):
        return 2
    if s.replace(" ", "") == "top8":
        return 8
    m = re.match(r"(\d+)", s)
    return int(m.group(1)) if m else 99


def api_meta_ranking(payload: dict) -> dict:
    """Data-driven leader tier ranking from tournament decks (West + Japan).

    Ranks leaders by their share of decks in the selected region + time window,
    with win / top-cut counts and a trend arrow (their share in the recent half
    of the window vs the prior half). Computed from real results, not opinion.
    """
    p = payload if isinstance(payload, dict) else {}
    region = str(p.get("region", "all")).lower()          # all | jp | west
    try:
        window = int(p.get("window", 60))                 # days; <= 0 = all time
    except (TypeError, ValueError):
        window = 60
    db = get_db()
    rows = db.execute(
        "SELECT leader_id, event_date, country, players FROM meta_decks "
        "WHERE leader_id<>''").fetchall()
    today = _dt.date.today()
    half = (window / 2.0) if window > 0 else 30.0

    agg: dict[str, dict] = {}
    total = recent_total = prior_total = 0
    for r in rows:
        if region == "jp" and (r["country"] or "") != "JP":
            continue
        if region == "west" and (r["country"] or "") != "West":
            continue
        d = _event_date_key(r["event_date"])
        if d == _dt.date.min:
            continue
        da = (today - d).days
        if da < 0 or (window > 0 and da > window):
            continue
        a = agg.setdefault(r["leader_id"], {"decks": 0, "wins": 0, "topcut": 0,
                                            "recent": 0, "prior": 0})
        a["decks"] += 1
        total += 1
        rank = _placement_rank(r["players"])
        if rank == 1:
            a["wins"] += 1
        if rank <= 8:
            a["topcut"] += 1
        if da <= half:
            a["recent"] += 1
            recent_total += 1
        elif da <= half * 2:
            a["prior"] += 1
            prior_total += 1

    def tier(share: float) -> str:
        for name, cut in _TIER_CUTS:
            if share >= cut:
                return name
        return "C"

    def trend(a: dict) -> str:
        if recent_total < 10 or prior_total < 10:
            return "flat"   # not enough to compare halves reliably
        rs = a["recent"] / recent_total * 100
        ps = a["prior"] / prior_total * 100
        if rs - ps >= 1.5:
            return "up"
        if ps - rs >= 1.5:
            return "down"
        return "flat"

    ranking = []
    for lid, a in agg.items():
        if a["decks"] < 3:                # drop tiny samples (noise)
            continue
        c = db.execute("SELECT name, image_url, card_color FROM cards WHERE card_id=?",
                       (lid,)).fetchone()
        share = round(a["decks"] / total * 100, 1) if total else 0.0
        ranking.append({
            "leader_id": lid,
            "name": _clean_card_name(c["name"]) if c and c["name"] else lid,
            "color": (c["card_color"] if c and c["card_color"] else ""),
            "image_url": (c["image_url"] if c and c["image_url"] else ""),
            "decks": a["decks"], "wins": a["wins"], "topcut": a["topcut"],
            "share": share, "tier": tier(share), "trend": trend(a),
        })
    ranking.sort(key=lambda x: (-x["decks"], -x["share"]))

    return {
        "ranking": ranking, "total": total, "window": window,
        "region": region, "leaders": len(ranking),
    }


#: Cards below this baseline price are excluded from the movers list: a $0.03 ->
#: $0.06 penny card is a "+100%" mover that means nothing and would swamp the
#: real signal. Kept modest so genuine sub-$1 movers still show.
_MOVER_MIN_PRICE = 0.25

#: Sanity ceiling on a single window's move, expressed as a PRICE RATIO
#: (max(old,new) / min(old,new)) because prices move multiplicatively. OPTCGAPI
#: occasionally emits a garbage price for a card on one snapshot (e.g. a common
#: that reads ~$1075 one day, $0.43 the next), which then surfaces as a +700%
#: gainer or a -100% loser -- pure data noise that swamps the real signal. A
#: ratio guard catches BOTH directions symmetrically (a plain percentage ceiling
#: misses the loss side, since a bogus drop is bounded at -100% however corrupt
#: the baseline was). 5x  = +400% up or -80% down; the observed glitches are 7-8x
#: (gains) and 100-2500x (losses), while real card moves stay under ~3x, so this
#: cleanly separates them. The corrupt snapshot still ages out of the window on
#: its own; this just stops it polluting movers meanwhile and guards future ones.
_MOVER_MAX_RATIO = 5.0


def _market_jp(db, window: int) -> dict:
    """Japan Market Watch: yen movers from the Yuyu-tei snapshots
    (``price_history_jp``, one base price per card). Mirrors the West logic but
    joins the catalog directly (no per-printing variants in v1) and returns JPY."""
    try:
        dates = [r[0] for r in db.execute(
            "SELECT DISTINCT date FROM price_history_jp ORDER BY date").fetchall()]
    except Exception:
        return {"ready": False, "reason": "no-history", "market": "jp", "currency": "JPY"}
    if len(dates) < 2:
        return {"ready": False, "reason": "collecting", "market": "jp", "currency": "JPY",
                "days": len(dates), "latest": dates[-1] if dates else None}

    latest = dates[-1]
    cutoff = (_dt.date.fromisoformat(latest) - _dt.timedelta(days=window)).isoformat()
    baseline = next((d for d in reversed(dates) if d <= cutoff), dates[0])
    if baseline == latest:
        baseline = dates[0]

    rows = db.execute(
        """SELECT n.card_id AS card_id, c.name AS name, c.set_name AS set_name,
                  c.rarity AS rarity, c.image_url AS image_url,
                  o.price AS old_price, n.price AS new_price
             FROM price_history_jp n
             JOIN price_history_jp o ON o.card_id = n.card_id AND o.date = ?
             JOIN cards c            ON c.card_id = n.card_id
            WHERE n.date = ? AND o.price >= 50 AND o.price > 0""",
        (baseline, latest),
    ).fetchall()

    movers = []
    for r in rows:
        old, new = r["old_price"], r["new_price"]
        if not old:
            continue
        pct = round((new - old) / old * 100, 1)
        if pct == 0:
            continue
        if new <= 0 or max(old, new) / min(old, new) > _MOVER_MAX_RATIO:
            continue
        movers.append({
            "card_id": r["card_id"], "name": _clean_card_name(r["name"]),
            "set_name": r["set_name"],
            "rarity": r["rarity"], "image_url": r["image_url"],
            "pct": pct, "price": round(new, 2), "diff": round(new - old, 2),
        })
    movers.sort(key=lambda m: m["pct"], reverse=True)
    gainers = [m for m in movers if m["pct"] > 0][:50]
    losers = sorted([m for m in movers if m["pct"] < 0], key=lambda m: m["pct"])[:50]
    return {
        "ready": True, "latest": latest, "baseline": baseline, "window": window,
        "market": "jp", "currency": "JPY", "compared": len(movers),
        "gainers": gainers, "losers": losers,
    }


def api_market(payload: dict) -> dict:
    """Biggest price gainers / losers for the free Market Watch page.

    Reads the ``price_history`` log written by ``snapshot_prices.py`` and returns
    percentage movers over a window (default 7 days). Deliberately returns **no
    dollar prices** -- only percent change, rank and direction -- because raw
    prices stay a paid-tracker feature on the free site. Exact prices are the
    upsell.

    Until at least two distinct snapshot days exist the page has nothing to
    compare, so we return ``ready: False`` and the frontend shows a
    "collecting data" state instead of an empty table.
    """
    db = get_db()
    try:
        window = int((payload or {}).get("window", 7))
    except (TypeError, ValueError):
        window = 7
    window = max(1, min(window, 90))

    # Japan market (Yuyu-tei, ¥) is a separate snapshot table -- handled apart
    # from the West (OPTCGAPI, $) logic below.
    if str((payload or {}).get("market", "")).lower() == "jp":
        return _market_jp(db, window)

    # Value tier: min baseline price to qualify. Lets visitors surface high-value
    # movers (e.g. $20+ manga/SEC/alt-art) instead of only volatile penny cards,
    # WITHOUT exposing exact prices (only the tier label is shown). Restricted to
    # a fixed set so an arbitrary value can't be probed to reveal a price.
    try:
        min_price = float((payload or {}).get("min", _MOVER_MIN_PRICE))
    except (TypeError, ValueError):
        min_price = _MOVER_MIN_PRICE
    if min_price not in (0.25, 5.0, 20.0):
        min_price = _MOVER_MIN_PRICE
    limit = 50

    # No history table yet (snapshot job never ran) -> not ready.
    try:
        dates = [r[0] for r in db.execute(
            "SELECT DISTINCT date FROM price_history ORDER BY date").fetchall()]
    except Exception:
        return {"ready": False, "reason": "no-history"}

    if len(dates) < 2:
        return {"ready": False, "reason": "collecting",
                "days": len(dates), "latest": dates[-1] if dates else None}

    latest = dates[-1]
    # Baseline = newest snapshot at or before (latest - window); if the log is
    # younger than the window, fall back to the earliest snapshot we have.
    cutoff = (_dt.date.fromisoformat(latest) - _dt.timedelta(days=window)).isoformat()
    baseline = next((d for d in reversed(dates) if d <= cutoff), dates[0])
    if baseline == latest:
        baseline = dates[0]

    # Prefer per-printing prices (base + alt-arts) so pricey alt-arts show up as
    # their own movers; fall back to the base-only catalog if variants aren't seeded.
    try:
        has_variants = db.execute("SELECT 1 FROM card_variants LIMIT 1").fetchone() is not None
    except Exception:
        has_variants = False

    if has_variants:
        rows = db.execute(
            """SELECT v.card_id AS card_id, v.name AS name, c.set_name AS set_name,
                      v.rarity AS rarity, v.image_url AS image_url,
                      v.variant_label AS variant_label, v.is_base AS is_base,
                      o.price AS old_price, n.price AS new_price
                 FROM price_history n
                 JOIN price_history o  ON o.card_id = n.card_id AND o.date = ?
                 JOIN card_variants v  ON v.variant_id = n.card_id
                 LEFT JOIN cards c     ON c.card_id = v.card_id
                WHERE n.date = ? AND o.price >= ? AND o.price > 0""",
            (baseline, latest, min_price),
        ).fetchall()
    else:
        rows = db.execute(
            """SELECT n.card_id AS card_id, c.name AS name, c.set_name AS set_name,
                      c.rarity AS rarity, c.image_url AS image_url,
                      '' AS variant_label, 1 AS is_base,
                      o.price AS old_price, n.price AS new_price
                 FROM price_history n
                 JOIN price_history o ON o.card_id = n.card_id AND o.date = ?
                 JOIN cards c        ON c.card_id = n.card_id
                WHERE n.date = ? AND o.price >= ? AND o.price > 0""",
            (baseline, latest, min_price),
        ).fetchall()

    movers = []
    for r in rows:
        old, new = r["old_price"], r["new_price"]
        pct = round((new - old) / old * 100, 1)
        if pct == 0:
            continue
        # Drop physically-implausible single-window moves (both directions):
        # these are OPTCGAPI snapshot glitches, not real price action. Compared
        # by price ratio so a corrupt high baseline (-100%-ish loser) is caught
        # too, not just a corrupt low one (huge gainer). See _MOVER_MAX_RATIO.
        if new <= 0 or max(old, new) / min(old, new) > _MOVER_MAX_RATIO:
            continue
        movers.append({
            "card_id": r["card_id"], "name": _clean_card_name(r["name"]),
            "set_name": r["set_name"],
            "rarity": r["rarity"], "image_url": r["image_url"],
            "variant_label": r["variant_label"] or "", "is_base": r["is_base"],
            "pct": pct, "price": round(new, 2), "diff": round(new - old, 2),
        })

    movers.sort(key=lambda m: m["pct"], reverse=True)
    gainers = [m for m in movers if m["pct"] > 0][:limit]
    losers = [m for m in movers if m["pct"] < 0]
    losers.sort(key=lambda m: m["pct"])
    losers = losers[:limit]

    return {
        "ready": True,
        "latest": latest,
        "baseline": baseline,
        "window": window,
        "min": min_price,
        "market": "west",
        "currency": "USD",
        "compared": len(movers),
        "gainers": gainers,
        "losers": losers,
    }


def api_price_history(payload: dict) -> dict:
    """Daily price points for a card's printings, for the popup's history chart.

    Returns one series per printing (base + priced variants) that has any logged
    history, each a list of {date, price} from the ``price_history`` snapshots.
    """
    db = get_db()
    card_id = (payload.get("card_id") or "").strip().upper() if isinstance(payload, dict) else ""
    if not card_id:
        return {"series": []}
    try:
        vids = db.execute(
            """SELECT variant_id, variant_label, is_base FROM card_variants
                WHERE card_id=? ORDER BY is_base DESC, market_price DESC""",
            (card_id,)).fetchall()
    except Exception:
        vids = []
    if not vids:  # no variant table -> just the base, keyed by card_id
        vids = [{"variant_id": card_id, "variant_label": "", "is_base": 1}]

    series = []
    for v in vids:
        try:
            pts = db.execute(
                "SELECT date, price FROM price_history WHERE card_id=? ORDER BY date",
                (v["variant_id"],)).fetchall()
        except Exception:
            pts = []
        if not pts:
            continue
        series.append({
            "label": v["variant_label"] or "Base", "is_base": v["is_base"],
            "points": [{"date": p["date"], "price": p["price"]} for p in pts],
        })
    return {"series": series}


#: Aggregated One Piece TCG news via Google News RSS (free, no key, legal to
#: syndicate headlines). Cached in memory so we hit Google at most twice an hour.
_NEWS_CACHE: dict = {"at": 0.0, "items": []}
_NEWS_TTL = 1800  # seconds
_NEWS_MAX = 60    # how many headlines to keep (was hard-capped at 18)
_NEWS_URL = ("https://news.google.com/rss/search?"
             "q=%22one+piece+card+game%22&hl=en-US&gl=US&ceid=US:en")


_NEWS_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def _own_posts() -> list:
    """The site's own featured posts, from an editable own_posts.json.
    Read fresh each call so edits show up immediately (no 30-min wait)."""
    try:
        p = config.BASE_DIR / "own_posts.json"
        if p.exists():
            text = (p.read_text(encoding="utf-8")
                    .replace("{{WHOP_URL}}", WHOP_STORE_URL)
                    .replace("{{TRACKER_URL}}", TRACKER_URL))
            data = json.loads(text)
            return data if isinstance(data, list) else []
    except Exception:
        pass
    return []


# A "From Grand Line" post generated from our OWN auto-updating data (Market
# Watch movers) so News stays fresh even when external news is quiet. Cached so
# we don't recompute the market join on every page load.
_DD_CACHE: dict = {"at": 0.0, "post": None}
_DD_TTL = 1800


def _movers_post() -> dict | None:
    now = time.time()
    if now - _DD_CACHE["at"] < _DD_TTL:
        return _DD_CACHE["post"]
    post = None
    try:
        m = api_market({"window": 7})
        gainers = m.get("gainers") if isinstance(m, dict) else None
        if m.get("ready") and gainers:
            top = gainers[:4]
            parts = [f'{(g.get("name") or g.get("card_id"))} +{int(round(g["pct"]))}%'
                     for g in top]
            post = {
                "title": "📈 This week's biggest price movers",
                "body": "Biggest 7-day gainers: " + ", ".join(parts)
                        + ". See the full list on Market Watch.",
                "date": m.get("latest") or "",
                "link": "/market",
                "image": "/assets/market-card.jpg",
            }
    except Exception:
        post = None
    _DD_CACHE["post"], _DD_CACHE["at"] = post, now
    return post


# Active English One Piece TCG YouTube channels (the official channels are stale
# / multi-game, so we use community channels). Pulled via each channel's Atom feed.
_YT_CHANNELS = [
    ("Joy Boys", "UC4H1zHvU2Z2YLo4MC42Flqg"),
    ("StrawHatBrother", "UCdjjbk1udeQAV6EASIrCN0Q"),
]
_YT_CACHE: dict = {"at": 0.0, "items": []}
_YT_TTL = 1800
_YT_MAX_PER = 6


def _youtube_items() -> list:
    """Recent videos from our OP TCG YouTube channels, shaped as news items."""
    now = time.time()
    if _YT_CACHE["items"] and now - _YT_CACHE["at"] < _YT_TTL:
        return _YT_CACHE["items"]
    import urllib.request
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "media": "http://search.yahoo.com/mrss/"}
    out = []
    for name, cid in _YT_CHANNELS:
        try:
            url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
            req = urllib.request.Request(url, headers={"User-Agent": _NEWS_UA})
            with urllib.request.urlopen(req, timeout=15) as resp:
                root = ET.fromstring(resp.read())
        except Exception:
            continue
        for e in root.findall("a:entry", ns)[:_YT_MAX_PER]:
            title = (e.findtext("a:title", namespaces=ns) or "").strip()
            link_el = e.find("a:link", ns)
            link = link_el.get("href") if link_el is not None else ""
            pub = (e.findtext("a:published", namespaces=ns) or "").strip()
            try:
                ts = _dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).timestamp() if pub else 0.0
            except Exception:
                ts = 0.0
            thumb_el = e.find("media:group/media:thumbnail", ns)
            out.append({
                "title": title,
                "link": link,
                "source": f"YouTube · {name}",
                "date": pub,
                "image": thumb_el.get("url") if thumb_el is not None else "",
                "_ts": ts,
            })
    if out:
        _YT_CACHE["items"], _YT_CACHE["at"] = out, now
    return out if out else _YT_CACHE["items"]


def _google_news_items() -> list:
    """Recent OP TCG headlines from Google News RSS (cached), each with a _ts."""
    now = time.time()
    if _NEWS_CACHE["items"] and now - _NEWS_CACHE["at"] < _NEWS_TTL:
        return _NEWS_CACHE["items"]
    import email.utils
    import urllib.request
    import xml.etree.ElementTree as ET
    try:
        req = urllib.request.Request(_NEWS_URL, headers={"User-Agent": _NEWS_UA})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
    except Exception:
        return _NEWS_CACHE["items"]  # serve last-good on failure
    items = []
    for it in root.findall(".//item"):
        title = (it.findtext("title") or "").strip()
        src = it.find("source")
        source = (src.text or "").strip() if src is not None else ""
        if source and title.endswith(f" - {source}"):
            title = title[: -(len(source) + 3)].strip()
        pub = (it.findtext("pubDate") or "").strip()
        try:
            ts = email.utils.parsedate_to_datetime(pub).timestamp() if pub else 0.0
        except Exception:
            ts = 0.0
        items.append({
            "title": title,
            "link": (it.findtext("link") or "").strip(),
            "source": source,
            "date": pub,
            "_ts": ts,
        })
    items.sort(key=lambda x: x["_ts"], reverse=True)
    items = items[:_NEWS_MAX]
    if items:
        _NEWS_CACHE["items"], _NEWS_CACHE["at"] = items, now
    return items


def api_news(payload: dict | None = None) -> dict:
    """Return the site's own featured posts (incl. a data-driven movers recap)
    plus recent OP TCG news — Google News headlines + our YouTube channels —
    merged newest-first."""
    # Order: news announcements → auto price-movers card → pinned CTA last
    # (a post with "pin":"last", e.g. the Welcome/tracker card).
    posts = _own_posts()
    cta = [p for p in posts if p.get("pin") == "last"]
    featured = [p for p in posts if p.get("pin") != "last"]
    mv = _movers_post()
    if mv:
        featured = featured + [mv]
    featured = featured + cta

    merged = list(_google_news_items()) + list(_youtube_items())
    merged.sort(key=lambda x: x.get("_ts", 0.0), reverse=True)
    merged = merged[:_NEWS_MAX]
    items = [{k: v for k, v in x.items() if k != "_ts"} for x in merged]

    if not items and not featured:
        return {"featured": featured, "items": [],
                "error": "News is unavailable right now — try again soon."}
    return {"featured": featured, "items": items}


# ===========================================================================
# Server-rendered, crawlable SEO pages: /card/<code> and /leader/<code>.
# These turn data already in the DB into real URLs Google can index (unlike the
# JS popups on /database and /meta), and cross-link to build an internal graph.
# ===========================================================================
_SITE_URL = os.environ.get("SITE_URL", "https://grandline.id").rstrip("/")

#: Default share image for pages without their own artwork (home, market, meta,
#: news, database, privacy, terms). Card/leader pages pass the card art instead.
_OG_BANNER = f"{_SITE_URL}/assets/og-banner.jpg"
_SITE_NAME = "Grand Line"


def _h(s) -> str:
    return (str("" if s is None else s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _fmt_effect_html(text: str | None) -> str:
    """Readable effect text for SEO pages: strip errata, restore the minus signs
    the source drops, escape, then badge the game keywords ([On Play], [DON!! -1],
    [Once Per Turn], [Blocker]...) and {traits} like the printed card. Mirrors
    carddetail.js formatCardText so pages and the popup read the same."""
    if not text or str(text).strip().upper() == "NULL":
        return ""
    t = _clean_effect_text(text) or ""
    if not t.strip():
        return ""
    t = re.sub(r"DON!!\s*(\d+)(?=\s*[(:])", r"DON!! -\1", t)
    # Restore the minus the source drops on opponent power DEBUFFS (e.g. "give ...
    # -2000 power"), but NOT on THRESHOLDS like "3000 power or less" (which target
    # characters whose power is at/under that value and are correctly positive).
    t = re.sub(r"(opponent['’]?s?\s+[Cc]haracters?\b[^.\n]*?)(\d+)(\s*power)"
               r"(?!\s+or\s+(?:less|more|higher|lower|greater))", r"\1-\2\3", t)
    t = _h(t)  # escape first; [] {} survive, so the badge regexes below still match
    t = re.sub(r"\s*\[Trigger\]", r"\n[Trigger]", t, flags=re.I)  # [Trigger] on its own line

    def _kw(m):
        low = m.group(1).lower().strip()
        if "don!!" in low:
            cls = "kw kw-don"
        elif "once per" in low:
            cls = "kw kw-once"
        elif "trigger" in low:
            cls = "kw kw-trig"
        elif "counter" in low:
            cls = "kw kw-counter"
        elif re.fullmatch(r"(blocker|rush|double attack|banish)", low):
            cls = "kw kw-ability"
        else:
            cls = "kw"
        return f'<span class="{cls}">{m.group(1)}</span>'

    # Only SHORT, self-contained "[...]" become badges (a malformed, never-closed
    # bracket in the source must not swallow a whole sentence into one badge).
    t = re.sub(r"\[([^\[\]]{1,40})\]", _kw, t)
    t = t.replace("[", "").replace("]", "")                          # orphan brackets
    t = re.sub(r"\{([^}]+)\}", r'<span class="trait">\1</span>', t)  # {traits}
    return t.replace("\n", "<br>")


def _buy_query(code: str, name: str | None, with_code: bool = True) -> str:
    name = re.sub(r"\s*\(\d+\)\s*$", "", str(name or "")).strip()
    # Tokopedia's search matches ALL keywords and sellers rarely list the card
    # code in titles, so including it returns zero results — Tokopedia searches by
    # name only (with_code=False). Shopee and the international sites handle the
    # code fine, so they keep it for a precise, this-printing match.
    if with_code:
        return f"one piece card {code} {name}".strip()
    return f"one piece card {name}".strip()


#: AccessTrade (Shopee ID NON KOL) affiliate wrapper. The redirect id and
#: affiliate_id are constants for our publisher account; only the destination
#: Shopee URL changes per card. sub_id = card code, so AccessTrade reports show
#: which card drove each sale. (Shopee direct/deep linking is permitted on this
#: campaign, unlike Involve Asia.)
_AT_SHOPEE_REDIR = "https://atid.me/002bc7002s67?url="
_AT_SHOPEE_AFF_ID = "11146330000"


def _shopee_affiliate(query: str, code: str) -> str:
    import urllib.parse
    dest = (f"https://shopee.co.id/search?keyword={urllib.parse.quote(query)}"
            f"&affiliate_id={_AT_SHOPEE_AFF_ID}"
            f"&sub_id={urllib.parse.quote(code)}")
    return _AT_SHOPEE_REDIR + urllib.parse.quote(dest, safe="")


def _buy_buttons_html(code: str, name: str | None) -> str:
    import urllib.parse
    code_query = _buy_query(code, name, with_code=True)    # Shopee/TCGplayer/eBay
    toped_query = _buy_query(code, name, with_code=False)  # Tokopedia: name only
    code_q = urllib.parse.quote(code_query)
    toped_q = urllib.parse.quote(toped_query)
    # Last field = is this an affiliate (commission-earning) link? Only Shopee is wired;
    # the rest are plain marketplace searches, so they get "nofollow noopener" without
    # "sponsored" (which is reserved for links that actually pay us).
    shops = [
        ("Shopee", "#ee4d2d", _shopee_affiliate(code_query, code), True),
        ("Tokopedia", "#03ac0e", f"https://www.tokopedia.com/search?q={toped_q}", False),
        ("TCGplayer", "#f8991d", f"https://www.tcgplayer.com/search/all/product?q={code_q}", False),
        ("eBay", "#0064d2", f"https://www.ebay.com/sch/i.html?_nkw={code_q}", False),
    ]
    btns = "".join(
        f'<a class="buybtn" style="background:{c}" href="{_h(u)}" target="_blank" '
        f'rel="{"nofollow sponsored noopener" if aff else "nofollow noopener"}">🛒 Buy on {_h(n)}</a>'
        for n, c, u, aff in shops)
    return f'<div class="buyrow">{btns}</div>'


_SEO_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#09090b;--surface:#18181b;--line:#27272a;--ink:#f4f4f5;--muted:#a1a1aa;--gold:#f59e0b;--sea:#0ea5e9;--up:#10b981;--down:#ef4444}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
html{overflow-x:hidden}
body{font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif;background:var(--bg);color:var(--ink);font-size:14px;line-height:1.5;padding-bottom:48px;overflow-x:hidden;max-width:100%}
h1,h2,h3{font-family:'Fredoka',sans-serif;letter-spacing:-.01em}
a{color:inherit;text-decoration:none}
.nav{background:rgba(9,9,11,.85);border-bottom:1px solid var(--line);padding:14px 20px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;position:sticky;top:0;z-index:50}
.nav .brand{font-family:'Fredoka';font-weight:700;color:#fff;font-size:18px;margin-right:8px;border:none;padding:4px 0;flex:1 1 100%}
.nav a{padding:7px 12px;border:1px solid var(--line);border-radius:8px;font-size:13px;font-weight:600;color:var(--ink)}
.nav a:not(.brand){flex:1 1 0;text-align:center;white-space:nowrap}
.nav a.cta{background:var(--gold);color:#4a2f10;border-color:var(--gold)}
.wrap{max-width:1000px;margin:28px auto;padding:0 20px}
.crumb{color:var(--muted);font-size:12px;margin-bottom:12px}
.crumb a:hover{color:var(--ink)}
.backbtn{display:inline-flex;align-items:center;gap:6px;margin-bottom:18px;padding:8px 14px;background:var(--surface);border:1px solid var(--line);border-radius:9px;color:var(--ink);font-weight:600;font-size:13px;text-decoration:none}
.backbtn:hover{border-color:#3f3f46;background:#27272a}
.top{display:grid;grid-template-columns:300px 1fr;gap:28px}
@media(max-width:720px){.top{grid-template-columns:1fr}}
.cardimg{width:100%;max-width:300px;border-radius:14px;border:1px solid var(--line);background:var(--surface);aspect-ratio:5/7;object-fit:contain}
h1{font-size:28px;color:#fff;margin-bottom:4px}
.sub{color:var(--muted);font-size:13px;margin-bottom:16px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.chip{background:var(--surface);border:1px solid var(--line);border-radius:7px;padding:6px 11px;font-size:12px}
.chip b{color:var(--muted);font-weight:600;margin-right:4px}
.traits{color:var(--muted);font-size:13px;margin-bottom:16px}
.lead{color:var(--muted);font-size:14px;line-height:1.7;margin:2px 0 16px;max-width:640px}
.lead b{color:var(--ink);font-weight:600}
.faq{display:flex;flex-direction:column;gap:14px}
.qa .q{font-weight:700;color:var(--ink);font-size:14px;margin-bottom:3px}
.qa .a{color:var(--muted);font-size:13px;line-height:1.6}
.traits b{color:var(--ink)}
.traits a{color:#7dd3fc;text-decoration:none}
.traits a:hover{text-decoration:underline}
.price{font-size:22px;font-weight:800;color:#fff;margin-bottom:2px}
.price small{font-size:12px;color:var(--muted);font-weight:500;margin-left:8px}
.jpline{color:var(--muted);font-size:13px;font-weight:600;margin-bottom:14px}
.jpline b{color:var(--ink);font-weight:700}
.vthumbs{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;max-width:300px}
.vthumb{width:52px;height:73px;object-fit:cover;border-radius:6px;border:2px solid transparent;cursor:pointer;background:var(--surface)}
.vthumb:hover{border-color:var(--muted)}
.vthumb.sel{border-color:var(--sea)}
.box{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:22px 0}
.box h2{font-size:16px;color:#fff;margin-bottom:12px}
.effect{line-height:1.9;font-size:13px}
.effect .kw{display:inline-block;font-size:11px;font-weight:700;line-height:1.4;padding:1px 7px;border-radius:5px;margin:0 2px;background:rgba(59,130,246,.16);color:#93c5fd;border:1px solid rgba(59,130,246,.32);white-space:nowrap}
.effect .kw-don{background:rgba(234,179,8,.16);color:#fde047;border-color:rgba(234,179,8,.32)}
.effect .kw-once{background:rgba(168,85,247,.16);color:#d8b4fe;border-color:rgba(168,85,247,.32)}
.effect .kw-trig{background:rgba(34,197,94,.16);color:#86efac;border-color:rgba(34,197,94,.32)}
.effect .kw-counter{background:rgba(249,115,22,.16);color:#fdba74;border-color:rgba(249,115,22,.32)}
.effect .kw-ability{background:rgba(239,68,68,.16);color:#fca5a5;border-color:rgba(239,68,68,.32)}
.effect .trait{font-weight:600;color:#fff}
.buyrow{display:flex;gap:10px;flex-wrap:wrap;margin-top:6px}
.buybtn{flex:1;min-width:150px;text-align:center;color:#fff;font-weight:700;font-size:13px;padding:12px;border-radius:9px}
.buynote{color:var(--muted);font-size:11px;margin-top:8px;font-style:italic}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:14px}
.mini{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px;text-align:center}
.mini img{width:100%;aspect-ratio:5/7;object-fit:contain;border-radius:6px}
.mini .nm{font-size:11px;color:var(--muted);margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mini .u{font-size:11px;color:var(--gold);font-weight:700}
.statrow{display:flex;gap:14px;flex-wrap:wrap;margin:14px 0}
.stat{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 18px;min-width:120px}
.stat .v{font-size:24px;font-weight:800;color:#fff;font-family:'Fredoka'}
.stat .l{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.5px;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;color:var(--muted);font-size:11px;text-transform:uppercase;padding:8px 10px;border-bottom:1px solid var(--line)}
td{padding:9px 10px;border-bottom:1px solid var(--line)}
.pill{display:inline-block;background:rgba(245,158,11,.14);color:var(--gold);font-size:11px;font-weight:700;padding:2px 8px;border-radius:6px}
.foot{border-top:1px solid var(--line);margin-top:48px;padding:26px 20px;color:var(--muted);font-size:12px;line-height:1.6}
.foot-row{max-width:1000px;margin:24px auto 0;display:flex;justify-content:space-between;align-items:flex-start;gap:24px;flex-wrap:wrap;text-align:left}
.foot-disc{flex:1;min-width:240px}
.foot-links{display:flex;gap:18px;flex-wrap:wrap;flex-shrink:0}
.foot-links a{color:var(--gold);font-size:13px;font-weight:600;white-space:nowrap}
@media(max-width:640px){.foot-row{flex-direction:column;align-items:center;text-align:center;gap:28px}.foot-disc{line-height:1.8}.foot-links{justify-content:center;gap:14px 22px}}
.legal{max-width:820px}
.legal h1{margin-bottom:6px}
.legal .updated{color:var(--muted);font-size:13px;margin-bottom:20px}
.legal h2{font-size:17px;color:#fff;margin:26px 0 8px}
.legal p{line-height:1.75;font-size:14px;color:var(--ink);margin:8px 0}
.legal ul{margin:8px 0 8px 22px;line-height:1.75;font-size:14px}
.legal li{margin:5px 0}
.legal a{color:var(--sea)}
"""


def _jsonld(obj: dict) -> str:
    """Wrap a dict as a JSON-LD <script> block for structured data."""
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            + '</script>')


#: Sitewide brand identity for Google. Declaring the Organization + WebSite with
#: every name variant ("GrandLine", "Grand Line TCG") as alternateName tells
#: Google these are all the SAME brand -- which lifts ranking for our own-name
#: searches ("grandline", "grand line tcg"). Emitted on every page.
_BRAND_SCHEMA = (
    _jsonld({
        "@context": "https://schema.org", "@type": "Organization",
        "name": _SITE_NAME,
        "alternateName": ["GrandLine", "Grand Line TCG", "GrandLine TCG"],
        "url": f"{_SITE_URL}/",
        "logo": _OG_BANNER,
        "description": ("Grand Line is a free One Piece Card Game database with "
                        "card prices, meta decks and the latest news."),
    })
    + _jsonld({
        "@context": "https://schema.org", "@type": "WebSite",
        "name": _SITE_NAME,
        "alternateName": ["GrandLine", "Grand Line TCG"],
        "url": f"{_SITE_URL}/",
    })
)


def _og_tags(title: str, description: str, url: str, image: str,
             og_type: str = "website") -> str:
    """Open Graph + Twitter Card meta so links unfurl with a title, blurb and
    image on Facebook, X/Twitter, Discord, WhatsApp, etc."""
    img = image or _OG_BANNER
    return (
        f'<meta property="og:site_name" content="{_h(_SITE_NAME)}">'
        f'<meta property="og:type" content="{_h(og_type)}">'
        f'<meta property="og:title" content="{_h(title)}">'
        f'<meta property="og:description" content="{_h(description)}">'
        f'<meta property="og:url" content="{_h(url)}">'
        f'<meta property="og:image" content="{_h(img)}">'
        '<meta name="twitter:card" content="summary_large_image">'
        f'<meta name="twitter:title" content="{_h(title)}">'
        f'<meta name="twitter:description" content="{_h(description)}">'
        f'<meta name="twitter:image" content="{_h(img)}">')


def _seo_shell(title: str, description: str, canonical: str, body: str,
               schema: str = "", image: str = "", og_type: str = "website") -> bytes:
    nav = (
        '<header class="nav"><a class="brand" href="/">🏴‍☠️ Grand Line</a>'
        '<a href="/database">Card Database</a><a href="/market">Market Watch</a>'
        '<a href="/meta">Meta Decks</a><a href="/spoilers">New Cards</a>'
        '<a href="/guides">Guides</a><a href="/news">News</a>'
        f'<a class="cta" href="{_h(WHOP_STORE_URL)}" target="_blank" rel="noopener">★ Get the Tracker</a></header>')
    foot = (
        '<footer class="foot"><div class="foot-row">'
        '<div class="foot-disc">Grand Line is a fan-made project, not endorsed by or affiliated with '
        'Bandai Namco or Toei Animation. Card images and names are the property of their respective '
        'owners. Some links are affiliate links — buying through them supports the site at no extra cost.</div>'
        '<nav class="foot-links">'
        '<a href="/guides">Guides</a>'
        '<a href="https://en.onepiece-cardgame.com/rules/faq/" target="_blank" rel="noopener">Rules &amp; FAQ</a>'
        '<a href="/about">About</a>'
        '<a href="mailto:contact@grandline.id">Contact</a>'
        '<a href="/privacy">Privacy Policy</a>'
        '<a href="/terms">Terms of Service</a></nav>'
        '</div></footer>')
    doc = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        f'<title>{_h(title)}</title><meta name="description" content="{_h(description)}">'
        f'<link rel="canonical" href="{_h(canonical)}">'
        f'{_og_tags(title, description, canonical, image, og_type)}'
        '<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">'
        f'{_BRAND_SCHEMA}{schema}'
        f'<style>{_SEO_CSS}</style>{_ADSENSE}</head><body>{nav}<main class="wrap">{body}</main>{foot}'
        # "Back" buttons use this: if we arrived from the target page (e.g. the
        # set list), go back through history so the browser restores the scroll
        # position; otherwise let the link navigate normally.
        '<script>function _goBack(p){try{var r=document.referrer||"";'
        'if(r&&r.indexOf(location.origin+p)===0){history.back();return false;}}catch(e){}return true;}</script>'
        f'{_CF_ANALYTICS}</body></html>')
    return doc.encode("utf-8")


def render_privacy() -> bytes:
    body = (
        '<div class="legal">'
        '<h1>Privacy Policy</h1>'
        '<div class="updated">Last updated: 9 September 2026</div>'

        '<p>Grand Line ("we", "us", "the site") operates the website at grandline.id, a '
        'free public database of One Piece Card Game cards, prices, meta decks and news. '
        'This policy explains what information the site collects and how it is used. We aim '
        'to collect as little personal data as possible.</p>'

        '<h2>Information we collect</h2>'
        '<p>The public site does <b>not</b> require an account and does not ask you for '
        'personal information such as your name, email or address. We collect only:</p>'
        '<ul>'
        '<li><b>Anonymous usage statistics</b> — we use Cloudflare Web Analytics to understand '
        'general traffic (such as page views and the country a visit came from). It is a '
        'privacy-first tool that does <b>not</b> use cookies and does not track you across other '
        'websites or build a profile of you.</li>'
        '<li><b>Basic technical logs</b> — like most websites, our hosting provider automatically '
        'records standard request information (such as IP address and browser type) for security '
        'and reliability. These logs are not used to identify individual visitors.</li>'
        '</ul>'

        '<h2>Cookies</h2>'
        '<p>The site itself uses only minimal local storage needed to remember display '
        'preferences (for example, a chosen tab or region). We do not use our own tracking '
        'cookies. Third-party services we use (see below) may set their own cookies as described '
        'in their policies.</p>'

        '<h2>Advertising</h2>'
        '<p>We may in future display ads from third-party networks such as Google AdSense. When '
        'ads are enabled, Google and its partners may use cookies or similar technologies to show '
        'ads based on your visits to this and other sites. You can learn about and control '
        'personalised advertising through Google Ads Settings '
        '(<a href="https://adssettings.google.com" target="_blank" rel="noopener nofollow">adssettings.google.com</a>) '
        'and <a href="https://www.aboutads.info" target="_blank" rel="noopener nofollow">aboutads.info</a>. '
        'Ads are shown only on the free public pages, never inside the paid tracker.</p>'

        '<h2>Affiliate links</h2>'
        '<p>Some links on the site (for example the "Buy" buttons that open marketplaces such as '
        'Shopee, Tokopedia, TCGplayer or eBay) are affiliate links. If you buy through them we may '
        'earn a small commission at <b>no extra cost to you</b>. This helps keep the site free. '
        'The marketplace you visit handles your purchase and data under its own privacy policy.</p>'

        '<h2>Third-party services</h2>'
        '<p>We rely on trusted third parties to run the site, each with its own privacy policy:</p>'
        '<ul>'
        '<li><b>Cloudflare</b> — content delivery, security and privacy-first analytics.</li>'
        '<li><b>Railway</b> — application hosting.</li>'
        '<li><b>Google</b> — search indexing (Search Console) and, in future, advertising (AdSense).</li>'
        '<li><b>Marketplaces</b> (Shopee, Tokopedia, TCGplayer, eBay) — reached via outbound links.</li>'
        '</ul>'

        '<h2>The paid tracker</h2>'
        '<p>The optional paid collection tracker is a separate product provided through Whop. When '
        'you subscribe, account and payment handling is managed by Whop under its own terms and '
        'privacy policy; we do not receive or store your payment details.</p>'

        "<h2>Children's privacy</h2>"
        '<p>The site is intended for a general audience and is not directed at children under 13. '
        'We do not knowingly collect personal information from children.</p>'

        '<h2>External links</h2>'
        '<p>Our pages link to other websites (marketplaces, news sources, video channels). We are '
        'not responsible for the content or privacy practices of those sites; please review their '
        'policies.</p>'

        '<h2>Changes to this policy</h2>'
        '<p>We may update this policy from time to time. Changes take effect when posted on this '
        'page, and we will update the "Last updated" date above.</p>'

        '<h2>Contact</h2>'
        '<p>Questions about this policy? Email us at '
        '<a href="mailto:contact@grandline.id">contact@grandline.id</a>.</p>'

        '<p style="margin-top:22px"><a href="/" style="color:var(--gold)">← Back to Grand Line</a></p>'
        '</div>')
    return _seo_shell(
        "Privacy Policy | Grand Line",
        "How Grand Line (grandline.id) handles data: privacy-first analytics, affiliate "
        "links, cookies and third-party services.",
        f"{_SITE_URL}/privacy", body)


def render_terms() -> bytes:
    body = (
        '<div class="legal">'
        '<h1>Terms of Service</h1>'
        '<div class="updated">Last updated: 10 September 2026</div>'

        '<p>Welcome to Grand Line (grandline.id). By using this website you agree to these '
        'Terms of Service. If you do not agree, please do not use the site.</p>'

        '<h2>What Grand Line is</h2>'
        '<p>Grand Line is a free, fan-made information site about the One Piece Card Game — a card '
        'database, price reference, meta decklists and news. It is provided for general '
        'informational and entertainment purposes only.</p>'

        '<h2>Not affiliated with Bandai</h2>'
        '<p>Grand Line is an independent fan project. It is not endorsed by, affiliated with, or '
        'sponsored by Bandai Namco, Toei Animation, or the creators of One Piece. "One Piece", the '
        'One Piece Card Game, and all related card images, names and logos are the property of their '
        'respective owners and are used here for identification and informational purposes only.</p>'

        '<h2>Prices and data are informational only</h2>'
        '<p>Card prices, market values, meta statistics and other data are gathered from third-party '
        'sources and provided <b>"as is"</b>, without any warranty of accuracy, completeness or '
        'timeliness. Prices change constantly and vary by seller, condition and region. <b>Always '
        'confirm the actual price and details with the seller before buying.</b> We are not '
        'responsible for any decision you make based on information on this site.</p>'

        '<h2>Buying through our links</h2>'
        '<p>The "Buy" buttons open a search on third-party marketplaces (such as Shopee, Tokopedia, '
        'TCGplayer or eBay). Grand Line does not sell cards and is not a party to any purchase you '
        'make. Each marketplace has its own terms, pricing and policies. Some links are affiliate '
        'links, meaning we may earn a small commission at no extra cost to you.</p>'

        '<h2>The paid tracker</h2>'
        '<p>The optional collection tracker is a separate paid product provided through Whop and is '
        'governed by Whop\'s terms in addition to these. Subscription, billing and cancellation are '
        'handled by Whop.</p>'

        '<h2>Acceptable use</h2>'
        '<p>You agree not to misuse the site — including attempting to disrupt or overload it, '
        'scraping or copying its content at scale, or using it for any unlawful purpose.</p>'

        '<h2>Intellectual property</h2>'
        '<p>Card artwork and names belong to their respective owners. The original parts of this '
        'site (its design, text, and compiled data presentation) belong to Grand Line; please don\'t '
        'republish them wholesale without permission.</p>'

        '<h2>No warranty &amp; limitation of liability</h2>'
        '<p>The site is provided "as is" and "as available", without warranties of any kind. To the '
        'fullest extent permitted by law, Grand Line is not liable for any loss or damage arising '
        'from your use of the site or reliance on its information.</p>'

        '<h2>Changes</h2>'
        '<p>We may update these terms from time to time. Changes take effect when posted on this '
        'page, and we will update the "Last updated" date above. Continued use of the site means you '
        'accept the updated terms.</p>'

        '<h2>Contact</h2>'
        '<p>Questions about these terms? Email <a href="mailto:contact@grandline.id">contact@grandline.id</a>.</p>'

        '<p style="margin-top:22px"><a href="/" style="color:var(--gold)">← Back to Grand Line</a></p>'
        '</div>')
    return _seo_shell(
        "Terms of Service | Grand Line",
        "The terms for using Grand Line (grandline.id): a free fan-made One Piece Card Game "
        "database and price reference. Data is informational; not affiliated with Bandai.",
        f"{_SITE_URL}/terms", body)


def render_about() -> bytes:
    body = (
        '<div class="legal">'
        '<h1>About Grand Line</h1>'

        '<p>Grand Line (grandline.id) is a free, independent resource for the '
        '<b>One Piece Card Game</b>. We bring together everything a player or collector needs to '
        'follow the game in one place: a searchable card database, up-to-date market prices, the '
        'decks winning tournaments right now, and the latest product news — all free to browse, '
        'with no account required.</p>'

        '<p>The site was built by a fellow One Piece Card Game fan who was tired of hopping between '
        'a dozen tabs — one for card details, another for prices, another for tournament results — '
        'just to answer simple questions like "what is this card worth?" or "what should I build '
        'next?". Grand Line is our attempt to put all of that in one clean, fast place, for players '
        'in Indonesia and around the world.</p>'

        '<h2>What you&rsquo;ll find here</h2>'
        '<ul>'
        '<li><b>Card Database</b> — every set from OP-01 onward: Leaders, characters, events and '
        'promos, with artwork, traits, stats and market prices. Search and filter by colour, type, '
        'cost, rarity and more.</li>'
        '<li><b>Market Watch</b> — real market prices with daily movement: the week&rsquo;s biggest '
        'gainers and losers, value tiers, and a price-history chart on each card so you can see '
        'where a price has been, not just where it is today.</li>'
        '<li><b>Meta Decks</b> — tournament-winning decklists with the full card breakdown and '
        'format filters, so you can study exactly what top players are running before your next '
        'locals.</li>'
        '<li><b>News</b> — set announcements, product drops and lottery openings, each written up '
        'in our own words with a plain-English take on why it matters to players and collectors.</li>'
        '</ul>'

        '<h2>How our data works</h2>'
        '<p>Our prices are tracked over time and snapshotted daily, so the figures you see are '
        'built from our own ongoing record rather than a one-off lookup. The meta section is '
        'aggregated from published tournament results across Western and Japanese events and '
        'organised by set-format so you can see how archetypes rise and fall. We clean, de-duplicate '
        'and label this data ourselves — the goal is information you can actually trust at a glance.</p>'

        '<h2>Free site &amp; the optional tracker</h2>'
        '<p>Everything described above is free. For collectors who want to go further, we also offer '
        'an optional <b>Collection Tracker</b> — add your cards and sealed product once and watch '
        'your portfolio&rsquo;s value, profit and loss update in your own currency, with a deck-cost '
        'calculator and no ads. The tracker is a separate paid product; the public site stays free '
        'and open to everyone.</p>'

        '<h2>Fan-made, and not affiliated with Bandai</h2>'
        '<p>Grand Line is an independent fan project. It is <b>not</b> endorsed by, affiliated with, '
        'or sponsored by Bandai Namco, Toei Animation, or the creators of One Piece. "One Piece", the '
        'One Piece Card Game, and all related card images and names are the property of their '
        'respective owners, shown here for informational and reference purposes. If you own rights '
        'to material on the site and have a concern, please get in touch.</p>'

        '<h2>Supporting the site</h2>'
        '<p>Some "Buy" links on the site are affiliate links — if you buy through them we may earn a '
        'small commission at <b>no extra cost to you</b>. That, along with the optional tracker, is '
        'what keeps the public site free to run.</p>'

        '<h2>Get in touch</h2>'
        '<p>Spotted an error, have a suggestion, or want to say hello? Email us at '
        '<a href="mailto:contact@grandline.id">contact@grandline.id</a> — feedback from players is '
        'how the site gets better.</p>'

        '<p style="margin-top:22px"><a href="/" style="color:var(--gold)">← Back to Grand Line</a></p>'
        '</div>')
    return _seo_shell(
        "About | Grand Line",
        "About Grand Line (grandline.id) — a free, fan-made One Piece Card Game database, "
        "price tracker, meta decks and news for players and collectors.",
        f"{_SITE_URL}/about", body)


# Promos whose self-hosted /assets/cards/<code>.jpg is a genuinely distinct,
# FINISHED illustration worth offering as an extra "Illustration" version next to
# the priced live-action printing. Keep this tight: only hand-verified codes. The
# broad "add whenever the URL differs" rule pulled in placeholders ("NOW DESIGNING",
# e.g. P-140) and same-art-different-scan duplicates (e.g. P-147), so we allowlist.
_ILLUSTRATION_ONLY = {
    # Premium Card Collection illustrated promos: optcgapi only prices the
    # live-action reprint, so our illustrated ("anime") self-host is a genuinely
    # distinct version worth offering. (Verified by eye 2026-12-18.)
    "P-047",  # Monkey.D.Luffy (Leader)
    "P-048",  # Arlong
    "P-049",  # Usopp
    "P-050",  # Sanji
    "P-051",  # Shanks
    "P-056",  # Roronoa Zoro
}


def _printings(db, code: str, c: dict) -> list[dict]:
    """All priced printings for a card (base first, then dearest), each with its
    own label, image and price — so the page can show a price per version
    instead of one number that may belong to a different printing than the art.
    """
    rows: list[dict] = []
    try:
        vs = db.execute(
            "SELECT name, rarity, variant_label, image_url, market_price, is_base "
            "FROM card_variants WHERE card_id=? ORDER BY is_base DESC, market_price DESC",
            (code,)).fetchall()
    except Exception:
        vs = []
    for v in vs:
        lbl = (v["variant_label"] or "").strip()
        if not lbl:
            lbl = "SPR" if "(SPR)" in (v["name"] or "").upper() else "Base"
        rows.append({"label": lbl, "rarity": v["rarity"] or "",
                     "image": v["image_url"] or "", "price": v["market_price"],
                     "is_base": v["is_base"]})
    if not rows:
        rows.append({"label": "Base", "rarity": c.get("rarity") or "",
                     "image": c.get("image_url") or "", "price": c.get("market_price"),
                     "is_base": 1})
    elif code in _ILLUSTRATION_ONLY:
        # Surface the card's own self-hosted artwork as an extra selectable version
        # for a FEW hand-verified promos whose common illustrated ("anime") art we
        # host but whose only priced printings are live-action reprints (P-047).
        # Allowlisted on purpose: our /assets/cards/<code>.jpg differs from the
        # optcgapi printing for most promos, but usually it's either the SAME art in
        # a different scan (duplicate) or an unfinished "NOW DESIGNING" placeholder
        # (e.g. P-140), so auto-adding every difference surfaced junk. Durable: it
        # comes from cards.image_url, not the optcgapi-rebuilt card_variants.
        own = (c.get("image_url") or "").strip()
        if own and own.lower() not in {(r["image"] or "").strip().lower() for r in rows}:
            rows.append({"label": "Illustration", "rarity": c.get("rarity") or "",
                         "image": own, "price": None, "is_base": 0})
    return rows


def _set_name_for(db, prefix: str) -> str:
    """Canonical display name for a set code (e.g. OP07 -> '500 Years in the
    Future'): the MOST COMMON set_name among that code's cards. A card reprinted
    under a different product (a starter deck, an extra booster) carries that
    product's set_name on the same OP-NN code, so using any one card's set_name
    made the label inconsistent — the majority name is the real set."""
    try:
        r = db.execute(
            "SELECT set_name, COUNT(*) AS c FROM cards WHERE card_id LIKE ? "
            "AND set_name IS NOT NULL AND set_name<>'' GROUP BY set_name "
            "ORDER BY c DESC LIMIT 1", (prefix + "-%",)).fetchone()
        return (r["set_name"] if r else None) or prefix
    except Exception:
        return prefix


def render_card_page(code: str) -> bytes | None:
    db = get_db()
    c = db.execute(
        "SELECT card_id,name,set_id,set_name,rarity,card_type,card_color,card_cost,"
        "card_power,card_text,attribute,counter,sub_types,life,image_url,market_price "
        "FROM cards WHERE card_id=?", (code,)).fetchone()
    if not c:
        return None
    c = dict(c)
    name = _clean_card_name(c["name"])
    set_disp = _set_name_for(db, code.split("-")[0])   # consistent set name for crumbs/links
    # Base price (prefer the plain-base variant, else the catalog value).
    price = None
    try:
        r = db.execute("SELECT market_price FROM card_variants WHERE card_id=? AND is_base=1 "
                       "AND market_price IS NOT NULL LIMIT 1", (code,)).fetchone()
        price = r[0] if r else c.get("market_price")
    except Exception:
        price = c.get("market_price")
    # Latest Japan price, if any.
    jp = None
    try:
        r = db.execute("SELECT price FROM price_history_jp WHERE card_id=? ORDER BY date DESC LIMIT 1",
                       (code,)).fetchone()
        jp = r[0] if r else None
    except Exception:
        jp = None
    # How many meta decks use this card, and the top leaders that run it.
    deck_n, leaders = 0, []
    try:
        deck_n = db.execute("SELECT COUNT(DISTINCT deck_id) FROM meta_deck_cards WHERE card_id=?",
                            (code,)).fetchone()[0]
        leaders = db.execute(
            "SELECT d.leader_id AS lid, ca.name AS lname, COUNT(DISTINCT d.id) AS n "
            "FROM meta_deck_cards mdc JOIN meta_decks d ON d.id=mdc.deck_id "
            "LEFT JOIN cards ca ON ca.card_id=d.leader_id "
            "WHERE mdc.card_id=? AND d.leader_id<>'' GROUP BY d.leader_id "
            "ORDER BY n DESC LIMIT 6", (code,)).fetchall()
    except Exception:
        pass

    chips = []
    for lbl, key in [("Rarity", "rarity"), ("Type", "card_type"), ("Color", "card_color"),
                     ("Cost", "card_cost"), ("Power", "card_power"), ("Attribute", "attribute"),
                     ("Life", "life")]:
        v = c.get(key)
        if v not in (None, ""):
            chips.append(f'<span class="chip"><b>{lbl}</b>{_h(v)}</span>')
    if c.get("counter") not in (None, "") and str(c["counter"]).strip("+").isdigit() and int(str(c["counter"]).strip("+")) > 0:
        chips.append(f'<span class="chip"><b>Counter</b>+{_h(int(str(c["counter"]).strip("+")))}</span>')
    _rawtr = (c.get("sub_types") or "").strip()
    traits = [t.strip() for t in _rawtr.split("/") if t.strip()] if "/" in _rawtr else ([_rawtr] if _rawtr else [])
    traits_html = (('<div class="traits"><b>Traits:</b> '
                    + " / ".join(f'<a href="/database#q={urllib.parse.quote(t)}">{_h(t)}</a>' for t in traits)
                    + '</div>') if traits else "")
    effect = _fmt_effect_html(c.get("card_text"))
    effect_html = f'<div class="box"><h2>Effect</h2><div class="effect">{effect}</div></div>' if effect else ""

    # Per-printing prices: pick a featured version for the headline, but keep
    # each version's own price so switching art switches the price too.
    prints = _printings(db, code, c)
    # Featured printing drives the headline art + price. Prefer a plain-base
    # printing that actually HAS art, then any printing with art, so the hero
    # image matches the grid/set thumbnail (_base_image_map uses the same rule)
    # instead of falling back to a stale self-hosted print when the dearest base
    # printing happens to have no art (some promos list an imageless pack print).
    featured = (next((p for p in prints if p["is_base"] and p["image"]), None)
                or next((p for p in prints if p["image"]), None)
                or next((p for p in prints if p["is_base"]), None)
                or prints[0])
    if featured["price"] is not None:
        price = featured["price"]  # keep title/description in sync with the headline
    price_html = ""
    jp_line = ""   # defined even when the price block below is skipped
    if featured["price"] is not None or jp:
        us = ""
        if featured["price"] is not None:
            us = (f'<div class="price"><span id="usPrice">${float(featured["price"]):.2f}</span>'
                  f'<small id="usLabel">US market · {_h(featured["label"])}</small></div>')
        # Japan is a separate market (one Yuyu-tei price per card), NOT a
        # conversion of the US price — so label it plainly, no "≈".
        jp_line = ""
        if jp:
            base_us = featured["price"] if featured["price"] is not None else price
            # A JP "regular" price wildly above the US base is almost always a
            # premium printing (parallel/alt) the feed mislabeled as regular
            # (e.g. a ¥35 card showing its ¥2,480 parallel). The yen/USD ratio for
            # a matching printing sits near the ~150 FX rate; >1200 (~8x) means
            # they're different printings, not a market gap — so hide it.
            if base_us and base_us > 0 and jp / base_us > 1200:
                jp_line = ""
            else:
                jp_line = f'<div class="jpline">Japan market · regular <b>¥{int(jp):,}</b></div>'
        price_html = f'{us}{jp_line}'

    # One-sentence, auto-generated summary so each card page carries real
    # descriptive text (not just stats/numbers) -- better for search, reads
    # naturally on-page, and is correct for every card from its own data.
    _color = (c.get("card_color") or "").strip()
    _ctype = (c.get("card_type") or "").strip()
    _setnm = (c.get("set_name") or set_disp or "").strip()
    _lead = f"<b>{_h(name)} ({_h(code)})</b> is a " + (f"{_h(_color.lower())} " if _color else "") \
        + (f"{_h(_ctype.lower())} card" if _ctype else "card")
    if _setnm:
        _lead += f" from the {_h(_setnm)} set"
    _lead += " in the One Piece Card Game."
    _facts = []
    _cost, _power, _life = c.get("card_cost"), c.get("card_power"), c.get("life")
    _cnt = str(c.get("counter") or "").strip("+")
    if _ctype.lower() == "leader":
        if _life not in (None, "", "-"):
            _facts.append(f"{_h(_life)} life")
    elif _cost not in (None, "", "-"):
        _facts.append(f"a cost of {_h(_cost)}")
    if _power not in (None, "", "-"):
        _facts.append(f"{_h(_power)} power")
    if _cnt.isdigit() and int(_cnt) > 0:
        _facts.append(f"a +{int(_cnt)} counter")
    if _facts:
        _lead += " It has " + (_facts[0] if len(_facts) == 1
                               else ", ".join(_facts[:-1]) + f" and {_facts[-1]}") + "."
    if price:
        _lead += f" Its current market price is about <b>${float(price):.2f}</b>"
        if jp_line:
            _lead += f" (¥{int(jp):,} in Japan)"
        _lead += "."
    if deck_n:
        _lead += f" It appears in <b>{deck_n} meta deck{'s' if deck_n != 1 else ''}</b>."
    lead_html = f'<p class="lead">{_lead}</p>'

    decks_html = ""
    if deck_n:
        chips2 = "".join(
            f'<a class="chip" href="/leader/{_h(l["lid"])}"><b>{l["n"]}×</b>{_h(_clean_card_name(l["lname"]) or l["lid"])}</a>'
            for l in leaders)
        decks_html = (f'<div class="box"><h2>Used in {deck_n} meta deck{"s" if deck_n!=1 else ""}</h2>'
                      f'<div class="chips">{chips2}</div></div>')

    # --- FAQ (#4): a few common questions answered from the card's OWN data, so
    # the answers self-update as prices/decks change. The plain-text answers also
    # feed FAQPage structured data (built further down). Targets question-style
    # searches ("how much does X cost", incl. non-English pricing intent).
    faqs: list[tuple[str, str]] = []
    if price:
        _fa = f"The current market price of {name} ({code}) is about ${float(price):.2f} (US market)."
        if jp_line:
            _fa += f" In Japan it sells for around ¥{int(jp):,}."
        faqs.append((f"How much does {name} ({code}) cost?", _fa))
    else:
        faqs.append((f"How much does {name} ({code}) cost?",
                     f"{name} ({code}) is a One Piece Card Game card; prices vary by seller — "
                     "use the Buy links on this page to see current listings."))
    if deck_n:
        _fa = f"{name} appears in {deck_n} tracked meta deck{'s' if deck_n != 1 else ''}"
        _lnames = [(_clean_card_name(l["lname"]) or l["lid"]) for l in leaders[:3]]
        if _lnames:
            _fa += ", most often in " + (_lnames[0] if len(_lnames) == 1
                    else ", ".join(_lnames[:-1]) + f" and {_lnames[-1]}") + " decks."
        else:
            _fa += "."
        faqs.append((f"What decks use {name}?", _fa))
    if _setnm:
        _fa = f"{name} ({code}) is from the {_setnm} set in the One Piece Card Game."
        if c.get("rarity"):
            _fa += f" It is a {c['rarity']} card."
        faqs.append((f"What set is {name} ({code}) from?", _fa))
    faqs.append((f"Where can I buy {name}?",
                 f"You can find {name} ({code}) on Shopee, Tokopedia, TCGplayer and eBay — "
                 "use the Buy buttons on this page to search each marketplace."))
    faq_rows = "".join(
        f'<div class="qa"><div class="q">{_h(q)}</div><div class="a">{_h(a)}</div></div>'
        for q, a in faqs)
    faq_html = (f'<div class="box"><h2>Frequently asked questions</h2>'
                f'<div class="faq">{faq_rows}</div></div>') if faqs else ""

    # --- Related cards (#5): the cards that FOLLOW this one in the same set
    # (wrapping around), so visitors keep browsing and internal-link strength is
    # spread evenly across the set's long tail. Deterministic (not random), so
    # Google sees stable links each crawl.
    related_html = ""
    try:
        _setcards = [dict(r) for r in db.execute(
            "SELECT card_id, name, image_url FROM cards WHERE card_id LIKE ? "
            "AND image_url IS NOT NULL AND image_url<>'' ORDER BY card_id",
            (code.split("-")[0] + "-%",)).fetchall()]
    except Exception:
        _setcards = []
    _rel = []
    if len(_setcards) > 1:
        _ids = [r["card_id"] for r in _setcards]
        _start = (_ids.index(code) + 1) if code in _ids else 0
        for _i in range(len(_setcards)):
            _r = _setcards[(_start + _i) % len(_setcards)]
            if _r["card_id"] == code:
                continue
            _rel.append(_r)
            if len(_rel) >= 8:
                break
    if _rel:
        _rel_minis = "".join(
            f'<a class="mini" href="/card/{_h(r["card_id"])}">'
            f'<img src="{_h(r["image_url"])}" alt="{_h(_clean_card_name(r["name"]) or r["card_id"])} '
            f'{_h(r["card_id"])} One Piece card" loading="lazy" onerror="this.style.display=\'none\'">'
            f'<div class="nm">{_h(_clean_card_name(r["name"]) or r["card_id"])}</div>'
            f'<div class="u">{_h(r["card_id"])}</div></a>' for r in _rel)
        related_html = (f'<div class="box"><h2>More cards from {_h(set_disp)}</h2>'
                        f'<div class="grid">{_rel_minis}</div></div>')

    # Main image = featured printing's art; thumbnails let visitors switch
    # between printings (art + price update together via a tiny inline script).
    main_src = featured["image"] or c.get("image_url") or ""
    img = (f'<img id="cardMainImg" class="cardimg" src="{_h(main_src)}" '
           f'alt="{_h(name)} {_h(code)} One Piece card" loading="lazy">' if main_src else "")
    with_img = [p for p in prints if p["image"]]
    if len(with_img) > 1:
        thumbs = "".join(
            f'<img class="vthumb{" sel" if p is featured else ""}" src="{_h(p["image"])}" '
            f'data-img="{_h(p["image"])}" '
            + (f'data-price="{float(p["price"]):.2f}" ' if p["price"] is not None else "")
            + f'data-label="{_h(p["label"])}" loading="lazy" onclick="_pick(this)" '
            f'alt="{_h(p["label"])} printing" onerror="this.style.display=\'none\'">'
            for p in with_img)
        img += f'<div class="vthumbs">{thumbs}</div>'
    canonical = f"{_SITE_URL}/card/{code}"
    setline = f' · {_h(c["set_name"])}' if c.get("set_name") else ""
    body = (
        f'<div class="crumb"><a href="/">Home</a> / <a href="/database">Card Database</a> / '
        f'<a href="/set/{_h(code.split("-")[0])}">{_h(set_disp)}</a> / {_h(code)}</div>'
        f'<a class="backbtn" href="/set/{_h(code.split("-")[0])}" '
        f'onclick="return _goBack(\'/set/{_h(code.split("-")[0])}\')">← Back to {_h(set_disp)} cards</a>'
        f'<div class="top"><div>{img}</div><div>'
        f'<h1>{_h(name)}</h1><div class="sub">{_h(code)}{setline}</div>'
        f'{price_html}{lead_html}<div class="chips">{"".join(chips)}</div>{traits_html}'
        f'{_buy_buttons_html(code, name)}'
        '<div class="buynote">Opens a marketplace search for this card. Prices vary by seller.</div>'
        f'</div></div>{effect_html}{decks_html}{faq_html}{related_html}'
        '<p style="color:var(--muted);font-size:12px;margin-top:20px">'
        f'<a href="/set/{_h(code.split("-")[0])}" style="color:var(--gold)">'
        f'← Back to all {_h(set_disp)} cards</a></p>'
        '<script>function _pick(el){'
        "document.querySelectorAll('.vthumb').forEach(function(t){t.classList.remove('sel')});"
        "el.classList.add('sel');"
        "var m=document.getElementById('cardMainImg');if(m)m.src=el.getAttribute('data-img')||el.src;"
        "var p=document.getElementById('usPrice'),l=document.getElementById('usLabel');"
        "var pr=el.getAttribute('data-price'),lb=el.getAttribute('data-label');"
        "if(p)p.textContent=pr?('$'+parseFloat(pr).toFixed(2)):'—';"
        "if(l&&lb)l.textContent=pr?('US market · '+lb):(lb+' · no US price');"
        '}</script>')
    title = f"{name} ({code}) — One Piece TCG Price & Decks | Grand Line"
    desc = (f"{name} ({code}) One Piece Card Game price, stats and the meta decks that use it. "
            + (f"Market price ${float(price):.2f}. " if price else "")
            + "Compare prices and buy on Shopee, Tokopedia, TCGplayer & eBay.")
    # Structured data: a Product (so Google understands the page + can show the
    # price in results) and a breadcrumb trail.
    product = {
        "@context": "https://schema.org", "@type": "Product",
        "name": f"{name} ({code})", "sku": code,
        "category": "One Piece Card Game",
        "brand": {"@type": "Brand", "name": "One Piece Card Game"},
        "description": desc,
    }
    if main_src:
        product["image"] = main_src
    # Only emit the Offer when we also have a card image: Google's merchant-listing
    # validation requires an "image" on a priced Product, so a priced-but-imageless
    # card would otherwise throw a "Missing field image" error. validFrom clears the
    # non-critical "Missing validFrom" hint; priceValidUntil bounds the price window.
    if featured["price"] is not None and main_src:
        _today = _dt.date.today()
        product["offers"] = {
            "@type": "Offer",
            "price": f'{float(featured["price"]):.2f}',
            "priceCurrency": "USD",
            "availability": "https://schema.org/InStock",
            "itemCondition": "https://schema.org/NewCondition",
            "validFrom": _today.isoformat(),
            "priceValidUntil": (_today + _dt.timedelta(days=30)).isoformat(),
            "url": canonical,
        }
    # Breadcrumb mirrors the on-page trail (Home / Card Database / Set / Card) so
    # Google can show the set level in the breadcrumb rich result.
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{_SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Card Database", "item": f"{_SITE_URL}/database"},
            {"@type": "ListItem", "position": 3, "name": set_disp, "item": f"{_SITE_URL}/set/{code.split('-')[0]}"},
            {"@type": "ListItem", "position": 4, "name": f"{name} ({code})", "item": canonical},
        ],
    }
    # FAQPage structured data from the same Q&As shown on the page (text must
    # match the visible answers, which it does -- both come from `faqs`).
    faq_schema = _jsonld({
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs],
    }) if faqs else ""
    # Google requires a Product to carry offers/review/aggregateRating; without a
    # price it would be flagged invalid, so only emit Product when it has an offer.
    schema = (_jsonld(product) if "offers" in product else "") + _jsonld(crumbs) + faq_schema
    return _seo_shell(title, desc, canonical, body, schema,
                      image=main_src, og_type="product")


_ORD_RE = re.compile(r"(\d{1,2})(st|nd|rd|th)", re.IGNORECASE)


def _event_date_key(s) -> _dt.date:
    """Sort key for event dates stored as text like '3rd May 2026'.

    They are TEXT, so ORDER BY sorts them alphabetically (March lands between
    May and June). Parse to a real date; unparseable values sink to the bottom.
    """
    if not s:
        return _dt.date.min
    txt = _ORD_RE.sub(r"\1", str(s)).strip()
    for fmt in ("%d %B %Y", "%d %b %Y", "%Y-%m-%d"):  # West "3rd May 2026" + JP "2026-09-02"
        try:
            return _dt.datetime.strptime(txt, fmt).date()
        except ValueError:
            continue
    return _dt.date.min


def _base_image_map(db, card_ids) -> dict[str, str]:
    """card_id -> the image the card's own detail page features, so every surface
    (database grid, set / leader / spoilers thumbnails, and the card page) shows
    the same art. Server-rendered thumbnails otherwise read cards.image_url, which
    for some cards (esp. promos) is an older self-hosted print, so their thumbnail
    could differ from the detail image.

    Mirrors render_card_page's featured printing: of a card's card_variants rows
    that have art, the plain-base one, else the dearest printing (is_base DESC,
    price DESC). A card with no priced printing isn't in the map, so the caller
    keeps cards.image_url -- which the detail page also falls back to."""
    ids = list({cid for cid in card_ids if cid})
    out: dict[str, str] = {}
    CH = 400
    for i in range(0, len(ids), CH):
        chunk = ids[i:i + CH]
        q = ("SELECT card_id, image_url FROM card_variants "
             "WHERE image_url IS NOT NULL AND image_url<>'' AND card_id IN (%s) "
             "ORDER BY card_id, is_base DESC, market_price DESC"
             % ",".join("?" * len(chunk)))
        try:
            for cid, url in db.execute(q, chunk):
                if cid not in out and url:
                    out[cid] = url   # first row per card = featured printing with art
        except Exception:
            break   # card_variants not seeded -> fall back to cards.image_url
    return out


def render_leader_page(code: str) -> bytes | None:
    db = get_db()
    c = db.execute("SELECT card_id,name,set_name,card_color,image_url,card_text,market_price FROM cards WHERE card_id=?",
                   (code,)).fetchone()
    total = db.execute("SELECT COUNT(*) FROM meta_decks").fetchone()[0] or 1
    n = db.execute("SELECT COUNT(*) FROM meta_decks WHERE leader_id=?", (code,)).fetchone()[0]
    if not c and not n:
        return None
    name = _clean_card_name(c["name"]) if c else code
    color = (c["card_color"] if c else "") or ""
    img = c["image_url"] if c else db.execute(
        "SELECT leader_image FROM meta_decks WHERE leader_id=? AND leader_image<>'' LIMIT 1",
        (code,)).fetchone()
    img = (c["image_url"] if c and c["image_url"] else (img[0] if img else ""))
    _lead_base = _base_image_map(db, [code]).get(code)
    if _lead_base:
        img = _lead_base   # match the leader's own /card detail image
    wins = db.execute("SELECT COUNT(*) FROM meta_decks WHERE leader_id=? AND "
                      "(players LIKE '%1st%' OR players LIKE '%Winner%' OR players LIKE '%Champion%')",
                      (code,)).fetchone()[0]
    share = round(n / total * 100, 1)

    _all_recent = db.execute(
        "SELECT event_name,event_date,country,players,winner FROM meta_decks WHERE leader_id=?",
        (code,)).fetchall()
    recent = sorted(_all_recent, key=lambda r: _event_date_key(r["event_date"]), reverse=True)[:10]
    rows = "".join(
        f'<tr><td>{_h(r["event_name"] or "-")}</td><td>{_h(r["event_date"] or "-")}</td>'
        f'<td>{_h(r["country"] or "-")}</td><td><span class="pill">{_h(r["players"] or "-")}</span></td>'
        f'<td>{_h(r["winner"] or "-")}</td></tr>' for r in recent)
    recent_html = (f'<div class="box"><h2>Recent tournament decks</h2>'
                   f'<div style="overflow-x:auto"><table><thead><tr><th>Deck</th><th>Date</th>'
                   f'<th>Region</th><th>Place</th><th>Player</th></tr></thead><tbody>{rows}</tbody></table></div></div>'
                   ) if recent else ""

    used = db.execute(
        "SELECT mdc.card_id AS cid, ca.name AS nm, ca.image_url AS img, "
        "COUNT(DISTINCT mdc.deck_id) AS decks FROM meta_deck_cards mdc "
        "JOIN meta_decks d ON d.id=mdc.deck_id LEFT JOIN cards ca ON ca.card_id=mdc.card_id "
        "WHERE d.leader_id=? AND mdc.card_id<>? GROUP BY mdc.card_id ORDER BY decks DESC LIMIT 12",
        (code, code)).fetchall()
    _used_base = _base_image_map(db, [u["cid"] for u in used])
    minis = "".join(
        f'<a class="mini" href="/card/{_h(u["cid"])}">'
        f'<img src="{_h(_used_base.get(u["cid"]) or u["img"])}" alt="{_h(_clean_card_name(u["nm"]) or u["cid"])}" loading="lazy">'
        f'<div class="nm">{_h(_clean_card_name(u["nm"]) or u["cid"])}</div>'
        f'<div class="u">{u["decks"]}/{n} decks</div></a>' for u in used if u["img"])
    used_html = (f'<div class="box"><h2>Most-used cards in {_h(name)} decks</h2>'
                 f'<div class="grid">{minis}</div></div>') if minis else ""

    imgtag = (f'<img class="cardimg" src="{_h(img)}" alt="{_h(name)} leader One Piece deck" loading="lazy">'
              if img else "")
    canonical = f"{_SITE_URL}/leader/{code}"
    body = (
        f'<div class="crumb"><a href="/">Home</a> / <a href="/meta">Meta Decks</a> / {_h(name)}</div>'
        f'<a class="backbtn" href="/meta" onclick="return _goBack(\'/meta\')">← Back to Meta Decks</a>'
        f'<div class="top"><div>{imgtag}</div><div>'
        f'<h1>{_h(name)} Deck</h1><div class="sub">{_h(code)}{(" · "+_h(color)) if color else ""} · One Piece TCG meta</div>'
        '<div class="statrow">'
        f'<div class="stat"><div class="v">{n}</div><div class="l">Tournament decks</div></div>'
        f'<div class="stat"><div class="v">{wins}</div><div class="l">1st-place finishes</div></div>'
        f'<div class="stat"><div class="v">{share}%</div><div class="l">Meta share</div></div>'
        '</div>'
        f'{_buy_buttons_html(code, name)}'
        '<div class="buynote">Buy the leader card. Opens a marketplace search.</div>'
        f'</div></div>{recent_html}{used_html}'
        '<p style="color:var(--muted);font-size:12px;margin-top:20px">'
        f'<a href="/meta#leader={_h(code)}" style="color:var(--gold)">← See all {_h(name)} decks</a></p>')
    title = f"{name} Deck — One Piece TCG Meta, Decklists & Cards | Grand Line"
    desc = (f"{name} ({code}) One Piece Card Game deck: {n} tournament decks, {wins} wins, "
            f"{share}% meta share. Winning decklists, most-used cards and prices.")
    # Leader card's own price for the Offer (prefer the plain-base variant, else
    # the catalog value), so the Product schema is valid for rich results.
    lead_price = None
    try:
        r = db.execute("SELECT market_price FROM card_variants WHERE card_id=? AND is_base=1 "
                       "AND market_price IS NOT NULL LIMIT 1", (code,)).fetchone()
        lead_price = r[0] if r else (c["market_price"] if c else None)
    except Exception:
        lead_price = c["market_price"] if c else None
    product = {
        "@context": "https://schema.org", "@type": "Product",
        "name": f"{name} (Leader)", "sku": code,
        "category": "One Piece Card Game",
        "brand": {"@type": "Brand", "name": "One Piece Card Game"},
        "description": desc,
    }
    if img:
        product["image"] = img
    if lead_price is not None:
        product["offers"] = {
            "@type": "Offer",
            "price": f"{float(lead_price):.2f}",
            "priceCurrency": "USD",
            "availability": "https://schema.org/InStock",
            "url": canonical,
        }
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{_SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Meta Decks", "item": f"{_SITE_URL}/meta"},
            {"@type": "ListItem", "position": 3, "name": f"{name} Deck", "item": canonical},
        ],
    }
    # Only emit Product when it has an offer (Google requires offers/review/
    # aggregateRating); otherwise the breadcrumb alone keeps the page valid.
    schema = (_jsonld(product) if "offers" in product else "") + _jsonld(crumbs)
    return _seo_shell(title, desc, canonical, body, schema,
                      image=img, og_type="product")


def render_set_page(prefix: str) -> bytes | None:
    """Server-rendered, crawlable page listing every card in one set (e.g.
    /set/OP18), so Google can rank it for '<set> card list' searches. Reuses the
    card-page design; each card links to its own /card/<code> page."""
    db = get_db()
    rows = db.execute(
        "SELECT card_id, name, image_url, set_name FROM cards WHERE card_id LIKE ? "
        "ORDER BY CASE card_type WHEN 'Leader' THEN 0 ELSE 1 END, card_id",
        (prefix + "-%",)).fetchall()
    if not rows:
        return None
    rows = [dict(r) for r in rows]
    set_name = _set_name_for(db, prefix)
    n = len(rows)
    base_img = _base_image_map(db, [r["card_id"] for r in rows])
    for r in rows:
        if base_img.get(r["card_id"]):
            r["image_url"] = base_img[r["card_id"]]
    minis = "".join(
        f'<a class="mini" href="/card/{_h(r["card_id"])}">'
        + (f'<img src="{_h(r["image_url"])}" alt="{_h(_clean_card_name(r["name"]) or r["card_id"])} '
           f'{_h(r["card_id"])} One Piece card" loading="lazy" onerror="this.style.display=\'none\'">'
           if r["image_url"] else "")
        + f'<div class="nm">{_h(_clean_card_name(r["name"]) or r["card_id"])}</div>'
        + f'<div class="u">{_h(r["card_id"])}</div></a>'
        for r in rows)
    cover = f"{_SITE_URL}/assets/{prefix}.jpg"
    canonical = f"{_SITE_URL}/set/{prefix}"
    body = (
        f'<div class="crumb"><a href="/">Home</a> / <a href="/database">Card Database</a> / {_h(set_name)}</div>'
        f'<h1>{_h(set_name)} — Card List</h1>'
        f'<div class="sub">{_h(prefix)} · {n} cards · One Piece Card Game</div>'
        '<p style="color:var(--muted);font-size:14px;margin:12px 0 24px;max-width:720px">'
        f'Every card in {_h(set_name)} ({_h(prefix)}) — browse all {n} cards with images, '
        'then click any card for its full details, printings and price.</p>'
        f'<div class="grid">{minis}</div>')
    title = f"{set_name} ({prefix}) Card List — All Cards & Prices | Grand Line"
    desc = (f"{set_name} ({prefix}) full card list: all {n} One Piece Card Game cards with "
            "images. Browse every card in the set with details, printings and prices.")
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{_SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Card Database", "item": f"{_SITE_URL}/database"},
            {"@type": "ListItem", "position": 3, "name": set_name, "item": canonical},
        ],
    }
    return _seo_shell(title, desc, canonical, body, _jsonld(crumbs),
                      image=cover, og_type="website")


# Families spotlighted on the /spoilers (New & Upcoming) page, in display order,
# with the human label for each. Keyed off the card_id prefix (OP17, EB04, ...).
_SPOILER_FAMILIES = ("OP", "EB", "PRB", "ST")
_FAMILY_LABEL = {"OP": "Main Booster", "EB": "Extra Booster",
                 "PRB": "Premium Booster", "ST": "Starter Deck"}
# How many of the newest sets to feature per family. Starter decks usually
# release in pairs (e.g. ST-37 + ST-38 together), so show the two newest.
_FAMILY_SHOW = {"ST": 2}
_PFX_RE = re.compile(r"^([A-Z]+?)(\d+)$")


def _latest_set_prefixes(db) -> list[str]:
    """The newest card_id prefix(es) in each spotlighted family (e.g. OP17, EB04,
    PRB02, ST38), returned in family display order. Most families show their one
    newest set; starter decks show the two newest (they release in pairs), per
    _FAMILY_SHOW.

    Fully automatic: the daily importer (add_new_set) inserts a higher-numbered
    set on its own, and this picks it up with no manual change -- that's what
    makes the /spoilers page self-updating."""
    by_fam: dict[str, list[tuple[str, int]]] = {}
    for (pfx,) in db.execute(
            "SELECT DISTINCT substr(card_id,1,instr(card_id,'-')-1) AS pfx "
            "FROM cards WHERE instr(card_id,'-')>0"):
        m = _PFX_RE.match(pfx or "")
        if not m:
            continue
        fam, num = m.group(1), int(m.group(2))
        if fam not in _SPOILER_FAMILIES:
            continue
        by_fam.setdefault(fam, []).append((pfx, num))
    out: list[str] = []
    for fam in _SPOILER_FAMILIES:
        sets = sorted(by_fam.get(fam, []), key=lambda t: t[1], reverse=True)
        out.extend(pfx for pfx, _ in sets[:_FAMILY_SHOW.get(fam, 1)])
    return out


def render_spoilers() -> bytes | None:
    """Server-rendered, crawlable "New & Upcoming Cards" page: the newest set in
    each family (main booster, extra booster, premium booster, starter deck),
    each as a card grid. Self-updating -- shows whatever is newest in the catalog,
    so freshly-revealed cards appear here as the daily importer adds them."""
    db = get_db()
    sections: list[str] = []
    cover = ""
    for pfx in _latest_set_prefixes(db):
        rows = db.execute(
            "SELECT card_id, name, image_url FROM cards WHERE card_id LIKE ? "
            "ORDER BY CASE card_type WHEN 'Leader' THEN 0 ELSE 1 END, card_id",
            (pfx + "-%",)).fetchall()
        if not rows:
            continue
        rows = [dict(r) for r in rows]
        base_img = _base_image_map(db, [r["card_id"] for r in rows])
        for r in rows:
            if base_img.get(r["card_id"]):
                r["image_url"] = base_img[r["card_id"]]
        set_name = _set_name_for(db, pfx)
        fam = _PFX_RE.match(pfx).group(1)
        label = _FAMILY_LABEL.get(fam, "Set")
        n = len(rows)
        if not cover:
            cover = f"{_SITE_URL}/assets/{pfx}.jpg"
        minis = "".join(
            f'<a class="mini" href="/card/{_h(r["card_id"])}">'
            + (f'<img src="{_h(r["image_url"])}" alt="{_h(_clean_card_name(r["name"]) or r["card_id"])} '
               f'{_h(r["card_id"])} One Piece card" loading="lazy" onerror="this.style.display=\'none\'">'
               if r["image_url"] else "")
            + f'<div class="nm">{_h(_clean_card_name(r["name"]) or r["card_id"])}</div>'
            + f'<div class="u">{_h(r["card_id"])}</div></a>'
            for r in rows)
        sections.append(
            '<section style="margin:0 0 34px">'
            '<div style="display:flex;align-items:baseline;justify-content:space-between;'
            'gap:12px;flex-wrap:wrap;margin:0 0 6px">'
            f'<h2 style="margin:0;font-size:20px">{_h(set_name)}</h2>'
            f'<a href="/set/{_h(pfx)}" style="color:var(--gold);font-weight:600;font-size:13px;'
            f'text-decoration:none;white-space:nowrap">View full {_h(pfx)} set →</a></div>'
            f'<div class="sub">{_h(label)} · {_h(pfx)} · {n} cards</div>'
            f'<div class="grid">{minis}</div></section>')

    if not sections:
        return None

    intro = (
        '<p style="color:var(--muted);font-size:14px;line-height:1.7;max-width:760px;margin:12px 0 26px">'
        'The latest <strong style="color:var(--ink)">One Piece Card Game</strong> cards — the newest main '
        'booster, extra booster, premium booster and starter deck in the game, with full card art. '
        'New sets appear here automatically as they are revealed and added to our database, so check back '
        'as each set rolls out. Click any card for its full effect text, printings and details, or open a '
        "set's complete list.</p>")
    body = (
        '<div class="crumb"><a href="/">Home</a> / New &amp; Upcoming Cards</div>'
        '<h1>New &amp; Upcoming Cards</h1>'
        '<div class="sub">The newest One Piece Card Game sets</div>'
        + intro + "".join(sections))
    title = "New & Upcoming One Piece Card Game Cards — Latest Sets | Grand Line"
    desc = ("The newest One Piece Card Game cards and sets — latest main booster, extra booster and starter "
            "decks with full card art. New cards added automatically as they are revealed.")
    canonical = f"{_SITE_URL}/spoilers"
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{_SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "New & Upcoming Cards", "item": canonical},
        ],
    }
    return _seo_shell(title, desc, canonical, body, _jsonld(crumbs),
                      image=(cover or f"{_SITE_URL}/assets/OP01.jpg"), og_type="website")


_GUIDES_BY_SLUG = {g["slug"]: g for g in GUIDES}


def render_guides_index() -> bytes:
    """Crawlable index of the original guide articles (/guides)."""
    cards = "".join(
        f'<a class="mini" href="/guides/{_h(g["slug"])}" style="text-align:left;padding:16px">'
        f'<div class="u" style="font-size:15px;color:var(--ink);margin-bottom:6px">{_h(g["h1"])}</div>'
        f'<div class="nm" style="white-space:normal;color:var(--muted);font-size:13px;line-height:1.6">{_h(g["lead"])}</div>'
        f'<div style="color:var(--gold);font-weight:600;font-size:13px;margin-top:10px">Read guide →</div></a>'
        for g in GUIDES)
    body = (
        '<div class="crumb"><a href="/">Home</a> / Guides</div>'
        '<h1>One Piece Card Game Guides</h1>'
        '<div class="sub">Original, beginner-friendly guides to the One Piece Card Game</div>'
        '<p style="color:var(--muted);font-size:14px;line-height:1.7;max-width:760px;margin:12px 0 26px">'
        'New to the <strong style="color:var(--ink)">One Piece Card Game</strong>, or sharpening up? '
        'These plain-English guides cover the rules, how to read a card, building your first deck and '
        'making sense of the competitive meta — then point you to the free tools to put it into practice.</p>'
        f'<div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(260px,1fr))">{cards}</div>')
    title = "One Piece Card Game Guides — Rules, Cards & Deck Building | Grand Line"
    desc = ("Beginner-friendly One Piece Card Game guides: the rules, how to read a card, "
            "deck-building basics and understanding the meta. Free and original.")
    canonical = f"{_SITE_URL}/guides"
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{_SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": canonical},
        ],
    }
    return _seo_shell(title, desc, canonical, body, _jsonld(crumbs), og_type="website")


def render_guide(slug: str) -> bytes | None:
    """One original guide article (/guides/<slug>)."""
    g = _GUIDES_BY_SLUG.get(slug)
    if not g:
        return None
    canonical = f"{_SITE_URL}/guides/{slug}"
    updated = g.get("updated", "")
    body = (
        '<div class="crumb"><a href="/">Home</a> / <a href="/guides">Guides</a> / '
        f'{_h(g["h1"])}</div>'
        f'<h1>{_h(g["h1"])}</h1>'
        f'<div class="sub">{_h(g["lead"])}</div>'
        + (f'<div class="sub" style="margin-top:-8px">Last updated: {_h(updated)}</div>' if updated else "")
        + '<article class="guide" style="max-width:760px;font-size:15px;line-height:1.8;color:var(--ink)">'
        + g["body"]
        + '</article>'
        '<p style="margin-top:28px"><a class="backbtn" href="/guides">← All guides</a></p>')
    # Article schema marks this as genuine editorial content.
    article = {
        "@context": "https://schema.org", "@type": "Article",
        "headline": g["h1"], "description": g["desc"],
        "author": {"@type": "Organization", "name": "Grand Line"},
        "publisher": {"@type": "Organization", "name": "Grand Line"},
        "mainEntityOfPage": canonical,
    }
    if updated:
        article["datePublished"] = updated
        article["dateModified"] = updated
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{_SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": f"{_SITE_URL}/guides"},
            {"@type": "ListItem", "position": 3, "name": g["h1"], "item": canonical},
        ],
    }
    return _seo_shell(g["title"] + " | Grand Line", g["desc"], canonical, body,
                      _jsonld(article) + _jsonld(crumbs), og_type="article")


def render_sitemap() -> bytes:
    """XML sitemap listing the main pages + every card and leader page, so
    Google can discover and index them all (they aren't in the nav).

    Each URL carries a <lastmod> so crawlers can prioritise what changed: the
    site's daily-refreshed hub pages and leaders get today's build date; each
    card gets the date of its most recent price snapshot (falling back to the
    build date if it has never been priced)."""
    db = get_db()
    today = _dt.date.today().isoformat()
    # One query for every card's latest price date -> avoids a per-card lookup.
    last_priced: dict[str, str] = {}
    try:
        for cid, d in db.execute(
                "SELECT card_id, MAX(date) FROM price_history GROUP BY card_id"):
            if d:
                last_priced[cid] = str(d)[:10]
    except Exception:
        pass

    # (loc, lastmod) pairs.
    entries: list[tuple[str, str]] = [
        (_SITE_URL + p, today)
        for p in ("/", "/database", "/market", "/meta", "/deck-builder", "/spoilers", "/guides", "/news", "/about", "/privacy", "/terms")]
    entries += [(f"{_SITE_URL}/guides/{g['slug']}", today) for g in GUIDES]
    try:
        # Exclude variant-printing codes (e.g. P-029_R1): those URLs 301-redirect
        # to the base card, so listing them in the sitemap just advertises
        # redirects. Only the canonical base codes (no "_") get their own page.
        entries += [(f"{_SITE_URL}/card/{r[0]}", last_priced.get(r[0], today))
                    for r in db.execute(
                        "SELECT card_id FROM cards WHERE instr(card_id, '_') = 0 "
                        "ORDER BY card_id")]
        entries += [(f"{_SITE_URL}/leader/{r[0]}", today)
                    for r in db.execute(
                        "SELECT DISTINCT leader_id FROM meta_decks WHERE leader_id<>''")]
        entries += [(f"{_SITE_URL}/set/{r[0]}", today)
                    for r in db.execute(
                        "SELECT DISTINCT substr(card_id,1,instr(card_id,'-')-1) AS s "
                        "FROM cards WHERE instr(card_id,'-')>0 AND s<>'' ORDER BY s")]
    except Exception:
        pass
    body = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{_h(u)}</loc><lastmod>{_h(lm)}</lastmod></url>"
                      for u, lm in entries)
            + "</urlset>")
    return body.encode("utf-8")


_ROBOTS = (
    "User-agent: *\n"
    "Allow: /\n"
    # Internal POST-only JSON endpoints + auth/gated routes: not real pages, and
    # a crawler GET to them 404s (they only accept POST). Keep crawlers off them.
    "Disallow: /api/\n"
    "Disallow: /whop/\n"
    "Disallow: /tracker\n"
    f"\nSitemap: {_SITE_URL}/sitemap.xml\n"
).encode("utf-8")


ROUTES = {
    "/api/lookup": api_lookup,
    "/api/add": api_add,
    "/api/update": api_update,
    "/api/remove": api_remove,
    "/api/settings": api_settings,
    "/api/image": api_image,
    "/api/deck_cost": api_deck_cost,
    "/api/database": api_database,
    "/api/meta": api_meta,
    "/api/meta_ranking": api_meta_ranking,
    "/api/market": api_market,
    "/api/price_history": api_price_history,
    "/api/news": api_news,
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str, extra_headers=None,
              cache_control: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        # Dynamic pages stay no-store (fresh prices/meta); static assets opt into
        # a real cache via cache_control= so browsers stop re-downloading them on
        # every visit/scroll (big latency + Railway-egress win).
        self.send_header("Cache-Control", cache_control)
        for k, v in (extra_headers or []):
            self.send_header(k, v)
        self.end_headers()
        if getattr(self, "_head_only", False):
            return  # HEAD request: headers only, no body
        self.wfile.write(body)

    def _redirect(self, url: str, extra_headers=None, status: int = 302) -> None:
        self.send_response(status)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        for k, v in (extra_headers or []):
            self.send_header(k, v)
        self.end_headers()

    def _cookie(self, name: str) -> str | None:
        from http.cookies import SimpleCookie
        raw = self.headers.get("Cookie", "")
        if not raw:
            return None
        try:
            jar = SimpleCookie()
            jar.load(raw)
        except Exception:
            return None
        m = jar.get(name)
        return m.value if m else None

    def _bind_context(self) -> dict | None:
        """Point this request at the right user's data. Returns the session
        (or None). Resets to single-user defaults first so a reused worker
        thread never leaks the previous request's user."""
        _ctx.user_key = ""
        _ctx.username = ""
        _ctx.display_currency = None
        if not auth.WHOP_ENABLED:
            return None  # single-user / local mode
        session = auth.get_session(self._cookie(auth.COOKIE_SESSION))
        if session:
            _ctx.user_key = session["user_id"]
            _ctx.username = session.get("username", "")
            _ctx.display_currency = _read_user_currency(session["user_id"])
        return session

    def _gate(self) -> None:
        body = auth.gate_page(
            "Members only",
            "This One Piece card tracker is for active members. "
            "Subscribe on Whop to unlock it, or log in if you already have.",
            "Subscribe on Whop", auth.WHOP_PRODUCT_URL,
            "I already subscribed — log in", "/whop/login")
        self._send(200, body, "text/html; charset=utf-8")

    # --- Whop OAuth ------------------------------------------------------
    def _login(self) -> None:
        if not auth.WHOP_ENABLED:
            return self._send(503, b"Login not configured", "text/plain")
        state, _nonce, verifier, url = auth.new_login_state()
        secure = "; Secure" if os.environ.get("PORT") else ""
        self._redirect(url, extra_headers=[
            ("Set-Cookie", f"{auth.COOKIE_STATE}={state}; Path=/; HttpOnly; Max-Age=600; SameSite=Lax{secure}"),
            ("Set-Cookie", f"{auth.COOKIE_VERIFIER}={verifier}; Path=/; HttpOnly; Max-Age=600; SameSite=Lax{secure}"),
        ])

    def _callback(self, query: str) -> None:
        from urllib.parse import parse_qs
        if not auth.WHOP_ENABLED:
            return self._send(503, b"Login not configured", "text/plain")
        params = parse_qs(query)
        if params.get("error"):
            return self._send(400, f"Login error: {params.get('error')[0]}".encode(), "text/plain")
        code = (params.get("code") or [""])[0]
        state = (params.get("state") or [""])[0]
        if not code or state != self._cookie(auth.COOKIE_STATE):
            return self._send(403, b"Login check failed - please try again.", "text/plain")
        verifier = self._cookie(auth.COOKIE_VERIFIER)
        try:
            tokens = auth.exchange_code(code, verifier)
            user = auth.user_info(tokens["access_token"])
        except Exception as exc:  # surface the failure rather than a blank page
            return self._send(500, f"Login failed: {exc}".encode(), "text/plain; charset=utf-8")

        user_id, username = auth.extract_identity(user)
        if not user_id:
            return self._send(500, b"Could not read your Whop identity.", "text/plain")
        if not auth.has_active_membership(user_id, tokens.get("access_token")):
            return self._send(200, auth.gate_page(
                f"Welcome, {username}",
                "We couldn't find an active subscription on your Whop account. "
                "If you just subscribed, wait a few seconds and try again.",
                "Subscribe on Whop", auth.WHOP_PRODUCT_URL, "Try again", "/whop/login"),
                "text/html; charset=utf-8")

        sid = auth.new_session(user_id, username)
        secure = "; Secure" if os.environ.get("PORT") else ""
        # Land members on the tracker itself; "/" is now the free homepage.
        self._redirect("/tracker", extra_headers=[
            ("Set-Cookie", f"{auth.COOKIE_SESSION}={sid}; Path=/; HttpOnly; Max-Age=86400; SameSite=Lax{secure}"),
            ("Set-Cookie", f"{auth.COOKIE_STATE}=; Path=/; Max-Age=0"),
            ("Set-Cookie", f"{auth.COOKIE_VERIFIER}=; Path=/; Max-Age=0"),
        ])

    def _logout(self) -> None:
        auth.drop_session(self._cookie(auth.COOKIE_SESSION))
        self._redirect("/", extra_headers=[("Set-Cookie", f"{auth.COOKIE_SESSION}=; Path=/; Max-Age=0")])

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib naming
        # Reuse do_GET's routing but emit headers only (crawlers / sitemap
        # checkers ping URLs with HEAD; without this the stdlib returns 501).
        self._head_only = True
        try:
            self.do_GET()
        finally:
            self._head_only = False

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        path, _, query = self.path.partition("?")

        if path == "/whop/login":
            return self._login()
        if path == "/whop/callback":
            return self._callback(query)
        if path == "/whop/logout":
            return self._logout()

        session = self._bind_context()
        is_public = (path in PUBLIC_PAGES or path == "/carddetail.js"
                     or path.startswith("/assets/") or path == "/img"
                     or path.startswith("/guides/")
                     or path in ("/ads.txt", "/robots.txt", "/sitemap.xml")
                     or path == indexnow.KEY_PATH)
        if auth.WHOP_ENABLED and not session and not is_public:
            return self._gate()

        if path == "/":
            self._send(200, _page("home.html"), "text/html; charset=utf-8")
            return
        elif path in ("/tracker", "/tracker/"):
            self._send(200, _page("dashboard.html"), "text/html; charset=utf-8")
            return
        elif path == "/carddetail.js":
            self._send(200, _static("carddetail.js"), "application/javascript; charset=utf-8")
            return
        elif path == "/database":
            self._send(200, _page("database.html"), "text/html; charset=utf-8")
            return
        elif path == "/meta":
            self._send(200, _page("meta.html"), "text/html; charset=utf-8")
            return
        elif path == "/news":
            self._send(200, _page("news.html"), "text/html; charset=utf-8")
            return
        elif path == "/market":
            self._send(200, _page("market.html"), "text/html; charset=utf-8")
            return
        elif path == "/deck-builder":
            self._send(200, _page("deckbuilder.html"), "text/html; charset=utf-8")
            return
        elif path == "/spoilers":
            body = render_spoilers()
            self._send(200, body, "text/html; charset=utf-8") if body else \
                self._send(404, b"Not found", "text/plain")
            return
        elif path == "/guides":
            self._send(200, render_guides_index(), "text/html; charset=utf-8")
            return
        elif path.startswith("/guides/"):
            slug = path[len("/guides/"):].strip("/")
            body = render_guide(slug)
            self._send(200, body, "text/html; charset=utf-8") if body else \
                self._send(404, b"Guide not found", "text/plain")
            return
        elif path == "/img":
            # Same-origin card-image proxy for the Deck Builder's image export.
            # Host-locked to optcgapi.com (see _proxy_card_image).
            from urllib.parse import parse_qs
            target = (parse_qs(query).get("u") or [""])[0]
            got = _proxy_card_image(target)
            if got is None:
                self._send(404, b"404 Not Found", "text/plain")
            else:
                body, ctype = got
                self._send(200, body, ctype, cache_control="public, max-age=604800")
            return
        elif path.startswith("/assets/"):
            filename = path[len("/assets/"):]
            assets_dir = (config.BASE_DIR / "assets").resolve()
            target = (assets_dir / filename).resolve()
            # Refuse anything that escapes the assets directory: a request like
            # /assets/../config.py or /assets/../../proc/self/environ would
            # otherwise read arbitrary files (incl. env secrets) off the host.
            if target != assets_dir and assets_dir not in target.parents:
                self._send(404, b"404 Not Found", "text/plain")
                return
            try:
                body = target.read_bytes()
                # Box covers / brand art / early-set card images rarely change;
                # cache them for a week so repeat views are instant and we stop
                # re-serving the same bytes from Railway on every request.
                self._send(200, body, "image/jpeg",
                           cache_control="public, max-age=604800")
            except OSError:
                self._send(404, b"404 Not Found", "text/plain")
            return
        elif path.startswith("/api/data"):
            payload = cached_payload(force="refresh=1" in query)
            self._send(200, json.dumps(payload).encode("utf-8"), "application/json")
            return
        elif path == "/privacy":
            self._send(200, render_privacy(), "text/html; charset=utf-8")
            return
        elif path == "/terms":
            self._send(200, render_terms(), "text/html; charset=utf-8")
            return
        elif path == "/about":
            self._send(200, render_about(), "text/html; charset=utf-8")
            return
        elif path == "/sitemap.xml":
            self._send(200, render_sitemap(), "application/xml; charset=utf-8")
            return
        elif path == "/robots.txt":
            self._send(200, _ROBOTS, "text/plain; charset=utf-8")
            return
        elif path == "/ads.txt":
            self._send(200, _ADS_TXT, "text/plain; charset=utf-8",
                       cache_control="public, max-age=86400")
            return
        elif path == indexnow.KEY_PATH:
            # IndexNow ownership-verification key file (Bing/Yandex fetch this).
            self._send(200, indexnow.key_file_body(), "text/plain; charset=utf-8")
            return
        elif path.startswith("/card/"):
            code = path[len("/card/"):].strip("/").upper()
            # Variant printing URLs (e.g. /card/P-029_R1, a reprint/parallel)
            # have no page of their own -- 301 them to the base card so Google
            # consolidates instead of seeing a 404.
            if "_" in code:
                base = code.split("_", 1)[0]
                if _looks_like_card_code(base):
                    return self._redirect(f"/card/{base}", status=301)
            body = render_card_page(code) if _looks_like_card_code(code) else None
            self._send(200, body, "text/html; charset=utf-8") if body else \
                self._send(404, b"Card not found", "text/plain")
            return
        elif path.startswith("/leader/"):
            code = path[len("/leader/"):].strip("/").upper()
            body = render_leader_page(code) if _looks_like_card_code(code) else None
            self._send(200, body, "text/html; charset=utf-8") if body else \
                self._send(404, b"Leader not found", "text/plain")
            return
        elif path.startswith("/set/"):
            prefix = path[len("/set/"):].strip("/").upper()
            body = render_set_page(prefix) if re.fullmatch(r"[A-Z0-9]{1,6}", prefix) else None
            self._send(200, body, "text/html; charset=utf-8") if body else \
                self._send(404, b"Set not found", "text/plain")
            return

        self._send(404, b"404 Not Found", "text/plain")

    def _json(self, status: int, obj: dict) -> None:
        self._send(status, json.dumps(obj).encode("utf-8"), "application/json")

    def _origin_is_local(self) -> bool:
        """Reject cross-site writes.

        Any page you visit can POST to 127.0.0.1 in the background. Browsers
        attach an Origin header to such requests, so requiring it to be this
        server (or absent, as for curl) blocks that without needing tokens.
        """
        origin = self.headers.get("Origin")
        if origin is None:
            return True  # not a browser form/fetch; no ambient authority to abuse
        host = self.headers.get("Host", "")
        return origin in (f"http://{host}", f"https://{host}")

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        path, _, _ = self.path.partition("?")
        handler = ROUTES.get(path)
        if handler is None:
            return self._json(404, {"ok": False, "error": "Unknown endpoint."})

        if not self._origin_is_local():
            return self._json(403, {"ok": False, "error": "Cross-site request refused."})

        # A write only makes sense for a logged-in user (in multi-user mode).
        session = self._bind_context()
        # Collection writes are never available without a real user — this also
        # closes them on the public free deploy (where there is no session).
        if path in WRITE_API and not session:
            return self._json(401, {"ok": False, "error": "Please log in.", "login": True})
        if auth.WHOP_ENABLED and not session and path not in PUBLIC_API:
            return self._json(401, {"ok": False, "error": "Please log in.", "login": True})

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._json(400, {"ok": False, "error": "Bad Content-Length."})
        if length > MAX_BODY_BYTES:
            return self._json(413, {"ok": False, "error": "Request too large."})

        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object.")
        except ValueError:
            return self._json(400, {"ok": False, "error": "Malformed request."})

        try:
            result = handler(payload)
        except CollectionChanged as exc:
            return self._json(409, {"ok": False, "error": str(exc), "stale": True})
        except ValueError as exc:
            return self._json(400, {"ok": False, "error": str(exc)})
        except Exception:  # never take the server down over one bad request
            import traceback
            traceback.print_exc()  # full detail to server logs, not the client
            return self._json(500, {"ok": False, "error": "Unexpected server error."})

        self._json(200, {"ok": True, **result})

    def log_message(self, *args) -> None:
        """Silence per-request logging; the console is for the report."""


def serve(open_browser: bool = True) -> int:
    """Run the dashboard until Ctrl+C."""
    # Railway sets $PORT; locally fall back to config. Bind 0.0.0.0 only when
    # hosted, so a local run is not exposed to the network.
    port = int(os.environ.get("PORT") or config.DASHBOARD_PORT)
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"TCG portfolio dashboard -> {url}")
    print("Ctrl+C to stop.")

    # When hosted, run the daily price snapshot in-process (see scheduler.py).
    # Skipped locally so a dev run doesn't fire network jobs on startup.
    if os.environ.get("PORT") and os.environ.get("DAILY_JOBS", "1") != "0":
        try:
            import scheduler
            scheduler.start()
        except Exception as exc:
            print(f"[scheduler] not started: {exc}")

    if open_browser and not os.environ.get("PORT"):
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
