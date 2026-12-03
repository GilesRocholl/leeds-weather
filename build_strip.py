#!/usr/bin/env python3
"""Builds the Leeds 7-day shoot forecast images for gilesrocholl.com.

Fetches the daily forecast from Open-Meteo (free, no key) and writes:
  docs/ticker.svg   wide, slowly scrolling strip for desktop
  docs/cards.svg    static row of 7 cards for phones (swiped sideways)
  docs/forecast.json  the raw figures used
Usage: python3 build_strip.py [--from-json file]   (the flag is for offline testing)
"""
import json, sys, urllib.request
from datetime import datetime, date
from html import escape
from zoneinfo import ZoneInfo

LAT, LON, PLACE = 53.7997, -1.5492, "Leeds"
URL = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
       "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
       "wind_speed_10m_max,wind_gusts_10m_max,sunshine_duration"
       "&wind_speed_unit=mph&timezone=Europe%%2FLondon&forecast_days=7") % (LAT, LON)
TZ = ZoneInfo("Europe/London")

# Drone limits Giles approved (3 Dec 2026)
DRONE_MAX_GUST_MPH = 20
DRONE_MAX_RAIN_PCT = 40

# Site palette
NIGHT2, NIGHT3, INK, MIST, LINE = "#121a29", "#1a2436", "#eef1f6", "#9aa6ba", "#2a3345"
AMBER, GOOD, WARN, BLUE = "#f3a640", "#7fd1a8", "#f08a6c", "#6fb3ff"
SANS = "'Avenir Next','Helvetica Neue',Helvetica,Arial,sans-serif"
COND = "'Avenir Next Condensed','Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "Menlo,'SF Mono',Consolas,'DejaVu Sans Mono',monospace"

CLOUD = lambda y=0: f'<path transform="translate(0 {y})" d="M8 19h16a6 6 0 0 0 0-12 8 8 0 0 0-15.2 2.4A4.8 4.8 0 0 0 8 19z" fill="{MIST}"/>'
ICONS = {
 "sun": f'<circle cx="16" cy="16" r="6" fill="{AMBER}"/><path d="M16 3v3M16 26v3M3 16h3M26 16h3M6.8 6.8l2.1 2.1M23.1 23.1l2.1 2.1M6.8 25.2l2.1-2.1M23.1 8.9l2.1-2.1" stroke="{AMBER}" stroke-width="2" stroke-linecap="round" fill="none"/>',
 "part": f'<circle cx="12" cy="12" r="5" fill="{AMBER}"/><path d="M12 3v2M3 12h2M5.6 5.6l1.4 1.4M18.4 5.6L17 7" stroke="{AMBER}" stroke-width="1.8" stroke-linecap="round" fill="none"/><path d="M10 26h14a5 5 0 0 0 0-10 7 7 0 0 0-13.3 2A4 4 0 0 0 10 26z" fill="#c9d1de"/>',
 "cloud": CLOUD(6),
 "fog": CLOUD(-2) + f'<path d="M5 21h22M8 25h17M11 29h12" stroke="{MIST}" stroke-width="2" stroke-linecap="round" fill="none"/>',
 "drizzle": CLOUD() + f'<path d="M11 23v2M17 23v2M23 23v2M14 28v1M20 28v1" stroke="{BLUE}" stroke-width="2" stroke-linecap="round" fill="none"/>',
 "rain": CLOUD() + f'<path d="M11 22l-2 6M17 22l-2 6M23 22l-2 6" stroke="{BLUE}" stroke-width="2" stroke-linecap="round" fill="none"/>',
 "snow": CLOUD() + f'<g fill="{INK}"><circle cx="11" cy="24" r="1.6"/><circle cx="17" cy="27" r="1.6"/><circle cx="23" cy="24" r="1.6"/></g>',
 "storm": CLOUD() + f'<path d="M17 19l-4 7h4l-2 5 6-8h-4l2-4z" fill="{AMBER}"/>',
}

def kind(c):
    if c in (0, 1): return "sun", "Sunny"
    if c == 2: return "part", "Sunny spells"
    if c == 3: return "cloud", "Cloudy"
    if c in (45, 48): return "fog", "Mist and fog"
    if 51 <= c <= 57: return "drizzle", "Drizzle"
    if 61 <= c <= 67 or 80 <= c <= 82: return "rain", "Rain" if c not in (65, 82) else "Heavy rain"
    if 71 <= c <= 77 or c in (85, 86): return "snow", "Snow"
    if c >= 95: return "storm", "Thunder"
    return "cloud", "Cloudy"

def days(d, today):
    out = []
    g = d["daily"]
    for i, t in enumerate(g["time"]):
        dt = date.fromisoformat(t)
        ic, txt = kind(int(g["weather_code"][i] or 0))
        rain = int(round(g["precipitation_probability_max"][i] or 0))
        gust = round(g["wind_gusts_10m_max"][i] or 0)
        out.append(dict(
            name="Today" if dt == today else dt.strftime("%a"),
            date=f"{dt.day} {dt.strftime('%b')}", icon=ic, text=txt,
            hi=round(g["temperature_2m_max"][i]), lo=round(g["temperature_2m_min"][i]),
            rain=rain, wind=round(g["wind_speed_10m_max"][i] or 0), gust=gust,
            sun=(g["sunshine_duration"][i] or 0) / 3600,
            drone=gust < DRONE_MAX_GUST_MPH and rain < DRONE_MAX_RAIN_PCT))
    return out

def t(x, y, s, size, fill, fam=SANS, weight=400, extra=""):
    return f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" fill="{fill}" {extra}>{escape(str(s))}</text>'

