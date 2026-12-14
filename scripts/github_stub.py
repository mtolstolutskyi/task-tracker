import base64
import hashlib
import html
import os
import secrets
from urllib.parse import urlencode

import uvicorn
from fastapi import FastAPI, Form, Header, HTTPException
from fastapi.responses import HTMLResponse

CLIENT_ID = os.getenv("STUB_CLIENT_ID", "local-client-id")
CLIENT_SECRET = os.getenv("STUB_CLIENT_SECRET", "local-client-secret")
USER = {"id": 90210, "login": "m-tolstolutskyi", "name": "Михайло Толстолуцький", "email": None}
EMAILS = [{"email": "misha.github@example.com", "primary": True, "verified": True}]

app = FastAPI(title="Local GitHub OAuth stub")
codes: dict[str, dict] = {}
tokens: set[str] = set()

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Authorize application</title>
<style>body{{font-family:Segoe UI,sans-serif;background:#f6f8fa;display:flex;
justify-content:center}}
.box{{background:#fff;border:1px solid #d0d7de;border-radius:8px;padding:32px;margin-top:80px;
width:460px}}h2{{margin-top:0}}a.btn{{display:inline-block;background:#1f883d;color:#fff;
padding:10px 18px;border-radius:6px;text-decoration:none;font-weight:600}}
a.cancel{{margin-left:16px;color:#57606a}}code{{background:#eff1f3;padding:2px 6px}}</style></head>
<body><div class="box"><p style="color:#57606a">Local GitHub OAuth stub (offline demo)</p>
<h2>Authorize <b>Task Tracker</b></h2>
<p>Client ID: <code>{client_id}</code></p>
<p>Signed in as <b>{login}</b></p>
<p>Requested scopes: <code>{scope}</code></p>
<p>Redirect to: <code>{redirect}</code></p>
<p><a class="btn" id="authorize" href="{allow}">Authorize</a>
<a class="cancel" id="cancel" href="{deny}">Cancel</a></p></div></body></html>"""


@app.get("/login/oauth/authorize", response_class=HTMLResponse)
def authorize(
    client_id: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
    scope: str = "",
    code_challenge_method: str = "S256",
):
    if client_id != CLIENT_ID or code_challenge_method != "S256":
        raise HTTPException(400, "unknown client or challenge method")
    code = secrets.token_hex(10)
    codes[code] = {"challenge": code_challenge, "redirect_uri": redirect_uri}
    allow = f"{redirect_uri}?{urlencode({'code': code, 'state': state})}"
    deny = f"{redirect_uri}?{urlencode({'error': 'access_denied', 'state': state})}"
    return PAGE.format(
        client_id=html.escape(client_id),
        login=USER["login"],
        scope=html.escape(scope),
        redirect=html.escape(redirect_uri),
        allow=html.escape(allow),
        deny=html.escape(deny),
    )


@app.post("/login/oauth/access_token")
def access_token(
    client_id: str = Form(),
    client_secret: str = Form(),
    code: str = Form(),
    redirect_uri: str = Form(),
    code_verifier: str = Form(),
):
    saved = codes.pop(code, None)
    digest = hashlib.sha256(code_verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    if (
        saved is None
        or client_id != CLIENT_ID
        or client_secret != CLIENT_SECRET
        or saved["redirect_uri"] != redirect_uri
        or saved["challenge"] != challenge
    ):
        return {"error": "bad_verification_code"}
    token = "gho_" + secrets.token_hex(16)
    tokens.add(token)
    return {"access_token": token, "token_type": "bearer", "scope": "read:user,user:email"}


def check(authorization: str | None) -> None:
    if not authorization or authorization.removeprefix("Bearer ") not in tokens:
        raise HTTPException(401, "Bad credentials")


@app.get("/user")
def user(authorization: str | None = Header(None)):
    check(authorization)
    return USER


@app.get("/user/emails")
def emails(authorization: str | None = Header(None)):
    check(authorization)
    return EMAILS


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=9000)
