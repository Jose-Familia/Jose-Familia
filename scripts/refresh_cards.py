import os, json, base64, urllib.request, urllib.parse, urllib.error, html
from datetime import datetime, timezone
from pathlib import Path
from profile_cards import waka_card, spotify_card
from engineering_dashboard import coding_analytics, run_dashboard
from datetime import timedelta

def request(url, headers, data=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers, data=data), timeout=30) as res:
        if res.status == 204:
            return None
        return json.load(res)

def esc(s):
    return html.escape(str(s))

def card(path, title, lines, color):
    height = 54 + 25 * len(lines)
    rows = ''.join(f'<text x="20" y="{52+i*25}" font-family="monospace" font-size="13" fill="#c9d1d9">{esc(line)}</text>' for i,line in enumerate(lines))
    Path(path).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="{height}" viewBox="0 0 720 {height}"><rect width="720" height="{height}" rx="6" fill="#000000"/><rect x=".5" y=".5" width="719" height="{height-1}" rx="6" fill="none" stroke="#30363d"/><circle cx="20" cy="23" r="5" fill="{color}"/><text x="34" y="28" font-family="monospace" font-size="14" font-weight="bold" fill="{color}">{esc(title)}</text>{rows}</svg>', encoding='utf-8')

def spotify_insights(headers):
    import re
    def link(item, title):
        url = item.get('external_urls', {}).get('spotify', '')
        if not re.fullmatch(r'https://open\.spotify\.com/(?:track|artist)/[A-Za-z0-9]+', url):
            return html.escape(title)
        return f'<a href="{url}">{html.escape(title)}</a>'
    items = request('https://api.spotify.com/v1/me/player/recently-played?limit=10', headers).get('items', [])
    tracks = []
    seen = set()
    for row in items:
        track = row.get('track') or {}
        if not track.get('id') or track['id'] in seen:
            continue
        seen.add(track['id'])
        artists = ', '.join(a.get('name','') for a in track.get('artists',[]))
        tracks.append(link(track, str(track.get('name','Unknown track'))+' — '+artists))
        if len(tracks) == 3:
            break
    parts = ['<details><summary>More from Spotify · recent tracks &amp; top artists</summary>', '<br/>', '<b>Recently played</b>']
    parts += ['<ul>'+''.join('<li>'+t+'</li>' for t in tracks)+'</ul>'] if tracks else ['<p>No recent tracks returned.</p>']
    try:
        top = request('https://api.spotify.com/v1/me/top/artists?limit=3&time_range=short_term', headers).get('items',[])
        if top:
            parts += ['<b>Top artists · last ~4 weeks</b>', '<ul>'+''.join('<li>'+link(a,a.get('name','Unknown artist'))+'</li>' for a in top)+'</ul>']
    except Exception as e:
        if getattr(e,'code',None) == 403:
            parts += ['<p><sub>Top artists require the additional user-top-read permission.</sub></p>']
        else:
            print('::notice::Spotify top artists unavailable ('+str(getattr(e,'code',type(e).__name__))+').')
    parts += ['<p><a href="https://open.spotify.com/">Open Spotify</a></p>', '</details>']
    p = Path('README.md')
    old = p.read_text(encoding='utf-8')
    replacement = '<!-- music-insights:start -->\n'+'\n'.join(parts)+'\n<!-- music-insights:end -->'
    p.write_text(re.sub(r'<!-- music-insights:start -->.*?<!-- music-insights:end -->',lambda m:replacement,old,flags=re.S),encoding='utf-8')

spotify_only = os.getenv('SPOTIFY_ONLY') == 'true'
integrations = {'Spotify API': None, 'WakaTime API': None, 'Profile generation': None}
key = os.getenv('WAKATIME_API_KEY', '').strip()
if key and not spotify_only:
    try:
        data = request('https://api.wakatime.com/api/v1/users/current/stats/last_7_days', {'Authorization':'Bearer '+key})['data']
        waka_card(data)
        integrations['WakaTime API'] = True
        monthly = None
        summaries = None
        try:
            monthly = request('https://api.wakatime.com/api/v1/users/current/stats/last_30_days', {'Authorization':'Bearer '+key})['data']
        except Exception as e:
            print('::notice::WakaTime 30-day stats unavailable (' + str(getattr(e, 'code', type(e).__name__)) + ').')
        try:
            end = datetime.now(timezone.utc).date()
            start = end - timedelta(days=6)
            query = urllib.parse.urlencode({'start': start.isoformat(), 'end': end.isoformat()})
            summaries = request('https://api.wakatime.com/api/v1/users/current/summaries?'+query, {'Authorization':'Bearer '+key})
        except Exception as e:
            print('::notice::Daily summaries unavailable (' + str(getattr(e, 'code', type(e).__name__)) + ').')
        coding_analytics(data, monthly, summaries)
    except Exception as e:
        print('WakaTime update failed:', type(e).__name__, getattr(e, 'code', ''))
        if getattr(e, 'code', None) == 401:
            print('::error title=WakaTime authorization::Replace WAKATIME_API_KEY with a personal OAuth access token from https://wakatime.com/oauth (not the IDE API key).')
        elif getattr(e, 'code', None) == 403:
            print('::error title=WakaTime permissions::The OAuth token needs read_stats access.')
        integrations['WakaTime API'] = False
        waka_failed = True
