"""Render compact, self-contained SVG cards; no private credentials are rendered."""
from pathlib import Path
from html import escape
import re
import hashlib
from urllib.parse import urlsplit
from datetime import datetime, timezone

BLUE = "#ff4545"
MUTED = "#ababab"
WHITE = "#ffffff"

def txt(x, y, value, size=13, color=WHITE, weight=400, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" {extra}>{escape(str(value))}</text>'

def rect(x, y, w, h, color, radius=4):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'

def svg(path, height, body):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" viewBox="0 0 760 {height}"><rect x=".5" y=".5" width="759" height="{height-1}" rx="10" fill="#000000" stroke="#492020"/><g font-family="Arial, Helvetica, sans-serif">{body}</g></svg>'
    Path(path).write_text(source, encoding="utf-8")
    return source

def compact_svg(path, body):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" width="370" height="116" viewBox="0 0 370 116"><rect x=".5" y=".5" width="369" height="115" rx="8" fill="#000000" stroke="#492020"/><path d="M10 1h64" stroke="#ef2020" stroke-width="2"/><g font-family="Arial, Helvetica, sans-serif">{body}</g></svg>'
    Path(path).write_text(source, encoding="utf-8")

def compact_waka(data):
    total = data.get("human_readable_total") or "Unavailable"
    average = data.get("human_readable_daily_average") or "Unavailable"
    body = txt(16, 24, "CODING / WAKATIME", 10, BLUE, 700, 'letter-spacing="1"')
    body += txt(354, 24, "LAST 7 DAYS", 10, MUTED, 600, 'text-anchor="end"')
    body += txt(16, 65, total, 25 if len(total)<12 else 17, WHITE, 700)
    body += txt(16, 85, "Total coding time", 12, MUTED)
    body += txt(354, 65, average, 18 if len(average)<12 else 14, WHITE, 600, 'text-anchor="end"')
    body += txt(354, 85, "Daily average", 11, MUTED, 400, 'text-anchor="end"')
    compact_svg("assets/wakatime-compact.svg", body)

def compact_spotify_body(track, played_at=None, now_playing=False):
    def short(value, limit):
        value = str(value or "")
        return value if len(value) <= limit else value[:limit-1] + "…"
    name = short(track.get("name") or "Unknown track", 28)
    artists = short(", ".join(a.get("name","") for a in track.get("artists", [])), 38)
    body = txt(16,24,"SOUNDTRACK / SPOTIFY",10,BLUE,700,'letter-spacing="1"')
    body += txt(354,24,"PLAYING AT CHECK" if now_playing else "LAST PLAYED",10,"#1ed760" if now_playing else MUTED,600,'text-anchor="end"')
    body += '<circle cx="42" cy="68" r="22" fill="#260b0b" stroke="#ef2020"/><circle cx="42" cy="68" r="15" fill="none" stroke="#492020"/><circle cx="42" cy="68" r="6" fill="#ff4545"/><circle cx="42" cy="68" r="2" fill="#000000"/>'
    body += txt(77,61,name,17,WHITE,700)
    body += txt(77,80,artists,12,MUTED)
    if played_at:
        body += txt(354,102,str(played_at)[:16].replace("T"," ")+" UTC",9,MUTED,400,'text-anchor="end"')
    return body

def waka_card(data):
    compact_waka(data)
    langs = data.get("languages") or []
    top = langs[:5]
    height = 145 + max(len(top), 1)*30 + 16
    body = rect(20, 20, 4, 15, BLUE)
    body += txt(34, 32, "WAKATIME", 12, BLUE, 700, 'letter-spacing="1.4"')
    body += txt(738, 32, "LAST 7 DAYS", 11, MUTED, 700, 'text-anchor="end"')
    body += txt(24, 62, "TOTAL CODING TIME", 11, MUTED, 700)
    body += txt(24, 92, data.get("human_readable_total") or "Unavailable", 27, WHITE, 700)
    body += txt(380, 62, "DAILY AVERAGE", 11, MUTED, 700)
    body += txt(380, 92, data.get("human_readable_daily_average") or "Unavailable", 24, WHITE, 700)
    body += rect(24, 112, 712, 1, "#492020", 0)
    body += txt(24, 134, "LANGUAGE BREAKDOWN", 11, MUTED, 700)
    if not top:
        body += txt(24, 162, "No coding activity recorded during this period.", 14, WHITE)
    else:
        for i, lang in enumerate(top):
            y = 153 + 30*i
            pct = min(100, max(0, float(lang.get("percent", 0))))
            body += txt(24, y+12, str(lang.get("name", ""))[:23], 13)
            body += rect(228, y+1, 320, 12, "#252020", 6)
            body += rect(228, y+1, round(320*pct/100, 1), 12, BLUE, 6)
            body += txt(735, y+12, f'{lang.get("text", "")}  ·  {pct:.1f}%', 12, MUTED, 400, 'text-anchor="end"')
    svg("assets/wakatime.svg", height, body)

def spotify_card(track=None, played_at=None, now_playing=False):
    label = 'NOW PLAYING' if now_playing else 'LAST PLAYED'
    status_color = '#1ed760' if now_playing else MUTED
    cover = ''
    for image in (track or {}).get('album', {}).get('images', []):
        candidate = image.get('url', '')
        if re.fullmatch(r'https://i\.scdn\.co/image/[A-Za-z0-9]+', candidate):
            cover = candidate
            if image.get('width', 640) <= 300:
                break
    body = rect(20, 20, 110, 110, "#260b0b", 8)
    body += '<circle cx="75" cy="75" r="37" fill="#000000" stroke="#5a2525"/><circle cx="75" cy="75" r="27" fill="none" stroke="#421919"/><circle cx="75" cy="75" r="18" fill="none" stroke="#421919"/><circle cx="75" cy="75" r="8" fill="#ff4545"/><circle cx="75" cy="75" r="2.5" fill="#000000"/>'
    body += '<circle cx="155" cy="29" r="9" fill="#1ed760"/><g stroke="#000000" fill="none" stroke-linecap="round"><path d="M149 27q6-2 12 1" stroke-width="1.5"/><path d="M150 30q5-1.5 10 1" stroke-width="1.2"/><path d="M151 33q4-1 8 0" stroke-width="1"/></g>'
    body += txt(170, 33, "Spotify", 14, "#1ed760", 700)
    if now_playing:
        for i, height in enumerate((10, 22, 15, 30, 13)):
            body += f'<rect x="{45+i*12}" y="{100-height/2}" width="5" height="{height}" rx="2" fill="#ff4545"><animate attributeName="opacity" values=".35;1;.35" dur="{0.7+i*.13}s" repeatCount="indefinite"/></rect>'
    body += txt(736, 33, label, 11, status_color, 700, 'text-anchor="end"')
    if track:
        name = str(track.get("name") or "Unknown track")
        artists = ", ".join(a["name"] for a in track.get("artists", []))
        album = str(track.get("album", {}).get("name") or "")
        def short(s, n):
            return s if len(s) <= n else s[:n-1] + "…"
        body += txt(150, 68, short(name, 43), 21, WHITE, 700)
        body += txt(150, 92, short(artists, 68), 14, "#b8b8b8")
        body += txt(150, 114, short(album, 78), 12, MUTED)
        body += txt(150, 135, "LISTEN ON SPOTIFY", 10, BLUE, 700)
        if played_at:
            stamp = ("Checked " if now_playing else "") + str(played_at)[:16].replace("T", " ") + " UTC"
            body += txt(736, 135, stamp, 10, MUTED, 400, 'text-anchor="end"')
        url = track.get("external_urls", {}).get("spotify", "")
        if re.fullmatch(r"https://open\.spotify\.com/track/[A-Za-z0-9]+", url):
            readme = Path("README.md")
            source = readme.read_text(encoding="utf-8")
            alt = escape(f"Spotify: {name} — {artists}", quote=True)
            compact = compact_spotify_body(track, played_at, now_playing)
            version = hashlib.sha256(("black-red-v1"+compact).encode("utf-8")).hexdigest()[:16]
            image_url = "./assets/spotify-" + version + ".svg"
            compact_svg(image_url, compact)
            previous = re.search(r'\.\/assets\/spotify-[a-f0-9]{16}\.svg', source)
            previous_path = Path(previous.group(0)).name if previous else ""
            replacement = f'<a href="{url}"><img src="{image_url}" width="49%" alt="{alt}"/></a>'
            source = re.sub(r'<!-- spotify-card:start -->.*?<!-- spotify-card:end -->', lambda m: '<!-- spotify-card:start -->\n'+replacement+'\n<!-- spotify-card:end -->', source, flags=re.S)
            readme.write_text(source, encoding="utf-8")
            # Keep current and previous assets for clients with an older cached README.
            for old in Path("assets").glob("spotify-*.svg"):
                if re.fullmatch(r"spotify-[a-f0-9]{16}\.svg", old.name) and old.name not in (Path(image_url).name, previous_path):
                    old.unlink()
    else:
        body += txt(150, 72, "Connect your Spotify account", 21, WHITE, 700)
        body += txt(150, 97, "Last played track will appear after authorization.", 14, MUTED)
        body += txt(150, 123, "OAUTH CONNECTION REQUIRED", 10, BLUE, 700)
    svg("assets/spotify.svg", 150, body)
