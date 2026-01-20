import streamlit as st
import pandas as pd
from nba_api.live.nba.endpoints import scoreboard
from nba_api.stats.endpoints import scoreboardv2
from nba_api.stats.endpoints import leaguegamefinder
from nba_api.stats.endpoints import boxscoresummaryv2
from nba_api.stats.static import teams
from datetime import datetime, timedelta
import time
import re

# --- CONFIGURATION ---
st.set_page_config(layout="wide", page_title="NBA Live Matrix")
st.title("🏀 NBA Live Data Matrix")

# --- SESSION STATE ---
if 'ppm_history' not in st.session_state:
    st.session_state['ppm_history'] = {} 

# --- DATA FUNCTIONS ---

@st.cache_data
def get_team_lookup():
    nba_teams = teams.get_teams()
    return {team['id']: team['full_name'] for team in nba_teams}

def parse_game_time(status_text):
    status = status_text.upper()
    if "FINAL" in status: return 4, 12.0
    if "HALF" in status: return 2, 12.0
    if "START" in status or "PPD" in status: return 0, 0.0
    
    if "END" in status:
        q_match = re.search(r'Q(\d)', status)
        if q_match: return int(q_match.group(1)), 12.0

    q_match = re.search(r'Q(\d)', status)
    if not q_match: return 0, 0.0
    current_q = int(q_match.group(1))

    try:
        time_part = status.split(' ')[-1]
        if ':' in time_part:
            parts = time_part.split(':')
            mins = int(parts[0]) if parts[0] else 0
            secs = float(parts[1])
        else:
            mins = 0; secs = 0
            
        time_remaining = mins + (secs / 60.0)
        time_played = 12.0 - time_remaining
        return current_q, time_played
    except:
        return current_q, 0.0

def get_live_data():
    try:
        board = scoreboard.ScoreBoard()
        return board.games.get_dict()
    except: return []

def get_tomorrow_schedule():
    try:
        tomorrow = datetime.now() + timedelta(days=1)
        date_str = tomorrow.strftime('%Y-%m-%d')
        board = scoreboardv2.ScoreboardV2(game_date=date_str)
        games_df = board.game_header.get_data_frame()
        return games_df
    except: return pd.DataFrame()

@st.cache_data(ttl=600) 
def get_real_quarter_avgs(team_id):
    try:
        gamefinder = leaguegamefinder.LeagueGameFinder(team_id_nullable=team_id)
        games_df = gamefinder.get_data_frames()[0]
        finished_games = games_df[games_df['WL'].notna()]
        last_2_games = finished_games.sort_values('GAME_DATE', ascending=False).head(2)
        
        simple_total = last_2_games['PTS'].mean() if not last_2_games.empty else 0
        simple_q = simple_total / 4

        q1_t, q2_t, q3_t, q4_t, final_t = 0, 0, 0, 0, 0
        count = 0
        for game_id in last_2_games['GAME_ID']:
            try:
                summary = boxscoresummaryv2.BoxScoreSummaryV2(game_id=game_id)
                line_score = summary.line_score.get_data_frame()
                team_line = line_score[line_score['TEAM_ID'] == team_id]
                if not team_line.empty:
                    q1_t += team_line['PTS_QTR1'].values[0]
                    q2_t += team_line['PTS_QTR2'].values[0]
                    q3_t += team_line['PTS_QTR3'].values[0]
                    q4_t += team_line['PTS_QTR4'].values[0]
                    final_t += team_line['PTS'].values[0]
                    count += 1
                time.sleep(0.6) 
            except: continue
        if count > 0: return q1_t/count, q2_t/count, q3_t/count, q4_t/count, final_t/count
        else: return simple_q, simple_q, simple_q, simple_q, simple_total
    except: return 0,0,0,0,0

def safe_get_period_score(periods_list, period_index):
    try: return periods_list[period_index]['score']
    except IndexError: return 0

def calc_q_ppm(score, quarter_idx, current_q, current_q_mins):
    if score == 0: return 0.0
    if quarter_idx < current_q: return score / 12.0
    if quarter_idx == current_q and current_q_mins > 0.1: return score / current_q_mins
    return 0.0

def calc_projection(current_score, ppm, mins_remaining):
    if ppm <= 0: return current_score
    added_points = ppm * mins_remaining
    return current_score + added_points

def format_ppm_trend(team_id, current_ppm):
    if team_id not in st.session_state['ppm_history']:
        st.session_state['ppm_history'][team_id] = []
    history = st.session_state['ppm_history'][team_id]
    
    if len(history) > 0: avg_prev = sum(history) / len(history)
    else: avg_prev = current_ppm

    if current_ppm > (avg_prev + 0.01): indicator = "🟢"
    elif current_ppm < (avg_prev - 0.01): indicator = "🔻"
    else: indicator = ""
        
    history.append(current_ppm)
    if len(history) > 2: history.pop(0)
    st.session_state['ppm_history'][team_id] = history
    return f"{current_ppm:.2f} {indicator}"

