"""Public engineering dashboard. API responses are summarized, never logged with tokens."""
import json, os, re, time, math, urllib.request, urllib.error
from collections import Counter
from datetime import datetime, timezone, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from profile_cards import txt, rect, svg, BLUE, MUTED, WHITE

SITE = "https://josefamilia.vercel.app"
PROJECTS = [
    ("iac", "IaC-project", "Infrastructure as code", "Terraform · Docker · Minikube", "Reproducible Next.js environment", None),
    ("iot", "Registro_IoT_", "Cloud architecture", "AWS · IoT · MongoDB", "Student attendance architecture proposal", None),
    ("portfolio", "Portfolio2026-Astro", "Personal website", "Astro · TypeScript", "Technical portfolio and engineering notes", SITE),
    ("digitalwave", "DigitalWave-Creative-Agency", "Frontend development", "HTML · CSS · JavaScript", "Responsive creative agency site", "https://digitalwavee.netlify.app/"),
    ("nexo", "Nexo_TI", "IT operations", "Python · Tkinter · SQLite", "Ticket management and automation", None),
]
ACCENTS = ["#ff4545", "#2dd4bf", "#a78bfa", "#f2cc60", "#f778ba", "#7d8590"]
NS = "{http://www.w3.org/2000/svg}"

def get(url, headers=None):
    h = {"User-Agent": "Jose-Familia-profile-dashboard/1.0", **(headers or {})}
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=15) as response:
        return response.read(2_000_000)

def github(path):
    url = "https://api.github.com" + path
    headers = {"Accept": "application/vnd.github+json"}
    token = os.getenv("PROFILE_GITHUB_TOKEN")
    if token:
        try:
            return json.loads(get(url, {**headers, "Authorization": "Bearer " + token}))
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403, 404):
                raise
    return json.loads(get(url, headers))

def title(label, note=""):
    return rect(20, 20, 4, 14, BLUE) + txt(34, 31, label, 12, BLUE, 700, 'letter-spacing="1.3"') + txt(738, 31, note, 11, MUTED, 600, 'text-anchor="end"')

def small_project(p, info=None, ci="Not checked", release=""):
    key, repo, category, tags, description, demo = p
    info = info or {}
    date = (info.get("last_commit_date") or info.get("pushed_at") or "")[:10] or "Not checked"
    commit_label = ("Commit " + info["last_commit_sha"][:7]) if info.get("last_commit_sha") else "Updated"
    lang = info.get("language") or "Not reported"
    display = "DigitalWave" if key == "digitalwave" else repo
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="174" viewBox="0 0 360 174">',
        '<rect x=".5" y=".5" width="359" height="173" rx="9" fill="#000000" stroke="#492020"/><g font-family="Arial, Helvetica, sans-serif">',
        rect(16, 16, 4, 12, BLUE),
        txt(28, 26, category.upper(), 10, MUTED, 700),
        txt(340, 26, "↗", 16, BLUE, 700, 'text-anchor="end"'),
        txt(16, 53, display, 20, WHITE, 700),
        txt(16, 76, description, 12, "#b8b8b8"),
        txt(16, 98, tags, 11, "#ff7777"),
        rect(16, 109, 328, 1, "#492020", 0),
        txt(16, 129, f"{commit_label} · {date}", 11, MUTED),
        txt(344, 129, f"{lang}", 11, WHITE, 600, 'text-anchor="end"'),
        txt(16, 152, "CI: "+ci, 11, "#3fb950" if ci=="passing" else "#f2cc60" if ci=="failing" else MUTED),
        txt(344, 152, ("Release "+release[:15]) if release else ("★ "+str(info["stargazers_count"]) if "stargazers_count" in info else ""), 11, MUTED, 400, 'text-anchor="end"'),
        "</g></svg>"
    ]
    Path(f"assets/project-{key}.svg").write_text("".join(lines), encoding="utf-8")

