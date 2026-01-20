import requests
from datetime import datetime, timedelta

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"

def fetch(date_yyyymmdd):
    r = requests.get(BASE, params={"dates": date_yyyymmdd}, timeout=10)
    r.raise_for_status()
    return r.json()

def parse(data, date):
    games = []
    for event in data.get("events", []):
        comp = event["competitions"][0]
        status = comp["status"]["type"]

        competitors = comp["competitors"]
        home = next(c for c in competitors if c["homeAway"] == "home")
        away = next(c for c in competitors if c["homeAway"] == "away")

        games.append({
            "date": date,
            "state": status.get("state"),  # pre / in / post
            "detail": status.get("shortDetail") or status.get("detail"),
            "away": away["team"]["displayName"],
            "home": home["team"]["displayName"],
            "away_score": away.get("score"),
            "home_score": home.get("score"),
            "name": event.get("name"),
        })
    return games

def main():
    today_local = datetime.now().date()

    all_games = []
    for offset in range(0, 3):  # today + next 2 days
        d = today_local + timedelta(days=offset)
        d_str = d.strftime("%Y%m%d")

        data = fetch(d_str)
        all_games.extend(parse(data, d_str))

    live = [g for g in all_games if g["state"] == "in"]
    upcoming = [g for g in all_games if g["state"] == "pre"]

    print(f"Total games checked: {len(all_games)}")
    print(f"Live: {len(live)} | Upcoming (next 2 days): {len(upcoming)}\n")

    print("=== LIVE GAMES ===")
    if not live:
        print("None right now.")
    else:
        for g in live:
            print(f"[{g['date']}] {g['away']} {g['away_score']} @ {g['home']} {g['home_score']} — {g['detail']}")

    print("\n=== UPCOMING GAMES ===")
    if not upcoming:
        print("No upcoming games found.")
    else:
        for g in upcoming:
            print(f"[{g['date']}] {g['name']} — {g['detail']}")

if __name__ == "__main__":
    main()
