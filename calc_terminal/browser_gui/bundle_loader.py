"""In-memory Ed25519-verified & AES-256-GCM decrypted frontend bundle loader.

Verifies the manifest signature against a pinned Ed25519 public key BEFORE
any frontend code is loaded. Aborts immediately on signature, hash, or GCM
authentication failure. Never writes decrypted JS/HTML/CSS to disk or temp dirs.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, Optional, Tuple

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .pack_frontend import build_asset_aad

# Strict CSP for encrypted bundle assets (no unsafe-eval, explicit allowances only)
STRICT_BUNDLE_CSP = (
    "default-src 'none'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self' data:; "
    "connect-src 'self' https: http://localhost:3000; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "base-uri 'none'"
)


class BundleIntegrityError(RuntimeError):
    """Raised when bundle signature verification, decryption, or hash check fails."""


def _b64url_decode(s: str) -> bytes:
    norm = str(s or "").strip().replace("-", "+").replace("_", "/")
    pad = "" if len(norm) % 4 == 0 else "=" * (4 - (len(norm) % 4))
    return base64.b64decode(norm + pad)


def _load_bundle_key(bundle_key: Optional[bytes] = None) -> bytes:
    if bundle_key is not None:
        if len(bundle_key) != 32:
            raise BundleIntegrityError("Invalid bundle key length")
        return bundle_key
    env_hex = os.environ.get("FRONTEND_BUNDLE_KEY", "").strip()
    if len(env_hex) == 64:
        try:
            return bytes.fromhex(env_hex)
        except ValueError as exc:
            raise BundleIntegrityError("Invalid FRONTEND_BUNDLE_KEY hex") from exc
    raise BundleIntegrityError("FRONTEND_BUNDLE_KEY is required to decrypt frontend bundle")


# Pinned Ed25519 PUBLIC key (safe to embed; private signing key stays outside the repo).
DEFAULT_PINNED_MANIFEST_PUBKEY = "yOqRry1KqwKhsUtbr851JPBXTwAz9fepTs19tKdjEO4"


def _load_pinned_pubkey(pinned_pubkey_b64url: Optional[str] = None) -> Ed25519PublicKey:
    raw_b64 = (
        pinned_pubkey_b64url
        or os.environ.get("FRONTEND_MANIFEST_PUBKEY", "")
        or DEFAULT_PINNED_MANIFEST_PUBKEY
    ).strip()
    if not raw_b64:
        raise BundleIntegrityError("Pinned FRONTEND_MANIFEST_PUBKEY is missing")
    try:
        pub_bytes = _b64url_decode(raw_b64)
        return Ed25519PublicKey.from_public_bytes(pub_bytes)
    except Exception as exc:
        raise BundleIntegrityError("Invalid pinned Ed25519 public key") from exc


class VerifiedBundleLoader:
    """Verifies manifest signature once at startup, then decrypts assets purely in RAM."""

    def __init__(
        self,
        dist_dir: Path,
        *,
        pinned_pubkey_b64url: Optional[str] = None,
        bundle_key: Optional[bytes] = None,
    ):
        self.dist_dir = Path(dist_dir)
        self._manifest_path = self.dist_dir / "manifest.json"
        self._sig_path = self.dist_dir / "manifest.sig"
        self._bundle_path = self.dist_dir / "bundle.enc"

        if not (self._manifest_path.is_file() and self._sig_path.is_file() and self._bundle_path.is_file()):
            raise BundleIntegrityError(f"Encrypted bundle files missing in {self.dist_dir}")

        pubkey = _load_pinned_pubkey(pinned_pubkey_b64url)
        manifest_bytes = self._manifest_path.read_bytes()
        try:
            sig_bytes = _b64url_decode(self._sig_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise BundleIntegrityError("Malformed manifest signature") from exc

        try:
            pubkey.verify(sig_bytes, manifest_bytes)
        except InvalidSignature as exc:
            raise BundleIntegrityError("Manifest Ed25519 signature verification failed — launch aborted") from exc

        try:
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except Exception as exc:
            raise BundleIntegrityError("Manifest JSON is invalid") from exc

        if manifest.get("cipher") != "AES-256-GCM" or manifest.get("sourcemap") is not False:
            raise BundleIntegrityError("Manifest security metadata check failed")

        self.build_version = str(manifest.get("buildVersion") or "")
        self.key_id = str(manifest.get("keyId") or "")
        self._assets: Dict[str, dict] = dict(manifest.get("assets") or {})
        self._aesgcm = AESGCM(_load_bundle_key(bundle_key))
        self._bundle_bytes = self._bundle_path.read_bytes()
        self._cache: Dict[str, Tuple[bytes, str]] = {}

    def has_asset(self, asset_path: str) -> bool:
        norm = asset_path.replace("\\", "/").lstrip("/")
        return norm in self._assets

    def get_asset(self, asset_path: str) -> Tuple[bytes, str]:
        """Decrypt & SHA-256 verify a single asset purely in memory."""
        norm = asset_path.replace("\\", "/").lstrip("/")
        cached = self._cache.get(norm)
        if cached is not None:
            return cached
        meta = self._assets.get(norm)
        if meta is None:
            raise FileNotFoundError(norm)

        offset = int(meta["offset"])
        enc_size = int(meta["encSize"])
        if offset < 0 or enc_size < 16 or offset + enc_size > len(self._bundle_bytes):
            raise BundleIntegrityError(f"Asset slice out of bounds: {norm}")

        ct = self._bundle_bytes[offset:offset + enc_size]
        iv = _b64url_decode(str(meta["iv"]))
        aad = build_asset_aad(norm, self.build_version, self.key_id)

        try:
            plaintext = self._aesgcm.decrypt(iv, ct, aad)
        except InvalidTag as exc:
            raise BundleIntegrityError(f"AES-GCM authentication failed for asset: {norm}") from exc

        expected_sha = str(meta.get("sha256") or "")
        if len(plaintext) != int(meta["size"]) or hashlib.sha256(plaintext).hexdigest() != expected_sha:
            raise BundleIntegrityError(f"SHA-256 integrity mismatch for asset: {norm}")

        ctype = str(meta.get("contentType") or "application/octet-stream")
        self._cache[norm] = (plaintext, ctype)
        return plaintext, ctype
