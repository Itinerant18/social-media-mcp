"""OAuth and text publishing for X users and LinkedIn members."""

import time
from urllib.parse import quote, urlencode

import linkedin_content
from net import request


AUTHORIZATION = {
    "x": ("https://x.com/i/oauth2/authorize", "tweet.read tweet.write users.read offline.access"),
    "linkedin": ("https://www.linkedin.com/oauth/v2/authorization", "openid profile w_member_social"),
}


def authorize(platform, config, state, challenge):
    endpoint, scopes = AUTHORIZATION[platform]
    params = {
        "response_type": "code",
        "client_id": config["client_id"],
        "redirect_uri": config["redirect_uri"],
        "scope": scopes,
        "state": state,
    }
    if platform == "x":
        params.update(code_challenge=challenge, code_challenge_method="S256")
    return endpoint + "?" + urlencode(params, quote_via=quote)


def _tokens(platform, config, form):
    if platform == "x":
        token_endpoint = "https://api.x.com/2/oauth2/token"
        basic = (config["client_id"], config["client_secret"])
    elif platform == "linkedin":
        token_endpoint = "https://www.linkedin.com/oauth/v2/accessToken"
        form.update(client_id=config["client_id"], client_secret=config["client_secret"])
        basic = None
    else:
        raise ValueError("Unknown OAuth platform.")

    data = request(token_endpoint, method="POST", form=form, basic=basic)
    if not data.get("access_token"):
        raise ValueError(f"{platform} did not return an access token. Reconnect the account.")
    expiry = data.get("expires_in")
    tokens = {
        "access_token": data["access_token"],
        "expires_at": int(time.time()) + int(expiry) if expiry is not None else None,
    }
    if data.get("refresh_token"):
        tokens["refresh_token"] = data["refresh_token"]
    return tokens


def exchange(platform, config, code, verifier):
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": config["redirect_uri"],
    }
    if platform == "x":
        form["code_verifier"] = verifier
    tokens = _tokens(platform, config, form)
    headers = {"Authorization": "Bearer " + tokens["access_token"]}
    if platform == "x":
        profile = request("https://api.x.com/2/users/me", headers=headers).get("data", {})
        account_id = profile.get("id")
        name = "@" + profile["username"] if profile.get("username") else profile.get("name")
    else:
        profile = request("https://api.linkedin.com/v2/userinfo", headers=headers)
        account_id = profile.get("sub")
        name = profile.get("name")
    if not account_id:
        raise ValueError(f"{platform} returned no account identifier. Check the app's profile permissions.")
    return [{"id": account_id, "name": name or account_id, **tokens}]


def refresh(platform, config, account):
    if not account.get("refresh_token"):
        raise ValueError(f"Reconnect the {platform} account to renew its access token.")
    tokens = _tokens(platform, config, {
        "grant_type": "refresh_token",
        "refresh_token": account["refresh_token"],
    })
    return {**account, **tokens}


def publish(platform, config, account, text, image_url):
    if image_url or not text.strip():
        raise ValueError(f"{platform} requires a text-only post in this server.")
    if platform == "linkedin":
        return linkedin_content.publish(account, text, {"audience": "PUBLIC"})
    if platform != "x":
        raise ValueError("Unknown publishing platform.")
    headers = {"Authorization": "Bearer " + account["access_token"]}
    response = request("https://api.x.com/2/tweets", method="POST", headers=headers, json_body={"text": text})
    post_id = response.get("data", {}).get("id")
    if not post_id:
        raise ValueError(f"{platform} returned no post ID. Check the account before retrying.")
    return str(post_id)
