# Release v0.1.0

## Added
- Desktop GUI entry app (`app.py`)
- US city list generator module (`city_generator.py`)
- Integrated scraper engine with resumable city/shop progress (`scraper_engine.py`)
- First-time activation gate (`license_client.py`)
- Setup and run scripts for Windows:
  - `setup.bat`
  - `run_app.bat`
- Installation guide:
  - `README_安装说明.md`
  - `README.md`

## Included Workflow
- Generate city list by state
- Run keyword + city/state scraping
- Pause/Resume/Stop task execution
- Save output CSV and live view CSV

## Requirements
- Windows
- Python 3.12+
- Google Chrome
- Playwright Chromium (`python -m playwright install chromium`)