def flag(x, y, ok):
    c = GOOD if ok else WARN
    return (f'<rect x="{x}" y="{y}" width="74" height="22" rx="2" fill="none" stroke="{c}"/>'
            + t(x + 37, y + 15, "DRONE " + ("✓" if ok else "✕"), 11, c, MONO, 500, 'text-anchor="middle" letter-spacing="1"'))

CELL_W, H = 470, 72
def ticker_cell(x, d):
    s = [f'<g transform="translate({x} 0)">',
         f'<g transform="translate(26 21)">{ICONS[d["icon"]]}</g>',
         t(70, 32, f'{d["name"]} {d["date"]}'.upper(), 12.5, INK, MONO, 500, 'letter-spacing="1.2"'),
         t(70, 50, d["text"], 13, MIST),
         t(196, 44, f'{d["hi"]}°', 22, INK, COND, 700),
         t(232, 44, f'/ {d["lo"]}°', 15, MIST, COND, 500),
         t(282, 32, "Rain", 11.5, MIST, MONO), t(320, 32, f'{d["rain"]}%', 11.5, INK, MONO, 500),
         t(282, 50, "Wind", 11.5, MIST, MONO), t(320, 50, f'{d["wind"]} mph', 11.5, INK, MONO, 500),
         t(375, 32, "Sun", 11.5, MIST, MONO), t(406, 32, f'{d["sun"]:.1f} h', 11.5, INK, MONO, 500),
         t(375, 50, "Gusts", 11.5, MIST, MONO), t(420, 50, f'{d["gust"]}', 11.5, INK, MONO, 500),
         '</g>']
    return "".join(s)

def ticker(ds, updated):
    # one loop = 7 day cells + a flag column folded into each cell + an "updated" cell
    cells, x = [], 0
    for d in ds:
        cells.append(ticker_cell(x, d))
        cells.append(flag(x + CELL_W - 2, 25, d["drone"]))
        x += CELL_W + 90
        cells.append(f'<line x1="{x - 1}" y1="12" x2="{x - 1}" y2="{H - 12}" stroke="{LINE}"/>')
    cells.append(t(x + 26, 32, "UPDATED " + updated.upper(), 11.5, MIST, MONO, 500, 'letter-spacing="1.2"'))
    cells.append(t(x + 26, 50, "Forecast data: Open-Meteo.com (CC BY 4.0)", 11.5, MIST, MONO))
    x += 360
    cells.append(f'<line x1="{x - 1}" y1="12" x2="{x - 1}" y2="{H - 12}" stroke="{LINE}"/>')
    loop = x
    body = "".join(cells)
    W = 2600  # wider than any likely screen; the page crops it
    copies = "".join(f'<g transform="translate({k * loop} 0)">{body}</g>' for k in range(1 + -(-W // loop)))
    secs = round(loop / 32)  # about 32 px a second
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<title>{PLACE} 7-day shoot forecast</title>
<style>.track{{animation:run {secs}s linear infinite}}@keyframes run{{from{{transform:translateX(0)}}to{{transform:translateX(-{loop}px)}}}}@media (prefers-reduced-motion:reduce){{.track{{animation:none}}}}</style>
<rect width="{W}" height="{H}" fill="{NIGHT2}"/><g class="track">{copies}</g></svg>'''

CW, CH = 172, 168
def cards(ds, updated):
    out = []
    for i, d in enumerate(ds):
        x = i * CW
        out += [f'<g transform="translate({x} 0)">',
                f'<line x1="{CW - 0.5}" y1="12" x2="{CW - 0.5}" y2="{CH - 12}" stroke="{LINE}"/>',
                f'<g transform="translate(16 14)">{ICONS[d["icon"]]}</g>',
                t(16, 66, f'{d["name"]} {d["date"]}'.upper(), 12, INK, MONO, 500, 'letter-spacing="1"'),
                t(16, 83, d["text"], 12.5, MIST),
                t(16, 110, f'{d["hi"]}°', 21, INK, COND, 700), t(46, 110, f'/ {d["lo"]}°', 14, MIST, COND, 500),
                t(16, 129, "Rain", 11, MIST, MONO), t(52, 129, f'{d["rain"]}%', 11, INK, MONO, 500),
                t(92, 129, "Sun", 11, MIST, MONO), t(120, 129, f'{d["sun"]:.1f}h', 11, INK, MONO, 500),
                t(16, 145, "Wind", 11, MIST, MONO), t(52, 145, f'{d["wind"]}mph', 11, INK, MONO, 500),
                t(92, 145, "Gust", 11, MIST, MONO), t(128, 145, f'{d["gust"]}', 11, INK, MONO, 500),
                '</g>']
        out.append(flag(x + 90, 22, d["drone"]))
    W = 7 * CW
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{CH + 22}" viewBox="0 0 {W} {CH + 22}">
<title>{PLACE} 7-day shoot forecast</title><rect width="{W}" height="{CH + 22}" fill="{NIGHT2}"/>{"".join(out)}
{t(16, CH + 10, "Updated " + updated + " · Forecast data: Open-Meteo.com (CC BY 4.0)", 10.5, MIST, MONO)}</svg>'''

def main():
    if "--from-json" in sys.argv:
        data = json.load(open(sys.argv[sys.argv.index("--from-json") + 1]))
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "leeds-weather-strip/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    now = datetime.now(TZ)
    today = date.fromisoformat(data["daily"]["time"][0]) if "--from-json" in sys.argv else now.date()
    updated = now.strftime("%a %-d %b %H:%M")
    ds = days(data, today)
    open("docs/ticker.svg", "w").write(ticker(ds, updated))
    open("docs/cards.svg", "w").write(cards(ds, updated))
    json.dump({"updated": now.isoformat(), "place": PLACE, "days": ds}, open("docs/forecast.json", "w"), indent=1)
    print("Built", len(ds), "days, updated", updated)

if __name__ == "__main__":
    main()
