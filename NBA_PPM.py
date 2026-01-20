import datetime as dt
from zoneinfo import ZoneInfo
from dataclasses import dataclass
from typing import List

import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh

NBA_SCOREBOARD_URL = "https://cdn.nba.com/static/json/liveData/scoreboard/scoreboard_{date}.json"
REQUEST_TIMEOUT = 10


# =========================
# Data Models
# =========================

@dataclass
class TeamScore:
    name: str
    abbreviation: str
    score: int


@dataclass
class Game:
    game_id: str
    start_time_utc: dt.datetime
    status: int
    status_text: str
    clock: str
    period: int
    home: TeamScore
    away: TeamScore

    @property
    def is_live(self) -> bool:
        return self.status == 2

    @property
    def is_final(self) -> bool:
        return self.status == 3


# =========================
# NBA API
# =========================

def fetch_scoreboard(date: dt.date) -> List[Game]:
    url = NBA_SCOREBOARD_URL.format(date=date.strftime("%Y%m%d"))
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.nba.com/",
    }

    response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    payload = response.json()

    games: List[Game] = []

    for game in payload.get("scoreboard", {}).get("games", []):
        start_time = dt.datetime.fromisoformat(
            game["gameTimeUTC"].replace("Z", "+00:00")
        )

        home = game["homeTeam"]
        away = game["awayTeam"]

        # period can be dict or int
        period_raw = game.get("period", 0)
        period = (
            period_raw.get("current", 0)
            if isinstance(period_raw, dict)
            else int(period_raw or 0)
        )

        games.append(
            Game(
                game_id=game["gameId"],
                start_time_utc=start_time,
                status=int(game.get("gameStatus", 1)),
                status_text=game.get("gameStatusText", ""),
                clock=game.get("gameClock", ""),
                period=period,
                home=TeamScore(
                    name=home.get("teamName", ""),
                    abbreviation=home.get("teamTricode", ""),
                    score=int(home.get("score", 0)),
                ),
                away=TeamScore(
                    name=away.get("teamName", ""),
                    abbreviation=away.get("teamTricode", ""),
                    score=int(away.get("score", 0)),
                ),
            )
        )

    return games


def collect_games(now: dt.datetime) -> List[Game]:
    games: List[Game] = []

    # IMPORTANT: include yesterday for late games
    for offset in (-1, 0, 1, 2):
        date = (now + dt.timedelta(days=offset)).date()
        try:
            games.extend(fetch_scoreboard(date))
        except requests.RequestException:
            continue

    return games


# =========================
# UI Helpers
# =========================

def format_tipoff(start_time: dt.datetime) -> str:
    local_time = start_time.astimezone(ZoneInfo("America/New_York"))
    return local_time.strftime("%a %b %d, %I:%M %p ET")


def render_game_card(game: Game) -> None:
    left, right = st.columns([3, 1])

    with left:
        st.markdown(f"**{game.away.name} ({game.away.abbreviation})**")
        st.markdown(f"**{game.home.name} ({game.home.abbreviation})**")

    with right:
        st.markdown(f"### {game.away.score} - {game.home.score}")

    status_line = game.status_text
    if game.is_live and game.clock:
        status_line = f"{game.status_text} · Q{game.period} · {game.clock}"

    st.caption(status_line)


def render_upcoming_game(game: Game) -> None:
    left, right = st.columns([3, 1])

    with left:
        st.markdown(
            f"**{game.away.name} ({game.away.abbreviation})** @ "
            f"**{game.home.name} ({game.home.abbreviation})**"
        )
        st.caption(format_tipoff(game.start_time_utc))

    with right:
        st.markdown(game.status_text or "Scheduled")


# =========================
# Streamlit App
# =========================

st.set_page_config(page_title="NBA PPM Scoreboard", layout="wide")

st.title("NBA PPM Scoreboard")
st.write("Live scores and upcoming games for the next 48 hours.")

refresh_seconds = st.sidebar.slider(
    "Refresh interval (seconds)", 15, 120, 30, 5
)

st_autorefresh(interval=refresh_seconds * 1000, key="scoreboard_refresh")

now = dt.datetime.now(ZoneInfo("America/New_York"))

try:
    games = collect_games(now)
except requests.RequestException as exc:
    st.error("Unable to load scoreboard data.")
    st.exception(exc)
    st.stop()

live_games = [g for g in games if g.is_live]

upcoming_window_end = now + dt.timedelta(hours=48)
upcoming_games = [
    g
    for g in games
    if g.status == 1 and now <= g.start_time_utc <= upcoming_window_end
]
upcoming_games.sort(key=lambda g: g.start_time_utc)


# =========================
# Render
# =========================

st.subheader("Live Games")
if not live_games:
    st.info("No live games right now.")
else:
    for game in live_games:
        with st.container(border=True):
            render_game_card(game)

st.subheader("Upcoming Games (Next 48 Hours)")
if not upcoming_games:
    st.info("No upcoming games in the next 48 hours.")
else:
    for game in upcoming_games:
        with st.container(border=True):
            render_upcoming_game(game)