# --- SIDEBAR ---
if st.sidebar.button('Refresh Now'): st.rerun()
auto_refresh = st.sidebar.checkbox('Auto-Refresh (30s)', value=True)
team_map = get_team_lookup()

# --- MAIN DATA FETCH ---
all_today_games = get_live_data()
live_games = [g for g in all_today_games if g['gameStatus'] == 2] 
today_future = [g for g in all_today_games if g['gameStatus'] == 1]
tomorrow_df = get_tomorrow_schedule()

# ==========================================
# SECTION 1: LIVE ACTION
# ==========================================
st.subheader("🔴 Live Action")

with st.expander(f"Show {len(live_games)} Live Games", expanded=True):
    if not live_games:
        st.info("No games are currently live.")
    else:
        for game in live_games:
            home = game['homeTeam']
            away = game['awayTeam']
            clock = game['gameStatusText']
            
            # --- PARSE TIME ---
            current_q, current_q_mins = parse_game_time(clock)
            q_mins_remaining = 12.0 - current_q_mins
            total_mins_played = ((current_q - 1) * 12.0) + current_q_mins
            total_mins_remaining = 48.0 - total_mins_played

            with st.container():
                st.write(f"### {away['teamCity']} {away['teamName']} @ {home['teamCity']} {home['teamName']}")
                st.caption(f"Status: {clock}")
                
                with st.expander(f"📊 Stats Matrix", expanded=True):
                    h_scores = [safe_get_period_score(home['periods'], i) for i in range(4)]
                    a_scores = [safe_get_period_score(away['periods'], i) for i in range(4)]
                    
                    h_hist = get_real_quarter_avgs(home['teamId'])
                    a_hist = get_real_quarter_avgs(away['teamId'])
                    
                    if total_mins_played > 0.5:
                        h_game_ppm = home['score'] / total_mins_played
                        a_game_ppm = away['score'] / total_mins_played
                    else:
                        h_game_ppm = 0; a_game_ppm = 0
                    
                    # --- PREP MATRIX DATA ---
                    ppm_display = []
                    blended_q_display = [] 
                    for i in range(4):
                        q_num = i + 1
                        # 1. Past
                        if q_num < current_q:
                            h_ppm = calc_q_ppm(h_scores[i], q_num, current_q, current_q_mins)
                            a_ppm = calc_q_ppm(a_scores[i], q_num, current_q, current_q_mins)
                            ppm_display.append(f"{a_ppm:.1f} | {h_ppm:.1f}")
                            blended_q_display.append(f"{a_scores[i]} | {h_scores[i]}")
                        # 2. Live
                        elif q_num == current_q:
                            h_ppm = calc_q_ppm(h_scores[i], q_num, current_q, current_q_mins)
                            a_ppm = calc_q_ppm(a_scores[i], q_num, current_q, current_q_mins)
                            ppm_display.append(f"{a_ppm:.1f} | {h_ppm:.1f}")
                            
                            h_pace_proj = calc_projection(h_scores[i], h_ppm, q_mins_remaining)
                            a_pace_proj = calc_projection(a_scores[i], a_ppm, q_mins_remaining)
                            
                            if q_mins_remaining < 0.2:
                                h_blend = h_scores[i]; a_blend = a_scores[i]
                            else:
                                h_blend = (h_pace_proj + h_hist[i]) / 2 if h_hist[i] > 0 else h_pace_proj
                                a_blend = (a_pace_proj + a_hist[i]) / 2 if a_hist[i] > 0 else a_pace_proj
                            blended_q_display.append(f"**{int(a_blend)}** | **{int(h_blend)}**")
                        # 3. Future
                        else:
                            ppm_display.append("-")
                            h_future_pace = h_game_ppm * 12
                            a_future_pace = a_game_ppm * 12
                            h_blend = (h_future_pace + h_hist[i]) / 2 if h_hist[i] > 0 else h_future_pace
                            a_blend = (a_future_pace + a_hist[i]) / 2 if a_hist[i] > 0 else a_future_pace
                            blended_q_display.append(f"*{int(a_blend)}* | *{int(h_blend)}*")

                    # --- TOTALS ---
                    h_ppm_fmt = format_ppm_trend(home['teamId'], h_game_ppm)
                    a_ppm_fmt = format_ppm_trend(away['teamId'], a_game_ppm)
                    
                    h_live_proj = calc_projection(home['score'], h_game_ppm, total_mins_remaining)
                    a_live_proj = calc_projection(away['score'], a_game_ppm, total_mins_remaining)
                    total_live_proj = h_live_proj + a_live_proj

                    h_hist_avg = h_hist[4]; a_hist_avg = a_hist[4]
                    h_blend_proj = (h_live_proj + h_hist_avg)/2 if h_hist_avg > 0 else h_live_proj
                    a_blend_proj = (a_live_proj + a_hist_avg)/2 if a_hist_avg > 0 else a_live_proj
                    total_blend_proj = h_blend_proj + a_blend_proj

                    # --- DRAW MATRIX ---
                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[1].markdown("**Q1**"); cols[2].markdown("**Q2**"); cols[3].markdown("**Q3**"); cols[4].markdown("**Q4**"); cols[5].markdown("**TOT**")
                    st.write("---")
                    
                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[0].markdown(f"**{away['teamTricode']} (Live)**"); 
                    for i in range(4): cols[i+1].write(f"{a_scores[i]}")
                    cols[5].write(f"**{away['score']}**")
                    
                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[0].markdown(f"**{home['teamTricode']} (Live)**"); 
                    for i in range(4): cols[i+1].write(f"{h_scores[i]}")
                    cols[5].write(f"**{home['score']}**")
                    st.write("---")
                    
                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[0].info("🔥 **PPM (A|H)**")
                    for i in range(4): cols[i+1].write(f"{ppm_display[i]}")
                    cols[5].info(f"{a_ppm_fmt} | {h_ppm_fmt}")

                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[0].markdown("🔮 **Blend (Q)**")
                    for i in range(4): cols[i+1].write(f"{blended_q_display[i]}")
                    cols[5].markdown(f"**{int(a_blend_proj)}** | **{int(h_blend_proj)}** \n**(T: {int(total_blend_proj)})**")

                    st.write("---")

                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[0].write(f"*{away['teamTricode']} Avg (L2)*")
                    for i in range(4): cols[i+1].write(f"{a_hist[i]:.1f}")
                    cols[5].write(f"{a_hist_avg:.1f}")

                    cols = st.columns([2, 1, 1, 1, 1, 1])
                    cols[0].write(f"*{home['teamTricode']} Avg (L2)*")
                    for i in range(4): cols[i+1].write(f"{h_hist[i]:.1f}")
                    cols[5].write(f"{h_hist_avg:.1f}")
                    st.write("---")

                    st.markdown("### 🎯 Master Projection (Blended Final)")
                    m1, m2, m3 = st.columns(3)
                    m1.metric(label=f"{away['teamTricode']} Final Proj", value=f"{int(a_blend_proj)}", delta=f"Pace: {int(a_live_proj)}")
                    m2.metric(label=f"{home['teamTricode']} Final Proj", value=f"{int(h_blend_proj)}", delta=f"Pace: {int(h_live_proj)}")
                    m3.metric(label="TOTAL Combined Proj", value=f"{int(total_blend_proj)}", delta=f"Live Pace: {int(total_live_proj)}")

                # --- NEW: CALCULATOR SECTION ---
                with st.expander("🧮 Betting Calculator (Pace Check)"):
                    # Auto-fill current total
                    current_combined = away['score'] + home['score']
                    combined_ppm = h_game_ppm + a_game_ppm
                    
                    st.write(f"**Current Total:** {current_combined} | **Time Left:** {total_mins_remaining:.1f} mins")
                    st.write(f"**Current Combined PPM:** {combined_ppm:.2f} pts/min")
                    
                    # User Input
                    target_score = st.number_input(
                        label="Enter Your Bet Target (Total Score):", 
                        value=float(int(total_blend_proj)), # Default to projection
                        step=0.5,
                        key=f"calc_{game['gameId']}"
                    )
                    
                    # Calculations
                    if total_mins_remaining > 0:
                        needed = target_score - current_combined
                        required_ppm = needed / total_mins_remaining
                        diff = combined_ppm - required_ppm
                        
                        c1, c2 = st.columns(2)
                        c1.metric("Points Needed", f"{needed:.1f}")
                        c2.metric("Required PPM", f"{required_ppm:.2f}")
                        
                        st.write("---")
                        if diff >= 0:
                            st.success(f"✅ **SAFE!** Current Pace is {combined_ppm:.2f}, which is faster than the required {required_ppm:.2f}.")
                        else:
                            st.error(f"⚠️ **DANGER!** Current Pace is {combined_ppm:.2f}. You need it to increase to {required_ppm:.2f}.")
                    else:
                        st.write("Game Finished.")

            st.divider()

