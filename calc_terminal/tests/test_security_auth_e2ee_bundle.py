"""Tests for native host-shell auth bridge allowlist, PKCE host flow,
remote-debug flag stripping, and encrypted/Ed25519-signed frontend bundle."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from calc_terminal.browser_gui.auth_bridge import (
    ALLOWED_PROVIDERS,
    AuthBridgeGuard,
    HostOAuthController,
    KeychainVault,
)
from calc_terminal.browser_gui.bundle_loader import (
    STRICT_BUNDLE_CSP,
    BundleIntegrityError,
    VerifiedBundleLoader,
)
from calc_terminal.browser_gui.pack_frontend import pack_frontend_bundle
from calc_terminal.browser_gui.platform_shell import _strip_debug_flags
from calc_terminal.browser_gui.shell_ui import make_cat_protocol_handler


def test_ipc_bridge_allowlist_and_frame_origin_guards():
    seen = []
    guard = AuthBridgeGuard(
        allowed_origins={"cat://localhost", "http://localhost:3000"},
        on_start=lambda p: (seen.append(p) or {"started": True, "provider": p, "access_token": "SECRET_DROP"}),
        on_get_summary=lambda: {
            "authenticated": True,
            "displayHandle": "@ada",
            "provider": "google",
            "refresh_token": "SECRET_DROP",
        },
        on_logout=lambda: {"authenticated": False, "code": "SECRET_DROP"},
    )

    for prov in sorted(ALLOWED_PROVIDERS):
        res = guard.dispatch(
            {"method": "auth.start", "args": {"provider": prov}},
            caller_origin="cat://localhost",
            is_top_frame=True,
        )
        assert res.ok is True
        assert "access_token" not in res.data

    # Summary & logout strip sensitive keys cleanly
    summ = guard.dispatch(
        {"method": "auth.getSessionSummary", "args": {}},
        caller_origin="http://localhost:3000",
        is_top_frame=True,
    )
    assert summ.ok is True and summ.data == {"authenticated": True, "displayHandle": "@ada", "provider": "google"}

    out = guard.dispatch(
        {"method": "auth.logout", "args": {}},
        caller_origin="cat://localhost",
        is_top_frame=True,
    )
    assert out.ok is True and "code" not in out.data

    # Reject unknown method
    assert guard.dispatch({"method": "shell.exec", "args": {}}, caller_origin="cat://localhost", is_top_frame=True).ok is False
    # Reject unknown provider
    assert guard.dispatch({"method": "auth.start", "args": {"provider": "evil"}}, caller_origin="cat://localhost", is_top_frame=True).ok is False
    # Reject unexpected extra args
    assert guard.dispatch({"method": "auth.start", "args": {"provider": "google", "extra": 1}}, caller_origin="cat://localhost", is_top_frame=True).ok is False
    # Reject origin mismatch
    r_bad_origin = guard.dispatch({"method": "auth.getSessionSummary", "args": {}}, caller_origin="https://evil.example", is_top_frame=True)
    assert r_bad_origin.ok is False and r_bad_origin.error == "origin_mismatch"
    # Reject non-top-frame (iframe)
    r_iframe = guard.dispatch({"method": "auth.getSessionSummary", "args": {}}, caller_origin="cat://localhost", is_top_frame=False)
    assert r_iframe.ok is False and r_iframe.error == "non_top_frame_rejected"


def test_host_oauth_pkce_state_and_no_token_exposure():
    vault = KeychainVault(service="cat-browser-test-suite")
    vault._keyring = lambda: None  # isolate strictly to in-memory vault in test
    ctrl = HostOAuthController(app_base_url="http://localhost:3000", vault=vault)
    state, challenge, nonce = ctrl.begin_pkce_flow("google")
    assert len(state) >= 24 and len(challenge) >= 32 and len(nonce) >= 24
    # Wrong state fails
    assert ctrl.validate_loopback_callback(state="wrong", provider="google", code="c1") is False
    # Replay fails after consumption
    state2, _, _ = ctrl.begin_pkce_flow("github")
    assert ctrl.validate_loopback_callback(state=state2, provider="github", code="c2") is True
    assert ctrl.validate_loopback_callback(state=state2, provider="github", code="c2") is False
    # Summary contains zero secrets even after session saved
    ctrl.set_session_from_host(session_token="opaque-sid-secret", display_handle="@cat", provider="github")
    summ = ctrl.get_session_summary()
    assert summ == {"authenticated": True, "displayHandle": "@cat", "provider": "github"}


def test_strip_remote_debugging_flags():
    cleaned = _strip_debug_flags(
        "--disable-extensions --remote-debugging-port=9222 --remote-debugging-pipe --inspect=0.0.0.0:9229 --js-flags=--max-old-space-size=384"
    )
    assert "--remote-debugging" not in cleaned
    assert "--inspect" not in cleaned
    assert "--disable-extensions" in cleaned
    assert "--js-flags=--max-old-space-size=384" in cleaned


def test_encrypted_frontend_bundle_decrypt_and_tamper_rejection(tmp_path: Path):
    priv = Ed25519PrivateKey.generate()
    bundle_key = os.urandom(32)
    assets = {
        "shell.html": b"<!doctype html><!-- debug --><html><body><p>Hello CAT</p></body></html>\n//# sourceMappingURL=shell.map",
        "app.js": b"// dev comment\nconsole.log('ok');\n//# sourceMappingURL=app.js.map",
        "app.js.map": b'{"mappings":"AAAA"}',
    }
    bp, mp, sp, pub_b64 = pack_frontend_bundle(
        assets,
        out_dir=tmp_path,
        bundle_key=bundle_key,
        signing_private_key=priv,
        build_version="v1.0.3ab-test",
        key_id="k1",
    )
    # Plaintext JS/HTML/sourcemap must NOT exist on disk in dist dir
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bundle.enc", "manifest.json", "manifest.sig"]
    assert b"Hello CAT" not in bp.read_bytes()
    assert b"app.js.map" not in mp.read_bytes()

    loader = VerifiedBundleLoader(tmp_path, pinned_pubkey_b64url=pub_b64, bundle_key=bundle_key)
    assert not loader.has_asset("app.js.map")
    raw_html, ctype = loader.get_asset("shell.html")
    assert b"Hello CAT" in raw_html and b"sourceMappingURL" not in raw_html and b"<!-- debug -->" not in raw_html
    assert ctype == "text/html"

    # Protocol handler serves decrypted HTML in memory with strict CSP (no unsafe-eval)
    captured = {}
    handler = make_cat_protocol_handler(bundle_loader=loader)
    handler("GET", "cat://localhost/shell.html", [], b"", lambda st, hdrs, body: captured.update(st=st, hdrs=dict(hdrs), body=body))
    assert captured["st"] == 200
    assert b"Hello CAT" in captured["body"]
    csp = captured["hdrs"]["Content-Security-Policy"]
    assert "default-src 'none'" in csp and "unsafe-eval" not in csp
    assert csp == STRICT_BUNDLE_CSP

    # 1. Tampered manifest signature MUST abort load
    sp_orig = sp.read_text(encoding="utf-8")
    sp.write_text(("A" if sp_orig[0] != "A" else "B") + sp_orig[1:], encoding="utf-8")
    with pytest.raises(BundleIntegrityError, match="signature"):
        VerifiedBundleLoader(tmp_path, pinned_pubkey_b64url=pub_b64, bundle_key=bundle_key)
    sp.write_text(sp_orig, encoding="utf-8")

    # 2. Tampered bundle ciphertext MUST abort asset decryption (GCM tag failure)
    import json
    manifest_obj = json.loads(mp.read_text(encoding="utf-8"))
    sh_off = manifest_obj["assets"]["shell.html"]["offset"]
    raw_b = bytearray(bp.read_bytes())
    raw_b[sh_off] ^= 0xFF
    bp.write_bytes(bytes(raw_b))
    loader_bad = VerifiedBundleLoader(tmp_path, pinned_pubkey_b64url=pub_b64, bundle_key=bundle_key)
    with pytest.raises(BundleIntegrityError, match="AES-GCM|SHA-256"):
        loader_bad.get_asset("shell.html")

    # 3. Wrong pinned public key MUST abort load
    other_pub = Ed25519PrivateKey.generate().public_key()
    import base64
    from cryptography.hazmat.primitives import serialization
    wrong_b64 = base64.urlsafe_b64encode(other_pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).rstrip(b"=").decode("ascii")
    with pytest.raises(BundleIntegrityError, match="signature"):
        VerifiedBundleLoader(tmp_path, pinned_pubkey_b64url=wrong_b64, bundle_key=bundle_key)