def projects_and_languages():
    languages = Counter()
    checked = 0
    for p in PROJECTS:
        key, repo, *_ = p
        base = "/repos/Jose-Familia/"+repo
        try:
            info = github(base)
            ci = "No runs"
            release = ""
            try:
                runs = github(base+"/actions/runs?per_page=1").get("workflow_runs", [])
                if runs:
                    run = runs[0]
                    if run.get("status") != "completed":
                        ci = "in progress"
                    else:
                        ci = {"success":"passing","failure":"failing"}.get(run.get("conclusion"),run.get("conclusion") or "unknown")
            except Exception:
                ci = "unavailable"
            try:
                release = github(base+"/releases/latest").get("tag_name", "")
            except Exception:
                pass
            try:
                commits = github(base+"/commits?per_page=1")
                if commits:
                    info["last_commit_sha"] = commits[0]["sha"]
                    info["last_commit_date"] = commits[0]["commit"]["committer"]["date"]
            except Exception:
                pass
            small_project(p, info, ci, release)
            try:
                languages.update(github(base+"/languages"))
                checked += 1
            except Exception:
                pass
        except Exception as e:
            print("::warning::Project metadata unavailable for "+repo+" ("+type(e).__name__+")")
            if not Path(f"assets/project-{key}.svg").exists():
                small_project(p)
    if not checked:
        return
    total = sum(languages.values())
    body = title("LANGUAGE ANALYTICS", f"{checked}/{len(PROJECTS)} SELECTED REPOS")
    if total:
        top = languages.most_common(5)
        remainder = total - sum(v for _, v in top)
        if remainder:
            top.append(("Other",remainder))
        radius = 73
        circumference = 2 * math.pi * radius
        body += '<circle cx="130" cy="145" r="73" fill="none" stroke="#252020" stroke-width="25"/>'
        offset = 0
        for i, (name, n) in enumerate(top):
            length = circumference*n/total
            body += f'<circle cx="130" cy="145" r="{radius}" fill="none" stroke="{ACCENTS[i]}" stroke-width="25" stroke-dasharray="{max(0,length-2):.3f} {circumference:.3f}" stroke-dashoffset="{-offset:.3f}" transform="rotate(-90 130 145)"/>'
            offset += length
        body += txt(130,140,f"{len(languages)}",27,WHITE,700,'text-anchor="middle"')
        body += txt(130,160,"LANGUAGES",10,MUTED,600,'text-anchor="middle"')
        for i,(name,n) in enumerate(top):
            y=76+i*27
            body += rect(266,y-10,10,10,ACCENTS[i],2)
            body += txt(284,y,name,14)
            body += txt(735,y,f"{100*n/total:.1f}%",12,MUTED,600,'text-anchor="end"')
        h=268
        body += txt(24,h-16,"Source bytes in selected repositories · not coding time",11,MUTED)
    else:
        h = 105
        body += txt(24,69,"No language data reported.",14)
    svg("assets/languages.svg",h,body)

def snake():
    source = Path("assets/github.svg")
    if not source.exists():
        return
    root = ET.fromstring(source.read_text())
    cells = []
    for element in root.iter(NS+"rect"):
        t = element.find(NS+"title")
        if t is not None and element.get("width") == "11":
            x,y = float(element.get("x")), float(element.get("y"))
            cells.append((int((x-12)/14),int((y-105)/14),element.get("fill"),t.text or ""))
    if not cells:
        return
    cells.sort(key=lambda c:(c[0],c[1] if c[0]%2==0 else -c[1]))
    body = title("CONTRIBUTION SNAKE", "PUBLIC GITHUB CALENDAR")
    for col,row,color,label in cells:
        x,y = 14+col*14,49+row*14
        body += f'<rect x="{x}" y="{y}" width="11" height="11" rx="2" fill="{escape(color)}"><title>{escape(label)}</title></rect>'
    route = "M"+" L".join(f"{19.5+col*14},{54.5+row*14}" for col,row,*_ in cells)
    for index in range(6, -1, -1):
        radius = 4.4 if index == 0 else 4.1 - index*.25
        fill = "#ffd1d1" if index == 0 else "#ff4545"
        body += f'<circle cx="0" cy="0" r="{radius}" fill="{fill}" opacity="{1-index*.10:.2f}"><animateMotion begin="{-index*.13}s" dur="35s" repeatCount="indefinite" path="{route}"/></circle>'
    body += txt(24,166,"Animated traversal of real contributions · no simulated activity",11,MUTED)
    svg("assets/snake.svg",180,body)

def check_http(url):
    start = time.monotonic()
    try:
        req = urllib.request.Request(url,headers={"User-Agent":"Jose-Familia-public-uptime/1.0"})
        with urllib.request.urlopen(req,timeout=12) as response:
            code = response.status
        return {"ok":200 <= code < 400,"ms":round((time.monotonic()-start)*1000),"http":code}
    except urllib.error.HTTPError as e:
        return {"ok":False,"ms":round((time.monotonic()-start)*1000),"http":e.code}
    except Exception:
        return {"ok":False,"ms":None,"http":None}

