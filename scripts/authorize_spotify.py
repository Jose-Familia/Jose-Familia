"""Run locally to obtain a Spotify refresh token; no credentials are written to files."""
import base64
import getpass
import json
import secrets
import urllib.parse
import urllib.request
import urllib.error
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

REDIRECT = "http://127.0.0.1:8888/callback"
client = input("Spotify Client ID: ").strip()
secret = getpass.getpass("Spotify Client Secret: ").strip()
if not client or not secret:
    raise SystemExit("Both credentials are required.")
state = secrets.token_urlsafe(32)
result = {}

class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path != "/callback":
            self.send_error(404)
            return
        params = urllib.parse.parse_qs(url.query)
        if params.get("state", [""])[0] != state:
            self.send_error(400, "Invalid OAuth state")
            return
        result.update(params)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Authorization received. Return to your terminal.")

with HTTPServer(("127.0.0.1", 8888), Callback) as server:
    server.timeout = 300
    auth_url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client, "response_type": "code", "redirect_uri": REDIRECT,
        "scope": "user-read-recently-played", "state": state, "show_dialog": "true",
    })
    print("Opening Spotify authorization. If needed, open this URL locally:")
    print(auth_url)
    webbrowser.open(auth_url)
    while not result:
        server.handle_request()
        if not result:
            raise SystemExit("No valid callback received. Retry authorization.")

if "code" not in result:
    raise SystemExit("Authorization was declined or unsuccessful.")
encoded = base64.b64encode((client + ":" + secret).encode()).decode()
body = urllib.parse.urlencode({
    "grant_type": "authorization_code", "code": result["code"][0],
    "redirect_uri": REDIRECT,
}).encode()
req = urllib.request.Request("https://accounts.spotify.com/api/token", data=body, headers={
    "Authorization": "Basic " + encoded,
    "Content-Type": "application/x-www-form-urlencoded",
})
try:
    with urllib.request.urlopen(req, timeout=30) as response:
        token = json.load(response)["refresh_token"]
except urllib.error.HTTPError as e:
    raise SystemExit(f"Token exchange failed (HTTP {e.code}). Check app credentials and redirect URI.")
print("\nCopy this value into the GitHub repository secret SPOTIFY_REFRESH_TOKEN:")
print(token)
print("Keep this token private. Do not commit it or share it in chat.")