# ==========================================
# SECTION 2: FUTURE GAMES
# ==========================================
st.subheader("📅 Upcoming Games (Next 24h)")
if today_future:
    st.markdown("##### 🌙 Later Tonight")
    for game in today_future:
        with st.container():
            c1, c2 = st.columns([4, 1])
            c1.write(f"🏀 **{game['awayTeam']['teamCity']} {game['awayTeam']['teamName']}** @ **{game['homeTeam']['teamCity']} {game['homeTeam']['teamName']}**")
            c2.caption(f"🕒 {game['gameStatusText']}")
            st.divider()

if not tomorrow_df.empty:
    st.markdown("##### ☀️ Tomorrow")
    for index, row in tomorrow_df.iterrows():
        try:
            home_name = team_map.get(row['HOME_TEAM_ID'], "Unknown")
            away_name = team_map.get(row['VISITOR_TEAM_ID'], "Unknown")
            time_text = row['GAME_STATUS_TEXT']
            with st.container():
                c1, c2 = st.columns([4, 1])
                c1.write(f"🏀 **{away_name}** @ **{home_name}**")
                c2.caption(f"🕒 {time_text}")
                st.divider()
        except: continue
elif not today_future:
    st.write("No upcoming games found for the next 24 hours.")

if auto_refresh:
    time.sleep(30)
    st.rerun()