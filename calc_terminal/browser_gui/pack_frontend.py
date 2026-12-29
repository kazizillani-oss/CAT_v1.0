"""Build-time packer for CAT Browser's encrypted & integrity-verified frontend bundle.

IMPORTANT SECURITY LIMIT:
Any UI executed by a web engine must eventually be decrypted in RAM to render.
This module provides encryption at rest, tamper-evident integrity verification,
source-map stripping, and minification — paired with host-side DevTools lockdown.

Outputs (in `--out-dir`, default `calc_terminal/browser_gui/dist`):
- `bundle.enc`    — Concatenated AES-256-GCM ciphertexts (unique 12-byte random IV
                    per asset, AAD binding `assetPath`, `buildVersion`, and `keyId`).
- `manifest.json` — Asset metadata (`sha256` of plaintext, `size`, `encSize`, `iv`,
                    `offset`, `contentType`, `buildVersion`, `keyId`, `sourcemap: false`).
- `manifest.sig`  — Base64url Ed25519 signature over the exact `manifest.json` bytes.

The Ed25519 signing private key MUST live OUTSIDE the repository (e.g.
`~/.cat_signing/frontend_manifest_ed25519.pem`). Never commit private keys.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SOURCEMAP_RE = re.compile(r"(?m)^\s*(?://[#@]\s*sourceMappingURL=.*|/\*[#@]\s*sourceMappingURL=.*?\*/)\s*$")
_HTML_COMMENT_RE = re.compile(r"<!--(?!\[if).*?-->", re.S)
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def build_asset_aad(asset_path: str, build_version: str, key_id: str) -> bytes:
    """Canonical AAD binding asset path, build version, and key ID."""
    canonical = json.dumps(
        {"assetPath": asset_path, "buildVersion": build_version, "keyId": key_id},
        sort_keys=True,
        separators=(",", ":"),
    )
    return canonical.encode("utf-8")


def strip_sourcemaps_and_minify(asset_path: str, raw: bytes) -> bytes:
    """Strip sourcemap directives/debug comments and minify HTML/CSS/JS assets."""
    ext = Path(asset_path).suffix.lower()
    if ext not in (".html", ".css", ".js", ".mjs"):
        return raw
    text = raw.decode("utf-8", errors="replace")
    text = _SOURCEMAP_RE.sub("", text)
    if ext == ".html":
        text = _HTML_COMMENT_RE.sub("", text)
        text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    elif ext == ".css":
        text = _CSS_COMMENT_RE.sub("", text)
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"\s*([{};:,>])\s*", r"\1", text).strip()
    elif ext in (".js", ".mjs"):
        text = "\n".join(line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("//"))
    return text.encode("utf-8")


def generate_ed25519_keypair(priv_out: Path, pub_out: Optional[Path] = None) -> Tuple[str, str]:
    """Generate a new Ed25519 signing keypair (save private key OUTSIDE the repo!)."""
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_raw = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    pub_b64 = b64url(pub_raw)
    priv_out.parent.mkdir(parents=True, exist_ok=True)
    priv_out.write_bytes(priv_pem)
    try:
        os.chmod(priv_out, 0o600)
    except OSError:
        pass
    if pub_out is not None:
        pub_out.parent.mkdir(parents=True, exist_ok=True)
        pub_out.write_text(pub_b64, encoding="utf-8")
    return str(priv_out), pub_b64


def pack_frontend_bundle(
    assets: Dict[str, bytes],
    *,
    out_dir: Path,
    bundle_key: bytes,
    signing_private_key: Ed25519PrivateKey,
    build_version: Optional[str] = None,
    key_id: str = "cat-bundle-v1",
) -> Tuple[Path, Path, Path, str]:
    """Encrypt assets into `bundle.enc` and sign `manifest.json` with Ed25519.

    Returns `(bundle_path, manifest_path, sig_path, pubkey_b64url)`.
    """
    if len(bundle_key) != 32:
        raise ValueError("bundle_key must be exactly 32 bytes (256-bit AES-GCM key)")

    out_dir.mkdir(parents=True, exist_ok=True)
    version = build_version or time.strftime("v%Y%m%d%H%M%S", time.gmtime())
    aesgcm = AESGCM(bundle_key)

    bundle_chunks = bytearray()
    manifest_assets: Dict[str, Dict[str, object]] = {}

    for raw_name in sorted(assets.keys()):
        name = raw_name.replace("\\", "/").lstrip("/")
        if name.lower().endswith(".map"):
            # Never pack source maps into production encrypted bundles
            continue
        plaintext = strip_sourcemaps_and_minify(name, assets[raw_name])
        iv = os.urandom(12)
        aad = build_asset_aad(name, version, key_id)
        ct = aesgcm.encrypt(iv, plaintext, aad)
        offset = len(bundle_chunks)
        bundle_chunks.extend(ct)
        ctype, _ = mimetypes.guess_type(name)
        manifest_assets[name] = {
            "sha256": hashlib.sha256(plaintext).hexdigest(),
            "size": len(plaintext),
            "encSize": len(ct),
            "offset": offset,
            "iv": b64url(iv),
            "contentType": ctype or "application/octet-stream",
        }

    manifest = {
        "schemaVersion": 1,
        "buildVersion": version,
        "keyId": key_id,
        "cipher": "AES-256-GCM",
        "sourcemap": False,
        "assets": manifest_assets,
    }
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    signature = signing_private_key.sign(manifest_bytes)
    pub_raw = signing_private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )

    bundle_path = out_dir / "bundle.enc"
    manifest_path = out_dir / "manifest.json"
    sig_path = out_dir / "manifest.sig"

    bundle_path.write_bytes(bytes(bundle_chunks))
    manifest_path.write_bytes(manifest_bytes)
    sig_path.write_text(b64url(signature), encoding="utf-8")
    return bundle_path, manifest_path, sig_path, b64url(pub_raw)


def collect_browser_frontend_assets() -> Dict[str, bytes]:
    """Collect CAT Browser shell HTML, retro error pages, and static assets (no .map files)."""
    from .error_pages import ERROR_PAGE_MAP
    from .shell_ui import PKG_DIR, SHELL_HTML

    assets: Dict[str, bytes] = {
        "shell.html": SHELL_HTML.encode("utf-8"),
        "newtab.html": SHELL_HTML.encode("utf-8"),
    }
    for name, html_str in ERROR_PAGE_MAP.items():
        assets[name] = html_str.encode("utf-8")
    for src_name, dst_name in (
        ("cat_browser_wallpaper.png", "wallpaper.png"),
        ("cat_browser.png", "logo.png"),
        ("cat_browser.ico", "favicon.ico"),
    ):
        p = PKG_DIR / src_name
        if p.is_file():
            assets[dst_name] = p.read_bytes()
    return assets


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pack & Ed25519-sign encrypted CAT Browser frontend bundle")
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent / "dist"))
    ap.add_argument("--key-id", default=os.environ.get("FRONTEND_BUNDLE_KEY_ID", "cat-bundle-v1"))
    ap.add_argument("--signing-key", default="", help="Path to Ed25519 private key PEM (stored OUTSIDE repo)")
    ap.add_argument("--gen-keypair", default="", help="Generate a new Ed25519 private key PEM outside the repo and exit")
    ap.add_argument("--build-version", default="")
    args = ap.parse_args(argv)

    if args.gen_keypair:
        priv_path, pub_b64 = generate_ed25519_keypair(Path(args.gen_keypair).expanduser())
        print(f"Generated private key: {priv_path}")
        print(f"FRONTEND_MANIFEST_PUBKEY={pub_b64}")
        return 0

    raw_key = os.environ.get("FRONTEND_BUNDLE_KEY", "").strip()
    if len(raw_key) == 64:
        bundle_key = bytes.fromhex(raw_key)
    else:
        bundle_key = os.urandom(32)
        print("Generated ephemeral FRONTEND_BUNDLE_KEY (hex):", bundle_key.hex())

    key_path = Path(args.signing_key).expanduser() if args.signing_key else None
    if key_path is None or not key_path.is_file():
        raise SystemExit("ERROR: pass --signing-key /path/outside/repo/frontend_manifest_ed25519.pem")

    priv = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    if not isinstance(priv, Ed25519PrivateKey):
        raise SystemExit("ERROR: signing key must be Ed25519")

    assets = collect_browser_frontend_assets()
    bp, mp, sp, pub = pack_frontend_bundle(
        assets,
        out_dir=Path(args.out_dir),
        bundle_key=bundle_key,
        signing_private_key=priv,
        build_version=args.build_version or None,
        key_id=args.key_id,
    )
    print(f"Packed {len(assets)} assets -> {bp}")
    print(f"Manifest: {mp} | Signature: {sp}")
    print(f"FRONTEND_MANIFEST_PUBKEY={pub}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
