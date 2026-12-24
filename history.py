"""Maintain a bounded, public archive of attributed transfer-report metadata.

The live feed stays at three days. Historical files are grouped by UTC
publication month so unchanged months do not need to be rewritten or fetched.
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import re
import subprocess
from collections import defaultdict
from itertools import chain
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

from collect import FEEDS, excluded, is_transfer
from enrich import names, norm, publisher_country, report_league

SCHEMA = 1
RETENTION_DAYS = None
MAX_ROWS = None
MAX_BACKFILL_SNAPSHOTS = 350
MONTH_FILE = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])\.json")
TEXT_FIELDS = ("id", "url", "date", "title", "title_en", "club", "league", "source",
               "publisher_domain", "language", "author", "country", "first_seen", "snippet", "snippet_type")


def parse_date(value):
    try:
        value = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return value.astimezone(dt.timezone.utc) if value.tzinfo else None
    except (ValueError, TypeError):
        return None


def iso(value):
    return value.isoformat()


def article_key(url):
    try:
        u = urlsplit(url)
        if u.scheme != "https" or not u.hostname or u.username or u.password:
            return ""
        host = u.hostname.lower().removeprefix("www.")
        query = urlencode(sorted(
            ((k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")),
            key=lambda p: p[0],
        ))
        return host + u.path.rstrip("/") + ("?" + query if query else "")
    except (ValueError, TypeError):
        return ""


def row_key(row):
    return article_key(row.get("url", "")), row.get("club") or "Other clubs"


def source_feeds(snapshot):
    by_name = defaultdict(list)
    for name, _lang, url in FEEDS:
        by_name[name].append(url)
    for source in snapshot.get("sources", []):
        if source.get("title") and source.get("url"):
            by_name[source["title"]].append(source["url"])
    return by_name


def extracted_names(title, translation):
    candidates = {}
    for name in names(title) + names(translation):
        candidates.setdefault(norm(name), name)
    return list(candidates.values())[:8]


def clean_row(row, observed, now, feeds=None):
    if row.get("kind") != "transfer":
        return None
    if not isinstance(row.get("title"), str) or not row["title"].strip():
        return None
    key, club = row_key(row)
    published = parse_date(row.get("date"))
    if not key or not published or published > now + dt.timedelta(minutes=10):
        return None
    if excluded(row["title"], row["url"]) or excluded(row.get("title_en", ""), row["url"]):
        return None
    # Backfills predate the current transfer classifier. Reject known noise but
    # retain articles collected through a dedicated transfer feed.
    if feeds is not None and not (
        is_transfer(row["title"], row["url"]) or
        any(is_transfer(row["title"], row["url"], feed) for feed in feeds.get(row.get("source"), ()))
    ):
        return None
    result = {f: row[f] for f in TEXT_FIELDS if isinstance(row.get(f), str) and row[f]}
    for field in ("title", "title_en", "snippet", "author"):
        if field in result:
            result[field] = " ".join(html.unescape(result[field]).split())
    result["kind"] = "transfer"
    result["club"] = club
    result["date"] = iso(published)
    result["url"] = row["url"]
    result["id"] = row.get("id") or hashlib.sha256((key + "|" + club).encode()).hexdigest()[:20]
    # The timestamp means when the report first appeared in an observed snapshot,
    # not when it was first published. Keep the oldest timestamp on later merges.
    first_seen = parse_date(row.get("first_seen"))
    if observed and (not first_seen or observed < first_seen):
        first_seen = observed
    if first_seen:
        result["first_seen"] = iso(first_seen)
    author_key = norm(result.get("author", ""))
    result["possible_players"] = [n for n in extracted_names(result["title"], result.get("title_en", "")) if not author_key or norm(n) != author_key]
    if row.get("player_evidence") == ["structured_article"] and len(row.get("possible_players", [])) == 1 and isinstance(row["possible_players"][0], str) and (not author_key or norm(row["possible_players"][0]) != author_key):
        result["possible_players"] = row["possible_players"][:1]
        result["player_evidence"] = ["structured_article"]
        if (row.get("article_direction"), row.get("article_report_type")) in {("arrival","reported_interest"),("departure","reported_exit"),("unclassified","contract"),("unclassified","pundit_suggestion")}:
            result["article_direction"] = row["article_direction"]
            result["article_report_type"] = row["article_report_type"]
    pub = result.get("publisher_domain") or urlsplit(result["url"]).hostname
    result["publisher_domain"] = pub.removeprefix("www.")
    country = publisher_country(pub)
    if country != "Unknown" or not result.get("country"):
        result["country"] = country
    result["league"] = report_league(result)
    return result


def merge_row(old, new):
    # A missing translation or byline must not erase information we've retained.
    merged = dict(old)
    merged.update({k: v for k, v in new.items() if v not in (None, "", [])})
    for field in ("title", "title_en", "snippet", "author"):
        if isinstance(merged.get(field), str) and merged[field]:
            merged[field] = " ".join(html.unescape(merged[field]).split())
    for field in ("date", "first_seen"):
        dates = [d for v in (old.get(field), new.get(field)) if (d := parse_date(v))]
        if dates:
            merged[field] = iso(min(dates))
    # Recompute rather than perpetuating old, incorrect heuristic names.
    author_key = norm(merged.get("author", ""))
    trusted = next((r for r in (new, old) if r.get("player_evidence") == ["structured_article"] and len(r.get("possible_players", [])) == 1 and isinstance(r["possible_players"][0], str) and (not author_key or norm(r["possible_players"][0]) != author_key)), None)
    if trusted:
        merged["possible_players"] = trusted["possible_players"][:1]
        merged["player_evidence"] = ["structured_article"]
    else:
        merged.pop("player_evidence", None)
        merged["possible_players"] = [n for n in extracted_names(merged["title"], merged.get("title_en", "")) if not author_key or norm(n) != author_key]
    return merged


def merge_archive(existing, snapshots, now, *, max_rows=MAX_ROWS):
    rows = {}
    for raw in existing:
        published = parse_date(raw.get("date"))
        key = row_key(raw)
        if raw.get("kind") == "transfer" and key[0] and published and published <= now + dt.timedelta(minutes=10):
            # Previous shards were validated when written. Do not run name
            # extraction over the entire archive on every collection.
            rows[key] = dict(raw)
    for snapshot, reclassify in snapshots:
        if snapshot.get("demo") is not False:
            continue
        observed = parse_date(snapshot.get("updated"))
        if not observed:
            raise ValueError("Non-demo snapshot has no valid updated timestamp")
        feeds = source_feeds(snapshot) if reclassify else None
        for raw in snapshot.get("items", []):
            row = clean_row(raw, observed, now, feeds)
            if row:
                key = row_key(row)
                rows[key] = merge_row(rows.get(key, {}), row)
    ordered = sorted(rows.values(), key=lambda r: (parse_date(r["date"]), row_key(r)), reverse=True)
    return ordered[:max_rows]


def encoded_month(rows):
    # One compact JSON row per line keeps the generated files diff-friendly.
    return ("{\n\"items\":[\n" + ",\n".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) for r in rows
    ) + "\n]\n}\n").encode()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_archive(folder):
    folder = Path(folder)
    index = folder / "index.json"
    if not index.exists():
        if folder.exists() and any(folder.glob("????-??.json")):
            raise ValueError("Archive shards exist without their manifest; refusing to overwrite")
        return [], None
    manifest = json.loads(index.read_text())
    if manifest.get("schema_version") != SCHEMA or not isinstance(manifest.get("months"), list):
        raise ValueError("Unsupported archive manifest")
    rows = []
    seen = set()
    for month in manifest["months"]:
        path = month["file"]
        if not MONTH_FILE.fullmatch(path) or path in seen:
            raise ValueError("Invalid archive shard path")
        seen.add(path)
        data = (folder / path).read_bytes()
        if sha256(data) != month["sha256"]:
            raise ValueError("Archive shard failed its checksum: " + path)
        items = json.loads(data)["items"]
        if not isinstance(items, list) or len(items) != month["rows"]:
            raise ValueError("Archive shard row count mismatch: " + path)
        rows.extend(items)
    if len(rows) != manifest.get("rows"):
        raise ValueError("Archive manifest row count mismatch")
    return rows, manifest


def atomic_write(path, data):
    if path.exists() and path.read_bytes() == data:
        return
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def write_archive(folder, rows, observed, previous=None, *, backfilled=0):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    buckets = defaultdict(list)
    for row in rows:
        buckets[parse_date(row["date"]).strftime("%Y-%m") + ".json"].append(row)
    months = []
    for path in sorted(buckets, reverse=True):
        records = buckets[path]
        data = encoded_month(records)
        atomic_write(folder / path, data)
        months.append({"file": path, "rows": len(records), "articles": len({article_key(r["url"]) for r in records}),
                       "sha256": sha256(data), "first_published": records[-1]["date"],
                       "last_published": records[0]["date"]})
    manifest = {
        "schema_version": SCHEMA, "updated": iso(observed), "retention_days": RETENTION_DAYS,
        "max_rows": MAX_ROWS, "rows": len(rows),
        "articles": len({article_key(r["url"]) for r in rows}),
        "first_published": rows[-1]["date"] if rows else None,
        "last_published": rows[0]["date"] if rows else None,
        "backfilled_snapshots": (previous or {}).get("backfilled_snapshots", 0) + backfilled,
        "months": months,
    }
    atomic_write(folder / "index.json", (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode())
    for path in folder.glob("????-??.json"):
        if MONTH_FILE.fullmatch(path.name) and path.name not in buckets:
            path.unlink()
    return manifest


def git_backfill():
    """Recover available real snapshots once, newest bounded range, never demo data."""
    try:
        log = subprocess.check_output(
            ["git", "log", "--format=%H", 
             f"--max-count={MAX_BACKFILL_SNAPSHOTS}", "--", "data.json"],
            text=True,
        ).splitlines()
    except (OSError, subprocess.CalledProcessError):
        print("No Git history available for optional backfill")
        return
    for commit in reversed(log):
        try:
            d = json.loads(subprocess.check_output(["git", "show", f"{commit}:data.json"]))
            if d.get("demo") is False and parse_date(d.get("updated")):
                yield d, True
        except (ValueError, subprocess.CalledProcessError):
            print("Skipping unreadable historical snapshot", commit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=Path("data.json"))
    parser.add_argument("--archive", type=Path, default=Path("history"))
    parser.add_argument("--backfill", action="store_true", help="Revisit bounded Git snapshots")
    args = parser.parse_args()
    current = json.loads(args.snapshot.read_text())
    if current.get("demo") is not False:
        raise SystemExit("Refusing to archive demo data")
    observed = parse_date(current.get("updated"))
    if not observed:
        raise SystemExit("Current snapshot has no valid updated timestamp")
    existing, manifest = read_archive(args.archive)
    if manifest and observed < parse_date(manifest["updated"]):
        raise SystemExit("Current snapshot is older than the retained archive; refusing to overwrite")
    historical = git_backfill() if args.backfill or manifest is None or manifest.get("retention_days") is not None else ()
    backfilled = 0
    def recovered():
        nonlocal backfilled
        for snapshot in historical:
            backfilled += 1
            yield snapshot
    # Archive generation is driven by the current snapshot time, not deployment latency.
    rows = merge_archive(existing, chain(recovered(), [(current, True)]), observed)
    result = write_archive(args.archive, rows, observed, manifest, backfilled=backfilled)
    print(f"Archive: {result['articles']} distinct transfer articles, {result['rows']} rows, "
          f"{len(result['months'])} months; {backfilled} historical snapshots processed")


if __name__ == "__main__":
    main()
