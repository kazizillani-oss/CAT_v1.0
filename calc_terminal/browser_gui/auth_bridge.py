"""Native host-shell authentication boundary & minimal allowlisted IPC bridge.

Security guarantees:
- OAuth 2.0 / OIDC flows execute inside the native host process (system browser
  or isolated auth-only window + ephemeral loopback callback), NEVER inside the
  main web frontend's JavaScript.
- Authorization codes, PKCE `code_verifier`, `state`, `nonce`, access tokens,
  and refresh tokens stay strictly inside Python / OS keychain (keyring) —
  never exposed to `window`, `localStorage`, `sessionStorage`, or DOM globals.
- Minimal frozen allowlisted IPC surface exposed to page JS:
    - `auth.start(provider)` (`google` | `github` | `microsoft` | `apple` | `meta`)
    - `auth.getSessionSummary()` (opaque status & non-sensitive display handle only)
    - `auth.logout()`
- Rejects unknown methods, unknown providers, unexpected payload keys, caller
  origin mismatches, and non-top-frame requests.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import http.server
import json
import os
import secrets
import threading
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass
from typing import Any, Callable, Dict, FrozenSet, Optional, Set, Tuple

ALLOWED_PROVIDERS: FrozenSet[str] = frozenset({"google", "github", "microsoft", "apple", "meta"})
ALLOWED_BRIDGE_METHODS: FrozenSet[str] = frozenset({
    "auth.start",
    "auth.getSessionSummary",
    "auth.logout",
})

_KEYCHAIN_SERVICE = "cat-browser-fomoji-auth"

# Tiny frozen bridge script injected before page JS (contains ZERO secrets or tokens).
HOST_AUTH_BRIDGE_JS = r"""
(function () {
  if (window.catAuth) return;
  function _send(method, args) {
    var payload = {
      cmd: "auth_bridge",
      method: method,
      args: args || {},
      origin: String(window.location && window.location.origin || ""),
      isTopFrame: (function () { try { return window.top === window.self; } catch (_) { return false; } })()
    };
    if (window.ipc && typeof window.ipc.postMessage === "function") {
      window.ipc.postMessage(JSON.stringify(payload));
    }
  }
  var bridge = Object.freeze({
    start: function (provider) { _send("auth.start", { provider: String(provider || "") }); },
    getSessionSummary: function () { _send("auth.getSessionSummary", {}); },
    logout: function () { _send("auth.logout", {}); }
  });
  Object.defineProperty(window, "catAuth", { value: bridge, writable: false, configurable: false });
})();
"""


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _normalize_origin(raw: str) -> str:
    s = str(raw or "").strip().lower().rstrip("/")
    if not s:
        return ""
    if s in ("cat://localhost", "http://cat.localhost", "https://cat.localhost"):
        return "cat://localhost"
    try:
        p = urllib.parse.urlsplit(s)
        if not p.scheme or not p.hostname:
            return ""
        host = p.hostname.lower()
        if host == "cat.localhost" and p.scheme in ("http", "https"):
            return "cat://localhost"
        port = f":{p.port}" if p.port else ""
        return f"{p.scheme}://{host}{port}"
    except ValueError:
        return ""


class KeychainVault:
    """Stores OAuth tokens and opaque session handles in OS keychain (with memory fallback)."""

    def __init__(self, service: str = _KEYCHAIN_SERVICE):
        self._service = service
        self._mem: Dict[str, str] = {}

    def _keyring(self):
        try:
            import keyring  # type: ignore
            return keyring
        except Exception:
            return None

    def set_secret(self, key: str, value: str) -> None:
        self._mem[key] = value
        kr = self._keyring()
        if kr is not None:
            try:
                kr.set_password(self._service, key, value)
            except Exception:
                pass

    def get_secret(self, key: str) -> Optional[str]:
        if key in self._mem:
            return self._mem[key]
        kr = self._keyring()
        if kr is not None:
            try:
                val = kr.get_password(self._service, key)
                if val is not None:
                    self._mem[key] = val
                    return val
            except Exception:
                pass
        return None

    def delete_secret(self, key: str) -> None:
        self._mem.pop(key, None)
        kr = self._keyring()
        if kr is not None:
            try:
                kr.delete_password(self._service, key)
            except Exception:
                pass

    def clear_all(self) -> None:
        for k in list(self._mem.keys()):
            self.delete_secret(k)
        for k in ("session_token", "access_token", "refresh_token", "session_summary"):
            self.delete_secret(k)


@dataclass
class BridgeResult:
    ok: bool
    status: int
    data: Dict[str, Any]
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"ok": self.ok, "status": self.status}
        if self.ok:
            out["data"] = self.data
        else:
            out["error"] = self.error or "forbidden"
        return out


class AuthBridgeGuard:
    """Strict allowlist gatekeeper for frontend -> host auth IPC calls."""

    def __init__(
        self,
        *,
        allowed_origins: Optional[Set[str]] = None,
        on_start: Optional[Callable[[str], Dict[str, Any]]] = None,
        on_get_summary: Optional[Callable[[], Dict[str, Any]]] = None,
        on_logout: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        app_base = os.environ.get("APP_BASE_URL", os.environ.get("FOMOJI_URL", "http://localhost:3000"))
        defaults = {"cat://localhost", _normalize_origin(app_base)}
        self._allowed_origins = {_normalize_origin(o) for o in (allowed_origins or defaults) if _normalize_origin(o)}
        self._on_start = on_start
        self._on_get_summary = on_get_summary
        self._on_logout = on_logout

    def dispatch(
        self,
        payload: Dict[str, Any],
        *,
        caller_origin: str,
        is_top_frame: bool,
    ) -> BridgeResult:
        # 1. Reject non-top-frame (iframe) callers
        if is_top_frame is not True:
            return BridgeResult(False, 403, {}, "non_top_frame_rejected")

        # 2. Reject caller origin mismatch
        norm_origin = _normalize_origin(caller_origin)
        if not norm_origin or norm_origin not in self._allowed_origins:
            return BridgeResult(False, 403, {}, "origin_mismatch")

        if not isinstance(payload, dict):
            return BridgeResult(False, 400, {}, "invalid_payload")

        # 3. Strict method allowlist
        method = payload.get("method")
        if method not in ALLOWED_BRIDGE_METHODS:
            return BridgeResult(False, 403, {}, "unknown_bridge_method")

        args = payload.get("args") or {}
        if not isinstance(args, dict):
            return BridgeResult(False, 400, {}, "invalid_args")

        if method == "auth.start":
            if set(args.keys()) != {"provider"}:
                return BridgeResult(False, 400, {}, "invalid_args")
            provider = str(args.get("provider") or "").strip().lower()
            if provider not in ALLOWED_PROVIDERS:
                return BridgeResult(False, 400, {}, "invalid_provider")
            data = self._on_start(provider) if self._on_start else {"started": True, "provider": provider}
            return BridgeResult(True, 200, _strip_sensitive_fields(data))

        if method == "auth.getSessionSummary":
            if args:
                return BridgeResult(False, 400, {}, "unexpected_args")
            raw = self._on_get_summary() if self._on_get_summary else {"authenticated": False, "displayHandle": None, "provider": None}
            return BridgeResult(True, 200, _strip_sensitive_fields(raw))

        if method == "auth.logout":
            if args:
                return BridgeResult(False, 400, {}, "unexpected_args")
            raw = self._on_logout() if self._on_logout else {"authenticated": False}
            return BridgeResult(True, 200, _strip_sensitive_fields(raw))

        return BridgeResult(False, 403, {}, "unknown_bridge_method")


_SENSITIVE_KEYS = frozenset({
    "code",
    "state",
    "nonce",
    "code_verifier",
    "codeVerifier",
    "access_token",
    "accessToken",
    "refresh_token",
    "refreshToken",
    "id_token",
    "idToken",
    "connectorToken",
    "token",
    "secret",
    "client_secret",
})


def _strip_sensitive_fields(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    clean: Dict[str, Any] = {}
    for k, v in data.items():
        if k in _SENSITIVE_KEYS:
            continue
        if isinstance(v, dict):
            clean[k] = _strip_sensitive_fields(v)
        else:
            clean[k] = v
    return clean


class HostOAuthController:
    """Executes OAuth/OIDC outside page JS using system browser + loopback callback."""

    def __init__(self, *, app_base_url: Optional[str] = None, vault: Optional[KeychainVault] = None):
        self.app_base_url = (app_base_url or os.environ.get("APP_BASE_URL") or os.environ.get("FOMOJI_URL") or "http://localhost:3000").rstrip("/")
        self.vault = vault or KeychainVault()
        self._pending_state: Optional[str] = None
        self._pending_verifier: Optional[str] = None
        self._pending_nonce: Optional[str] = None
        self._pending_provider: Optional[str] = None
        self._lock = threading.Lock()
        self._summary: Dict[str, Any] = {
            "authenticated": False,
            "displayHandle": None,
            "provider": None,
        }

    def begin_pkce_flow(self, provider: str) -> Tuple[str, str, str]:
        """Generate PKCE S256 verifier/challenge, state, and nonce inside the host process."""
        if provider not in ALLOWED_PROVIDERS:
            raise ValueError(f"Unsupported provider: {provider}")
        verifier = _b64url(os.urandom(32))
        challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
        state = _b64url(os.urandom(24))
        nonce = _b64url(os.urandom(24))
        with self._lock:
            self._pending_provider = provider
            self._pending_state = state
            self._pending_verifier = verifier
            self._pending_nonce = nonce
        return state, challenge, nonce

    def validate_loopback_callback(self, *, state: str, provider: str, code: Optional[str] = None) -> bool:
        """Constant-time state & provider check; consumes state immediately (one-time use)."""
        with self._lock:
            expected_state = self._pending_state
            expected_provider = self._pending_provider
            self._pending_state = None
            self._pending_verifier = None
            self._pending_nonce = None
            self._pending_provider = None
        if not expected_state or not state or not hmac.compare_digest(expected_state, str(state)):
            return False
        if expected_provider != provider:
            return False
        if code:
            # Never pass code to web JS; keep strictly inside host memory/keychain
            self.vault.set_secret("last_auth_code_sha256", hashlib.sha256(code.encode("utf-8")).hexdigest())
        return True

    def start_system_browser_login(self, provider: str, *, open_browser: bool = True, timeout: float = 180.0) -> Dict[str, Any]:
        """Open system browser to backend `/api/auth/:provider/start` (host boundary)."""
        if provider not in ALLOWED_PROVIDERS:
            raise ValueError(f"Unsupported provider: {provider}")
        state, _challenge, _nonce = self.begin_pkce_flow(provider)
        start_url = f"{self.app_base_url}/api/auth/{urllib.parse.quote(provider)}/start?host_state={urllib.parse.quote(state)}"
        if open_browser:
            try:
                webbrowser.open(start_url, new=2)
            except Exception:
                pass
        return {"started": True, "provider": provider}

    def start_ephemeral_loopback_server(
        self,
        provider: str,
        *,
        on_complete: Optional[Callable[[bool], None]] = None,
        timeout: float = 180.0,
    ) -> Tuple[str, threading.Thread]:
        """Bind a single-use `127.0.0.1:0` callback server for native OAuth completion."""
        ctrl = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002
                return

            def do_GET(self):
                parsed = urllib.parse.urlsplit(self.path)
                if parsed.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                q = urllib.parse.parse_qs(parsed.query)
                st = (q.get("state") or [""])[0]
                code = (q.get("code") or [""])[0]
                ok = ctrl.validate_loopback_callback(state=st, provider=provider, code=code or None)
                self.send_response(200 if ok else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                msg = b"Authentication complete. You may close this window." if ok else b"Invalid or expired auth state."
                self.wfile.write(b"<!doctype html><meta charset='utf-8'><title>CAT Auth</title><body style='background:#0b0e14;color:#eef1f6;font-family:sans-serif;text-align:center;padding:60px'>" + msg + b"</body>")
                if on_complete:
                    try:
                        on_complete(ok)
                    except Exception:
                        pass

        srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        srv.timeout = float(timeout)
        port = srv.server_address[1]

        def _serve_once():
            try:
                srv.handle_request()
            finally:
                try:
                    srv.server_close()
                except Exception:
                    pass

        th = threading.Thread(target=_serve_once, daemon=True, name=f"cat-oauth-cb-{provider}")
        th.start()
        return f"http://127.0.0.1:{port}/callback", th

    def set_session_from_host(self, *, session_token: str, display_handle: str, provider: str) -> None:
        """Persist opaque session handle in OS keychain and expose ONLY display summary."""
        self.vault.set_secret("session_token", session_token)
        self._summary = {
            "authenticated": True,
            "displayHandle": str(display_handle or "User"),
            "provider": str(provider or ""),
        }

    def get_session_summary(self) -> Dict[str, Any]:
        """Return ONLY opaque session status and non-sensitive display handle."""
        return dict(self._summary)

    def logout(self) -> Dict[str, Any]:
        """Clear OS keychain secrets and notify backend `/api/auth/logout`."""
        tok = self.vault.get_secret("session_token")
        if tok:
            try:
                req = urllib.request.Request(
                    f"{self.app_base_url}/api/auth/logout",
                    method="POST",
                    headers={"Cookie": f"fomoji.sid={tok}"},
                )
                with urllib.request.urlopen(req, timeout=3):
                    pass
            except Exception:
                pass
        self.vault.clear_all()
        self._summary = {"authenticated": False, "displayHandle": None, "provider": None}
        return self.get_session_summary()
