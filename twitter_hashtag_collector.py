#!/usr/bin/env python3
"""
Pengumpul posting X/Twitter berdasarkan hashtag.

- Rentang waktu bebas (bulanan/tahunan), dipecah per bulan lalu diurutkan
  dari TERLAMA ke TERBARU.
- Bisa ditandai / disaring: sudah di-like atau belum di-like.

Butuh: pip install requests
Token:  export X_BEARER_TOKEN="..."   (wajib, untuk full-archive search)

Contoh:
  python twitter_hashtag_collector.py --hashtag contoh \
      --start 2024-01-01 --end 2024-12-31 \
      --likes-file like.js --only unliked --out hasil.csv
"""
import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.x.com/2"


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)


def month_windows(start, end):
    """Pecah rentang waktu menjadi potongan per bulan."""
    cur = start
    while cur < end:
        nxt = (cur.replace(day=1) + timedelta(days=32)).replace(day=1)
        yield cur, min(nxt, end)
        cur = nxt


def get(session, url, params):
    """GET dengan penanganan rate limit (429)."""
    while True:
        r = session.get(url, params=params, timeout=30)
        if r.status_code == 429:
            reset = int(r.headers.get("x-rate-limit-reset", time.time() + 60))
            wait = max(reset - time.time(), 1) + 1
            print(f"Kena rate limit, menunggu {wait:.0f} detik...", file=sys.stderr)
            time.sleep(wait)
            continue
        if r.status_code >= 400:
            sys.exit(f"Error {r.status_code}: {r.text}")
        return r.json()


def search_hashtag(session, query, start, end):
    """Ambil semua posting yang cocok, jendela per bulan, dengan paginasi."""
    for s, e in month_windows(start, end):
        print(f"Mengambil {s:%Y-%m-%d} s/d {e:%Y-%m-%d} ...", file=sys.stderr)
        params = {
            "query": query,
            "start_time": iso(s),
            "end_time": iso(e),
            "max_results": 500,
            "tweet.fields": "created_at,author_id",
            "expansions": "author_id",
            "user.fields": "username",
        }
        while True:
            data = get(session, f"{API}/tweets/search/all", params)
            users = {u["id"]: u["username"]
                     for u in data.get("includes", {}).get("users", [])}
            for t in data.get("data", []):
                t["username"] = users.get(t.get("author_id"), "i")
                yield t
            token = data.get("meta", {}).get("next_token")
            if not token:
                break
            params["next_token"] = token


def load_likes_file(path):
    """Baca like.js dari arsip data X (Settings > Download an archive of your data)."""
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    items = json.loads(raw[raw.index("["):])
    return {str(i["like"]["tweetId"]) for i in items}


def fetch_likes_api(user_token):
    """Alternatif: ambil like lewat API (butuh token OAuth 2.0 user, scope like.read)."""
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {user_token}"
    me = get(s, f"{API}/users/me", {})["data"]["id"]
    ids, params = set(), {"max_results": 100}
    while True:
        data = get(s, f"{API}/users/{me}/liked_tweets", params)
        ids.update(t["id"] for t in data.get("data", []))
        token = data.get("meta", {}).get("next_token")
        if not token:
            return ids
        params["pagination_token"] = token


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hashtag", required=True, help="tanpa tanda #")
    p.add_argument("--start", required=True, help="YYYY-MM-DD")
    p.add_argument("--end", required=True, help="YYYY-MM-DD")
    p.add_argument("--likes-file", help="path ke like.js dari arsip data X")
    p.add_argument("--only", choices=["all", "liked", "unliked"], default="all")
    p.add_argument("--include-retweets", action="store_true")
    p.add_argument("--out", default="hasil.csv")
    a = p.parse_args()

    bearer = os.environ.get("X_BEARER_TOKEN")
    if not bearer:
        sys.exit("Set dulu environment variable X_BEARER_TOKEN.")

    start = parse_date(a.start)
    end = min(parse_date(a.end) + timedelta(days=1),
              datetime.now(timezone.utc) - timedelta(seconds=30))

    # Daftar like (opsional)
    liked_ids = None
    if a.likes_file:
        liked_ids = load_likes_file(a.likes_file)
    elif os.environ.get("X_USER_TOKEN"):
        liked_ids = fetch_likes_api(os.environ["X_USER_TOKEN"])
    elif a.only != "all":
        sys.exit("Untuk --only liked/unliked, sertakan --likes-file atau X_USER_TOKEN.")

    query = f"#{a.hashtag.lstrip('#')}"
    if not a.include_retweets:
        query += " -is:retweet"

    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {bearer}"

    seen, rows = set(), []
    for t in search_hashtag(session, query, start, end):
        if t["id"] in seen:
            continue
        seen.add(t["id"])
        liked = (t["id"] in liked_ids) if liked_ids is not None else ""
        if a.only == "liked" and not liked:
            continue
        if a.only == "unliked" and liked:
            continue
        rows.append({
            "created_at": t["created_at"],
            "id": t["id"],
            "username": t["username"],
            "text": t["text"].replace("\n", " "),
            "liked": liked,
            "url": f"https://x.com/{t['username']}/status/{t['id']}",
        })

    rows.sort(key=lambda r: r["created_at"])  # terlama -> terbaru

    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["created_at", "id", "username",
                                          "text", "liked", "url"])
        w.writeheader()
        w.writerows(rows)
    print(f"Selesai: {len(rows)} posting disimpan ke {a.out}")


if __name__ == "__main__":
    main()
