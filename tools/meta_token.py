#!/usr/bin/env python3
"""Get the never-expiring Facebook page token and the Instagram account id.

Run once on your own computer (not in GitHub). You need:
  APP_ID, APP_SECRET   from developers.facebook.com > your app > App settings > Basic
  USER_TOKEN           a short-lived user token from the Graph API Explorer, generated
                       with pages_show_list, pages_read_engagement, pages_manage_posts,
                       instagram_basic, instagram_content_publish, business_management

  python3 tools/meta_token.py

It asks for the three values (nothing is saved), then prints the values to paste into
GitHub secrets: FB_PAGE_ID, FB_PAGE_TOKEN, IG_USER_ID.
"""
import getpass, sys
import requests

V = "v24.0"
G = f"https://graph.facebook.com/{V}"


def get(url, **params):
    r = requests.get(url, params=params, timeout=30)
    if r.status_code != 200:
        sys.exit(f"Facebook said: {r.text[:400]}")
    return r.json()


def main():
    app_id = input("App ID: ").strip()
    secret = getpass.getpass("App secret (hidden): ").strip()
    short = getpass.getpass("Short-lived user token (hidden): ").strip()

    long_user = get(f"{G}/oauth/access_token", grant_type="fb_exchange_token",
                    client_id=app_id, client_secret=secret, fb_exchange_token=short)["access_token"]
    pages = get(f"{G}/me/accounts", access_token=long_user, fields="id,name,access_token").get("data", [])
    if not pages:
        sys.exit("No pages found. The account that made the token must be an admin of the EAW page.")
    for i, p in enumerate(pages, 1):
        print(f"  {i}. {p['name']} ({p['id']})")
    pick = pages[int(input("Which page is EAW? ") or 1) - 1]

    ig = get(f"{G}/{pick['id']}", fields="instagram_business_account",
             access_token=pick["access_token"]).get("instagram_business_account", {}).get("id")
    dbg = get(f"{G}/debug_token", input_token=pick["access_token"],
              access_token=f"{app_id}|{secret}").get("data", {})
    expires = dbg.get("expires_at", 0)

    print("\nPaste these into GitHub > Settings > Secrets and variables > Actions > Secrets:\n")
    print(f"FB_PAGE_ID     {pick['id']}")
    print(f"FB_PAGE_TOKEN  {pick['access_token']}")
    print(f"IG_USER_ID     {ig or '(none: link the EAW Instagram business account to this page first)'}")
    print(f"\nPage token expiry: {'never' if not expires else expires}")
    print("Scopes on the token:", ", ".join(dbg.get("scopes", [])))


if __name__ == "__main__":
    main()