def infrastructure(integrations):
    path = Path("data/status-history.json")
    try:
        history = json.loads(path.read_text())
    except (OSError, ValueError):
        history = []
    now = datetime.now(timezone.utc)
    entry = {"at":now.isoformat(timespec="minutes"),"services":{}}
    for name,url in [("Portfolio",SITE),("DigitalWave","https://digitalwavee.netlify.app/")]:
        entry["services"][name] = check_http(url)
    # Record real outcomes of this workflow; never imply a skipped check was successful.
    for name,result in integrations.items():
        if result is not None:
            entry["services"][name] = {"ok":bool(result),"ms":None,"http":None}
    cutoff=(now-timedelta(days=30)).isoformat()
    history = [h for h in history if h.get("at","") >= cutoff]
    history.append(entry)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(history[-180:],indent=2)+"\n")
    names=["Portfolio","DigitalWave","Spotify API","WakaTime API","Profile generation"]
    body = title("SYSTEM STATUS","SCHEDULED CHECKS / NOT SLA")
    for i,name in enumerate(names):
        y=64+i*50
        values=[h["services"][name] for h in history if name in h.get("services",{})]
        last=values[-1] if values else None
        status="Not checked" if last is None else ("OK" if last["ok"] else "Check failed")
        color=MUTED if last is None else ("#3fb950" if last["ok"] else "#f2cc60")
        body+=txt(24,y,name,14,WHITE,600)
        body+=txt(735,y,status,12,color,600,'text-anchor="end"')
        for k,v in enumerate(values[-30:]):
            body+=rect(24+k*13,y+10,10,10,"#238636" if v["ok"] else "#da3633",2)
        detail=f"{sum(v['ok'] for v in values)}/{len(values)} successful checks" if values else "No samples"
        if last and last.get("ms") is not None:
            detail+=f" · {last['ms']} ms"
        body+=txt(735,y+20,detail,10,MUTED,400,'text-anchor="end"')
    body+=txt(24,322,"Rolling 30 days · each square is one observed check, not continuous uptime",10,MUTED)
    svg("assets/status.svg",340,body)

class Articles(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active=None
        self.heading=False
        self.buffer=[]
        self.posts=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="a" and "home-article" in attrs.get("class","").split():
            href=attrs.get("href","")
            if re.fullmatch(r"/blog/[^?#\s]+",href):
                self.active=href
                self.buffer=[]
        elif tag=="h3" and self.active:
            self.heading=True
    def handle_data(self,data):
        if self.heading:
            self.buffer.append(data)
    def handle_endtag(self,tag):
        if tag=="h3":
            self.heading=False
        if tag=="a" and self.active:
            name=" ".join("".join(self.buffer).split())
            if name:
                self.posts.append((name,self.active))
            self.active=None

def publications():
    parser=Articles()
    parser.feed(get(SITE).decode("utf-8",errors="replace"))
    if not parser.posts:
        print("::notice::No article cards found on portfolio; retaining existing links.")
        return
    lines=[]
    for index,(name,href) in enumerate(parser.posts[:3],1):
        label=escape(name,quote=True)
        width=int(len(name)*7.85+5)
        asset=f"assets/link-article-{index}.svg"
        markup=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="19" viewBox="0 0 {width} 19">'
                '<style>.link{fill:#d71920}@media(prefers-color-scheme:dark){.link{fill:#ff4545}}</style>'
                f'<text x="1" y="14" font-family="monospace" font-size="13" font-weight="600" class="link">{label}</text></svg>')
        Path(asset).write_text(markup,encoding="utf-8")
        url=escape(urljoin(SITE,href),quote=True)
        lines.append(f'- <a href="{url}"><img src="./{asset}" alt="{label}"/></a>')
    readme=Path("README.md")
    original=readme.read_text()
    replacement="<!-- blog:start -->\n"+"\n".join(lines)+"\n<!-- blog:end -->"
    readme.write_text(re.sub(r"<!-- blog:start -->.*?<!-- blog:end -->",lambda m:replacement,original,flags=re.S))

def coding_analytics(stats, monthly=None, summaries=None):
    body=title("CODING ANALYTICS","WAKATIME / 7 DAYS")
    days=(summaries or {}).get("data",[])[-7:]
    body+=txt(24,60,"DAILY CODING TIME",11,MUTED,700)
    if days:
        vals=[float(d.get("grand_total",{}).get("total_seconds") or 0) for d in days]
        maximum=max(1,*vals)
        for i,(d,n) in enumerate(zip(days,vals)):
            x=28+i*100
            height=round(80*n/maximum,1)
            body+=rect(x,160-height,72,height,ACCENTS[0],4)
            body+=txt(x+36,175,str(d.get("range",{}).get("date",""))[-5:],10,MUTED,400,'text-anchor="middle"')
            body+=txt(x+36,154-height,f"{n/3600:.1f}h",10,WHITE,400,'text-anchor="middle"')
    else:
        body+=txt(24,99,"Daily summary unavailable (requires read_summaries permission).",13,MUTED)
    body+=rect(24,193,712,1,"#492020",0)
    body+=txt(24,220,"30-DAY CODING TIME",11,MUTED,700)
    body+=txt(24,249,(monthly or {}).get("human_readable_total") or "Unavailable",22,WHITE,700)
    body+=txt(395,220,"TOP EDITOR",11,MUTED,700)
    editors=stats.get("editors") or []
    body+=txt(395,249,editors[0]["name"] if editors else "No data",20,WHITE,700)
    svg("assets/coding-analytics.svg",270,body)

def run_dashboard(integrations):
    for task in (projects_and_languages,snake,publications):
        try:
            task()
        except Exception as e:
            print("::warning::"+task.__name__+" unavailable ("+type(e).__name__+")")
    infrastructure(integrations)