elif not spotify_only:
    print('::notice::WakaTime skipped: WAKATIME_API_KEY is not configured.')
client = os.getenv('SPOTIFY_CLIENT_ID')
secret = os.getenv('SPOTIFY_CLIENT_SECRET')
refresh = os.getenv('SPOTIFY_REFRESH_TOKEN')
if client and secret and refresh:
    stage = 'token refresh'
    try:
        token = request('https://accounts.spotify.com/api/token', {'Authorization':'Basic '+base64.b64encode((client+':'+secret).encode()).decode(),'Content-Type':'application/x-www-form-urlencoded'},urllib.parse.urlencode({'grant_type':'refresh_token','refresh_token':refresh}).encode())['access_token']
        headers = {'Authorization': 'Bearer ' + token}
        integrations['Spotify API'] = True
        current = None
        stage = 'currently playing'
        try:
            current = request('https://api.spotify.com/v1/me/player/currently-playing', headers)
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403, 404):
                raise
            print('::warning::Current playback unavailable ('+str(e.code)+'). Falling back to recently played tracks. Check user-read-currently-playing on the refresh token.')
        track = current.get('item') if current and current.get('is_playing') else None
        if track and track.get('type') == 'track' and not track.get('is_local') and track.get('external_urls', {}).get('spotify'):
            spotify_card(track, datetime.now(timezone.utc).isoformat(), now_playing=True)
            print('Spotify: current playback rendered successfully.')
        else:
            stage = 'recent playback history'
            items = request('https://api.spotify.com/v1/me/player/recently-played?limit=1', headers)['items']
            if items:
                spotify_card(items[0]['track'], items[0].get('played_at'))
                print('Spotify: latest played track rendered successfully.')
            else:
                print('::notice::Spotify returned no recently played tracks; preserving previous card.')
        if not spotify_only and '<!-- music-insights:start -->' in Path('README.md').read_text(encoding='utf-8'):
            try:
                spotify_insights(headers)
            except Exception as e:
                print('::notice::Spotify insights unavailable ('+str(getattr(e,'code',type(e).__name__))+').')
    except Exception as e:
        print('Spotify update failed during '+stage+':', type(e).__name__, getattr(e, 'code', ''))
        integrations['Spotify API'] = False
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
    palette = ['#120000','#340000','#630707','#a21414','#dc2828','#ff6262','#ffd1d1']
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
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="232" viewBox="0 0 760 232"><style>.fg{fill:#f5f5f5}.muted{fill:#ababab}</style><rect x=".5" y=".5" width="759" height="231" rx="8" fill="#000000" stroke="#492020"/><g font-family="monospace">']
    items = [('COMMITS',coll['totalCommitContributions']),('PULL REQUESTS',coll['totalPullRequestContributions']),('ISSUES',coll['totalIssueContributions']),('REVIEWS',coll['totalPullRequestReviewContributions']),('PUBLIC REPOS',user['repositories']['totalCount'])]
    maximum = max(1,*[v for _,v in items])
    for i,(label,v) in enumerate(items):
        x=12+i*150
        parts.append(f'<text x="{x}" y="20" class="muted" font-size="10">{label}</text><text x="{x}" y="45" fill="#ff4545" font-size="23" font-weight="bold">{v}</text>')
        parts.append(f'<rect x="{x}" y="56" width="132" height="4" rx="2" fill="#352020"/><rect x="{x}" y="56" width="{132*v/maximum:.1f}" height="4" rx="2" fill="#ff4545"/>')
    parts.append(f'<text x="12" y="90" fill="#ff4545" font-size="13" font-weight="bold">CONTRIBUTIONS / {calendar["totalContributions"]} in the last year</text>')
    colors={'NONE':'#272727','FIRST_QUARTILE':'#500909','SECOND_QUARTILE':'#991414','THIRD_QUARTILE':'#e02727','FOURTH_QUARTILE':'#ff6464'}
    for i,week in enumerate(calendar['weeks'][-53:]):
        for day in week['contributionDays']:
            x,y=12+i*14,105+day['weekday']*14
            parts.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="1" fill="{colors.get(day["contributionLevel"],"#272727")}"><title>{day["date"]}: {day["contributionCount"]}</title></rect>')
    parts.append('<text x="12" y="220" class="muted" font-size="10">Public GitHub activity · rolling 12 months</text></g></svg>')
    Path('assets/github.svg').write_text(''.join(parts),encoding='utf-8')

for task in (() if spotify_only else (render_portrait, github_card)):
    try:
        task()
    except Exception as e:
        print(task.__name__, 'failed:', type(e).__name__)
        profile_failed = True

if not spotify_only:
    integrations['Profile generation'] = not bool(globals().get('profile_failed'))
    try:
        run_dashboard(integrations)
    except Exception as e:
        print('::warning::Engineering dashboard refresh failed (' + type(e).__name__ + ').')
        profile_failed = True

if globals().get('waka_failed') or globals().get('spotify_failed') or globals().get('profile_failed'):
    raise SystemExit(1)
