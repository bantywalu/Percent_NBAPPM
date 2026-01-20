# NBA PPM Scoreboard

Interactive Streamlit app that shows live NBA games and upcoming games over the next 48 hours.

## Data Source
Uses the official NBA scoreboard feed hosted on the NBA CDN:
`https://cdn.nba.com/static/json/liveData/scoreboard/scoreboard_YYYYMMDD.json`.

## Requirements
- Python 3.10+

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Open in VS Code (optional)
```bash
code .
```
If VS Code shows "You have not yet opened a folder", choose **Open Folder** and select the repo root so the terminal runs inside the project.

## Run
```bash
streamlit run NBA_PPM.py
```

The app refreshes automatically based on the sidebar refresh interval slider.

## Troubleshooting
**Error:** `ModuleNotFoundError: No module named 'streamlit'`  
**Fix:** Make sure your virtual environment is active and re-run:
```bash
pip install -r requirements.txt
```

**Note:** This app does not use `nba_api` or `pandas`. If you had previous code that imported those, remove those imports and use the provided `NBA_PPM.py` instead.

## Repo Structure
```
.
├── NBA_PPM.py
├── README.md
├── requirements.txt
└── .gitignore
```

## Push to GitHub
```bash
git init
git add .
git commit -m "Initial NBA PPM scoreboard app"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

## Notes
This app only surfaces live scores and schedules—no betting odds or sportsbook lines are included.
