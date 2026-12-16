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

key = os.getenv('WAKATIME_API_KEY', '').strip()
if key:
    try:
        data = request('https://api.wakatime.com/api/v1/users/current/stats/last_7_days', {'Authorization':'Bearer '+key})['data']
        lines = ['Last 7 days  /  '+data.get('human_readable_total','Unavailable')]
        for lang in data.get('languages',[])[:5]:
            n = round(lang.get('percent',0)/5)
            lines.append(f"{lang['name'][:18]:18} {'█'*n}{'░'*(20-n)}  {lang.get('text','')}")
        card('assets/wakatime.svg','WAKATIME / CODING ACTIVITY',lines,'#58a6ff')
    except Exception as e:
        print('WakaTime update failed:', type(e).__name__, getattr(e, 'code', ''))
        if getattr(e, 'code', None) == 401:
            print('::error title=WakaTime authorization::Replace WAKATIME_API_KEY with a personal OAuth access token from https://wakatime.com/oauth (not the IDE API key).')
        elif getattr(e, 'code', None) == 403:
            print('::error title=WakaTime permissions::The OAuth token needs read_stats access.')
        waka_failed = True
else:
    print('::notice::WakaTime skipped: WAKATIME_API_KEY is not configured.')
client = os.getenv('SPOTIFY_CLIENT_ID')
secret = os.getenv('SPOTIFY_CLIENT_SECRET')
refresh = os.getenv('SPOTIFY_REFRESH_TOKEN')
if client and secret and refresh:
    try:
        token = request('https://accounts.spotify.com/api/token', {'Authorization':'Basic '+base64.b64encode((client+':'+secret).encode()).decode(),'Content-Type':'application/x-www-form-urlencoded'},urllib.parse.urlencode({'grant_type':'refresh_token','refresh_token':refresh}).encode())['access_token']
        items = request('https://api.spotify.com/v1/me/player/recently-played?limit=1', {'Authorization':'Bearer '+token})['items']
        if items:
            track = items[0]['track']
            card('assets/spotify.svg','SPOTIFY / LAST PLAYED',[track['name'][:80], ', '.join(a['name'] for a in track['artists'])[:80]],'#58a6ff')
    except Exception as e:
        print('Spotify update failed:', type(e).__name__, getattr(e, 'code', ''))
        spotify_failed = True

else:
    print('::notice::Spotify skipped: client ID, client secret or refresh token is missing.')

# Render the portrait and real public GitHub contribution data.
def render_portrait():
    from PIL import Image, ImageOps
    from io import BytesIO
    import re
    with urllib.request.urlopen('https://avatars.githubusercontent.com/u/128924389?v=4&s=256', timeout=25) as res:
        img = Image.open(BytesIO(res.read())).convert('L')
    img = ImageOps.autocontrast(ImageOps.fit(img, (47, 42)))
    palette = ['#0b1422','#102746','#174473','#2465a3','#388ad0','#69b4ff','#b3d8ff']
    pixels = []
    for y in range(42):
        for x in range(47):
            shade = palette[min(6, img.getpixel((x,y))*7//256)]
            pixels.append(f'<rect x="{12+x*4}" y="{12+y*4}" width="3.8" height="3.8" fill="{shade}"/>')
    path = Path('assets/header.svg')
    source = path.read_text(encoding='utf-8')
    source = re.sub(r'<!-- PORTRAIT_START -->.*?<!-- PORTRAIT_END -->', '<!-- PORTRAIT_START -->'+''.join(pixels)+'<!-- PORTRAIT_END -->', source, flags=re.S)
    path.write_text(source, encoding='utf-8')

def github_card():
    from datetime import datetime, timezone, timedelta
    token = os.environ.get('PROFILE_GITHUB_TOKEN')
    if not token:
        return
    now = datetime.now(timezone.utc)
    query = """query($login:String!, $from:DateTime!, $to:DateTime!){ user(login:$login){ repositories(privacy:PUBLIC,ownerAffiliations:OWNER){totalCount} followers{totalCount} contributionsCollection(from:$from,to:$to){totalCommitContributions totalPullRequestContributions totalIssueContributions totalPullRequestReviewContributions contributionCalendar{totalContributions weeks{contributionDays{weekday date contributionCount contributionLevel}}}}}}"""
    payload = json.dumps({'query':query,'variables':{'login':'Jose-Familia','from':(now-timedelta(days=364)).isoformat(),'to':now.isoformat()}}).encode()
    result = request('https://api.github.com/graphql', {'Authorization':'Bearer '+token,'Content-Type':'application/json'}, payload)
    user = result['data']['user']
    coll = user['contributionsCollection']
    calendar = coll['contributionCalendar']
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="232" viewBox="0 0 760 232"><style>.fg{fill:#57606a}.muted{fill:#656d76}@media(prefers-color-scheme:dark){.fg{fill:#c9d1d9}.muted{fill:#8b949e}}</style><g font-family="monospace">']
    items = [('COMMITS',coll['totalCommitContributions']),('PULL REQUESTS',coll['totalPullRequestContributions']),('ISSUES',coll['totalIssueContributions']),('REVIEWS',coll['totalPullRequestReviewContributions']),('PUBLIC REPOS',user['repositories']['totalCount'])]
    maximum = max(1,*[v for _,v in items])
    for i,(label,v) in enumerate(items):
        x=12+i*150
        parts.append(f'<text x="{x}" y="20" class="muted" font-size="10">{label}</text><text x="{x}" y="45" fill="#58a6ff" font-size="23" font-weight="bold">{v}</text>')
        parts.append(f'<rect x="{x}" y="56" width="132" height="4" rx="2" fill="#233348"/><rect x="{x}" y="56" width="{132*v/maximum:.1f}" height="4" rx="2" fill="#58a6ff"/>')
    parts.append(f'<text x="12" y="90" fill="#58a6ff" font-size="13" font-weight="bold">CONTRIBUTIONS / {calendar["totalContributions"]} in the last year</text>')
    colors={'NONE':'#263548','FIRST_QUARTILE':'#163c66','SECOND_QUARTILE':'#245f99','THIRD_QUARTILE':'#378ad5','FOURTH_QUARTILE':'#79bcff'}
    for i,week in enumerate(calendar['weeks'][-53:]):
        for day in week['contributionDays']:
            x,y=12+i*14,105+day['weekday']*14
            parts.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="1" fill="{colors.get(day["contributionLevel"],"#263548")}"><title>{day["date"]}: {day["contributionCount"]}</title></rect>')
    parts.append('<text x="12" y="220" class="muted" font-size="10">Public GitHub activity · rolling 12 months</text></g></svg>')
    Path('assets/github.svg').write_text(''.join(parts),encoding='utf-8')

for task in (render_portrait, github_card):
    try:
        task()
    except Exception as e:
        print(task.__name__, 'failed:', type(e).__name__)
        profile_failed = True

if globals().get('waka_failed') or globals().get('spotify_failed') or globals().get('profile_failed'):
    raise SystemExit(1)
