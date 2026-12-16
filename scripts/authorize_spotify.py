"""Run locally to obtain a Spotify refresh token; no credentials are written to files."""
import base64
import getpass
import json
import secrets
import urllib.parse
import urllib.request
import urllib.error
import webbrowser
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

REDIRECT = "http://127.0.0.1:8888/callback"
client = input("Spotify Client ID: ").strip()
secret = getpass.getpass("Spotify Client Secret: ").strip()
if not client or not secret:
    raise SystemExit("Both credentials are required.")
if secret.startswith("spak_"):
    raise SystemExit("This looks like a Spotify Soloist API key. Use the Web API Client Secret from your app Settings instead.")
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
        "scope": "user-read-recently-played user-read-currently-playing user-top-read", "state": state, "show_dialog": "true",
    })
    print("Opening Spotify authorization. If needed, open this URL locally:")
    print(auth_url)
    webbrowser.open(auth_url)
    deadline = time.monotonic() + 300
    while not result and time.monotonic() < deadline:
        server.timeout = min(5, max(0.1, deadline - time.monotonic()))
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
    try:
        response = json.loads(e.read(8192))
        reason = response.get("error", "")
    except (ValueError, AttributeError):
        reason = ""
    explanations = {
        "invalid_client": "Check the Web API Client ID and Client Secret from the same application. A Soloist API key will not work.",
        "invalid_grant": "The authorization code was rejected or expired. Confirm the registered redirect URI and authorize again.",
        "invalid_request": "Spotify rejected the token request. Confirm the registered redirect URI and app configuration.",
        "unauthorized_client": "This app is not authorized for this grant. Check the Web API app settings.",
        "unsupported_grant_type": "Spotify rejected the OAuth grant type.",
        "invalid_scope": "Check the requested user-read-recently-played, user-read-currently-playing and user-top-read scopes.",
    }
    safe_reason = reason if isinstance(reason, str) and reason in explanations else "unknown_error"
    print(f"Token exchange failed (HTTP {e.code}): {safe_reason}")
    raise SystemExit(explanations.get(safe_reason, "Check the app configuration in the Spotify Developer Dashboard. No credentials were logged."))
print("\nCopy this value into the GitHub repository secret SPOTIFY_REFRESH_TOKEN:")
print(token)
print("Keep this token private. Do not commit it or share it in chat.")
