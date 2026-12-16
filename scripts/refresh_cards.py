import os, json, base64, urllib.request, urllib.parse, html
from pathlib import Path

def request(url, headers, data=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers, data=data), timeout=30) as res:
        return json.load(res)

def esc(s):
    return html.escape(str(s))

def card(path, title, lines, color):
    height = 54 + 25 * len(lines)
    rows = ''.join(f'<text x="20" y="{52+i*25}" font-family="monospace" font-size="13" fill="#c9d1d9">{esc(line)}</text>' for i,line in enumerate(lines))
    Path(path).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="{height}" viewBox="0 0 720 {height}"><rect width="720" height="{height}" rx="6" fill="#101419"/><rect x=".5" y=".5" width="719" height="{height-1}" rx="6" fill="none" stroke="#30363d"/><circle cx="20" cy="23" r="5" fill="{color}"/><text x="34" y="28" font-family="monospace" font-size="14" font-weight="bold" fill="{color}">{esc(title)}</text>{rows}</svg>', encoding='utf-8')

key = os.getenv('WAKATIME_API_KEY')
if key:
    try:
        data = request('https://wakatime.com/api/v1/users/current/stats/last_7_days', {'Authorization':'Basic '+base64.b64encode(key.encode()).decode()})['data']
        lines = ['Last 7 days  /  '+data.get('human_readable_total','Unavailable')]
        for lang in data.get('languages',[])[:5]:
            n = round(lang.get('percent',0)/5)
            lines.append(f"{lang['name'][:18]:18} {'█'*n}{'░'*(20-n)}  {lang.get('text','')}")
        card('assets/wakatime.svg','WAKATIME / CODING ACTIVITY',lines,'#ef4444')
    except Exception as e:
        print('WakaTime update failed:', type(e).__name__)
        waka_failed = True
client = os.getenv('SPOTIFY_CLIENT_ID')
secret = os.getenv('SPOTIFY_CLIENT_SECRET')
refresh = os.getenv('SPOTIFY_REFRESH_TOKEN')
if client and secret and refresh:
    try:
        token = request('https://accounts.spotify.com/api/token', {'Authorization':'Basic '+base64.b64encode((client+':'+secret).encode()).decode(),'Content-Type':'application/x-www-form-urlencoded'},urllib.parse.urlencode({'grant_type':'refresh_token','refresh_token':refresh}).encode())['access_token']
        items = request('https://api.spotify.com/v1/me/player/recently-played?limit=1', {'Authorization':'Bearer '+token})['items']
        if items:
            track = items[0]['track']
            card('assets/spotify.svg','SPOTIFY / LAST PLAYED',[track['name'][:80], ', '.join(a['name'] for a in track['artists'])[:80]],'#1ed760')
    except Exception as e:
        print('Spotify update failed:', type(e).__name__)
        spotify_failed = True
if globals().get('waka_failed') or globals().get('spotify_failed'):
    raise SystemExit(1)
