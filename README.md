# Google Map Scraper Desktop

Desktop app for Google Maps lead scraping with:
- Built-in US city list generator
- Keyword + city/state task runner
- Pause/Resume/Stop controls
- First-time license activation gate
- Local progress recovery (resume after interruption)

## Download

### Option A: Download source code (available now)
1. Open repository: `https://github.com/snow368/google-map-scraper-desktop`
2. Click `Code` -> `Download ZIP`
3. Unzip and follow the setup steps below

### Option B: Download release package (recommended for non-technical users)
1. Open releases page: `https://github.com/snow368/google-map-scraper-desktop/releases/latest`
2. Download the latest attached package

## Quick Start (Windows)

1. Install Python 3.12+  
   https://www.python.org/downloads/windows/
2. Install Google Chrome  
   https://www.google.com/chrome/
3. Run:
   - `setup.bat`
   - `run_app.bat`

Detailed CN instructions: see `README_安装说明.md`.

## What Users Need To Do

1. Launch app
2. First run: enter activation key
3. Generate city file (state code, e.g. `WA`)
4. Input keyword (e.g. `Tattoo Shops`)
5. Start scraping and monitor logs/progress

## Notes

- The app connects to Chrome via CDP on port `9222`.
- Progress is stored locally for resumable runs.
- License is verified on first activation, then cached locally.

