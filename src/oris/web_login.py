"""The web site's one password, and the key that signs its login cookies.

Both live in one file under `~/.oris`, readable only by the account the site
runs as. Deleting the file is the reset: the setup page returns, and the next
start signs cookies with a new key, so every existing login stops working.
"""

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path
from typing import Any

from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from oris.config import ORIS_HOME

LOGIN_FILE = ORIS_HOME / "web-login.json"
MINIMUM_PASSWORD_LENGTH = 8
LOGIN_PAGE = Path(__file__).with_name("web_login.html")
SESSION_SECONDS = 30 * 24 * 60 * 60
OPEN_PATHS = frozenset({"/login", "/setup", "/web.css", "/api/login", "/api/setup"})
"""The only addresses reachable without logging in."""

_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)


class WebLogin:
    """The stored login, read once for its signing key and again per check."""

    def __init__(self, path: Path = LOGIN_FILE) -> None:
        self.path = path
        stored = self._read()
        # Before a password exists there is no file, so the key is made now and
        # written with the password, which keeps the setup login valid.
        self.secret_key: str = (
            stored["secret_key"] if stored else secrets.token_urlsafe(32)
        )

    def _read(self) -> dict[str, Any] | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def has_password(self) -> bool:
        return self.path.is_file()

    def set_password(self, password: str) -> None:
        """Store the first password. Refuses if one is already set."""
        if len(password) < MINIMUM_PASSWORD_LENGTH:
            raise ValueError(
                f"The password needs at least {MINIMUM_PASSWORD_LENGTH} characters."
            )
        salt = secrets.token_bytes(16)
        record = {
            "salt": salt.hex(),
            "hash": _hash(password, salt).hex(),
            "secret_key": self.secret_key,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # O_EXCL makes "only while no password exists" hold even when two
        # setup requests race each other.
        try:
            descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise PermissionError("A password is already set.") from None
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(record, file)

    def check(self, password: str) -> bool:
        stored = self._read()
        if stored is None:
            return False
        actual = _hash(password, bytes.fromhex(stored["salt"]))
        return hmac.compare_digest(actual, bytes.fromhex(stored["hash"]))

    def reset(self) -> None:
        self.path.unlink(missing_ok=True)


class LoginRequired:
    """Refuse every request that is not logged in, except the open paths.

    One gate in front of everything rather than a marker on each route, so a
    route added later is closed without anyone remembering to close it. Plain
    ASGI rather than BaseHTTPMiddleware, so streamed chat replies and their
    cancellation pass through untouched.
    """

    def __init__(self, app: ASGIApp, login: WebLogin) -> None:
        self.app = app
        self.login = login

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        if path in OPEN_PATHS or scope["session"].get("logged_in"):
            await self.app(scope, receive, send)
            return
        response: Response
        if path.startswith("/api/"):
            response = JSONResponse({"error": "Log in first."}, status_code=401)
        else:
            target = "/login" if self.login.has_password() else "/setup"
            response = RedirectResponse(target, status_code=303)
        await response(scope, receive, send)


def login_middleware(login: WebLogin) -> list[Middleware]:
    """The session first, so the gate can read it."""
    return [
        Middleware(
            SessionMiddleware,
            secret_key=login.secret_key,
            session_cookie="oris_login",
            max_age=SESSION_SECONDS,
            same_site="lax",
            https_only=True,
        ),
        Middleware(LoginRequired, login=login),
    ]


async def _password(request: Request) -> str:
    body = await request.json()
    return str(body.get("password", "")) if isinstance(body, dict) else ""


def login_routes(login: WebLogin) -> list[Route]:
    def login_page(_request: Request) -> Response:
        if not login.has_password():
            return RedirectResponse("/setup", status_code=303)
        return FileResponse(LOGIN_PAGE, media_type="text/html")

    def setup_page(_request: Request) -> Response:
        if login.has_password():
            return RedirectResponse("/login", status_code=303)
        return FileResponse(LOGIN_PAGE, media_type="text/html")

    async def log_in(request: Request) -> JSONResponse:
        if not login.check(await _password(request)):
            return JSONResponse({"error": "Wrong password."}, status_code=401)
        request.session["logged_in"] = True
        return JSONResponse({})

    async def set_up(request: Request) -> JSONResponse:
        try:
            login.set_password(await _password(request))
        except PermissionError as error:
            return JSONResponse({"error": str(error)}, status_code=409)
        except ValueError as error:
            return JSONResponse({"error": str(error)}, status_code=400)
        request.session["logged_in"] = True
        return JSONResponse({})

    def log_out(request: Request) -> JSONResponse:
        request.session.clear()
        return JSONResponse({})

    return [
        Route("/login", login_page),
        Route("/setup", setup_page),
        Route("/api/login", log_in, methods=["POST"]),
        Route("/api/setup", set_up, methods=["POST"]),
        Route("/api/logout", log_out, methods=["POST"]),
    ]
