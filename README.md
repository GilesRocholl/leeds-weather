# Leeds 7-day shoot forecast

Builds the weather strip shown under the homepage hero on www.gilesrocholl.com.

Every 3 hours a GitHub Action runs `build_strip.py`, which fetches the Leeds daily forecast from
[Open-Meteo](https://open-meteo.com/) (free, CC BY 4.0) and writes `docs/ticker.svg` (desktop,
scrolling) and `docs/cards.svg` (phones). GitHub Pages serves the `docs` folder, and the SmugMug
homepage shows the two images.

"Drone ✓" means gusts under 20 mph and rain chance under 40% (limits set in `build_strip.py`).
To refresh now: Actions tab → Update Leeds forecast strip → Run workflow.
