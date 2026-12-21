#!/usr/bin/env python3
"""Sign in to LinkedIn once and get the access token the daily workflow uses.

Run on your own computer, signed in to LinkedIn as an admin of the EAW company page.
Your LinkedIn app (developer.linkedin.com) must:
  - have the Community Management API product approved
  - list  http://localhost:8765/callback  under Auth > Authorized redirect URLs

  python3 tools/linkedin_auth.py

It opens the LinkedIn consent page in your browser, catches the reply on localhost,
and prints LINKEDIN_TOKEN (and LINKEDIN_REFRESH_TOKEN if LinkedIn issues one) plus
the expiry date to put in the LINKEDIN_TOKEN_EXPIRES variable.
"""
import datetime as dt, getpass, http.server, secrets, sys, urllib.parse, webbrowser
import requests

REDIRECT = "http://localhost:8765/callback"
SCOPES = "w_organization_social r_organization_social"


def main():
    client_id = input("LinkedIn app Client ID: ").strip()
    client_secret = getpass.getpass("Client secret (hidden): ").strip()
    state = secrets.token_urlsafe(16)
    url = "https://www.linkedin.com/oauth/v2/authorization?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT,
        "state": state, "scope": SCOPES})
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab and go back to the terminal.</h2>")

        def log_message(self, *a):
            pass

    print("\nOpening LinkedIn... if nothing opens, paste this into your browser:\n" + url + "\n")
    webbrowser.open(url)
    http.server.HTTPServer(("localhost", 8765), H).handle_request()

    if got.get("state") != state:
        sys.exit("State mismatch, start again.")
    if "error" in got:
        sys.exit(f"LinkedIn refused: {got.get('error')} {got.get('error_description', '')}")

    r = requests.post("https://www.linkedin.com/oauth/v2/accessToken", timeout=30, data={
        "grant_type": "authorization_code", "code": got["code"], "redirect_uri": REDIRECT,
        "client_id": client_id, "client_secret": client_secret})
    if r.status_code != 200:
        sys.exit(f"LinkedIn said: {r.text[:400]}")
    t = r.json()
    expires = dt.date.today() + dt.timedelta(seconds=int(t.get("expires_in", 0)))

    print("\nGitHub secrets:")
    print(f"  LINKEDIN_TOKEN          {t['access_token']}")
    if t.get("refresh_token"):
        print(f"  LINKEDIN_REFRESH_TOKEN  {t['refresh_token']}")
        print(f"  LINKEDIN_CLIENT_ID      {client_id}")
        print("  LINKEDIN_CLIENT_SECRET  (the secret you just typed)")
        print("  With these three set, the workflow renews the access token by itself.")
    print("\nGitHub variable:")
    print(f"  LINKEDIN_TOKEN_EXPIRES  {expires.isoformat()}")
    print("\nAlso set the secret LINKEDIN_ORG_ID: the number in the EAW page admin URL "
          "(linkedin.com/company/<number>/admin).")


if __name__ == "__main__":
    main()
