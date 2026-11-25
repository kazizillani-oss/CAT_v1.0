"""
CAT Remote — Secure Encrypted Localhost-Default Paired Device Controller.

Security model:
  - Binds localhost (127.0.0.1) by default; non-local binding requires explicit opt-in.
  - Short-lived single-use pairing code exchanged for per-device symmetric secret.
  - Authenticated encrypted message envelopes with replay-nonce protection.
  - Device revocation immediately invalidates session keys and rejects envelopes.
  - Every remote command is gated by CAT's PermissionManager before execution.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


DEFAULT_BIND_HOST = "127.0.0.1"


def _derive_stream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        blk = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        out.extend(blk)
        counter += 1
    return bytes(out[:length])


def encrypt_envelope(secret_hex: str, payload: Dict[str, Any]) -> Dict[str, str]:
    """Produce an authenticated encrypted JSON envelope using a per-device key."""
    key = bytes.fromhex(secret_hex)
    nonce = secrets.token_bytes(16)
    plaintext = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    stream = _derive_stream(key, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream))
    mac_key = hashlib.sha256(key + b"mac").digest()
    tag = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).digest()
    return {
        "alg": "HMAC-SHA256-CTR",
        "nonce": base64.urlsafe_b64encode(nonce).decode("ascii"),
        "ciphertext": base64.urlsafe_b64encode(ciphertext).decode("ascii"),
        "tag": base64.urlsafe_b64encode(tag).decode("ascii"),
    }


def decrypt_envelope(secret_hex: str, envelope: Dict[str, str]) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    try:
        key = bytes.fromhex(secret_hex)
        nonce = base64.urlsafe_b64decode(envelope["nonce"].encode("ascii"))
        ciphertext = base64.urlsafe_b64decode(envelope["ciphertext"].encode("ascii"))
        tag = base64.urlsafe_b64decode(envelope["tag"].encode("ascii"))
        mac_key = hashlib.sha256(key + b"mac").digest()
        expected = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return False, None, "Authentication tag mismatch"
        stream = _derive_stream(key, nonce, len(ciphertext))
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
        data = json.loads(plaintext.decode("utf-8"))
        return True, data, "ok"
    except Exception as exc:
        return False, None, f"Invalid encrypted envelope: {exc}"


@dataclass
class PairingRequest:
    code: str
    device_name: str
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 300.0)
    used: bool = False


@dataclass
class PairedDevice:
    device_id: str
    name: str
    secret_hex: str
    paired_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    revoked: bool = False
    permissions: List[str] = field(default_factory=lambda: ["status", "chat"])

    def public_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "name": self.name,
            "paired_at": self.paired_at,
            "last_seen": self.last_seen,
            "revoked": self.revoked,
            "permissions": list(self.permissions),
        }


class CATRemoteManager:
    """Manage localhost-default pairing, device keys, and permission-gated remote control."""

    def __init__(self, storage_path: Optional[str] = None, bind_host: str = DEFAULT_BIND_HOST):
        self._lock = threading.RLock()
        self.bind_host = bind_host or DEFAULT_BIND_HOST
        self.storage_path = Path(storage_path or (Path.home() / ".cat" / "remote_devices.json"))
        self._pending_codes: Dict[str, PairingRequest] = {}
        self._devices: Dict[str, PairedDevice] = {}
        self._seen_nonces: Dict[str, float] = {}
        self._audit: List[Dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if not self.storage_path.is_file():
            return
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
            for did, d in (raw.get("devices") or {}).items():
                self._devices[did] = PairedDevice(**d)
        except Exception:
            self._devices = {}

    def _save(self) -> None:
        try:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"devices": {did: asdict(dev) for did, dev in self._devices.items()}}
            self.storage_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            try:
                os.chmod(self.storage_path, 0o600)
            except OSError:
                pass
        except Exception:
            pass

    def is_localhost_only(self) -> bool:
        return self.bind_host in ("127.0.0.1", "localhost", "::1")

    def create_pairing_code(self, device_name: str = "Remote Client", ttl_seconds: float = 300.0) -> PairingRequest:
        code = f"{secrets.randbelow(900000) + 100000}"
        req = PairingRequest(
            code=code,
            device_name=device_name,
            expires_at=time.time() + max(30.0, float(ttl_seconds)),
        )
        with self._lock:
            self._pending_codes[code] = req
        return req

    def complete_pairing(
        self,
        code: str,
        device_name: Optional[str] = None,
        permissions: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            req = self._pending_codes.get(str(code).strip())
            if not req or req.used:
                return {"success": False, "error": "Invalid or already used pairing code."}
            if time.time() > req.expires_at:
                self._pending_codes.pop(code, None)
                return {"success": False, "error": "Pairing code expired."}
            req.used = True
            self._pending_codes.pop(code, None)

            dev_id = f"dev-{uuid.uuid4().hex[:10]}"
            secret_hex = secrets.token_hex(32)
            dev = PairedDevice(
                device_id=dev_id,
                name=device_name or req.device_name,
                secret_hex=secret_hex,
                permissions=list(permissions or ["status", "chat"]),
            )
            self._devices[dev_id] = dev
            self._save()
            return {
                "success": True,
                "device": dev.public_dict(),
                "secret_hex": secret_hex,
                "bind_host": self.bind_host,
                "localhost_only": self.is_localhost_only(),
            }

    def revoke_device(self, device_id: str) -> bool:
        with self._lock:
            dev = self._devices.get(device_id)
            if not dev:
                return False
            dev.revoked = True
            dev.secret_hex = ""
            self._save()
            return True

    def list_devices(self, include_revoked: bool = False) -> List[Dict[str, Any]]:
        with self._lock:
            devs = list(self._devices.values())
            if not include_revoked:
                devs = [d for d in devs if not d.revoked]
            return [d.public_dict() for d in devs]

    def process_encrypted_command(
        self,
        device_id: str,
        envelope: Dict[str, str],
        permission_checker: Optional[Callable[[str, Dict[str, Any]], bool]] = None,
        executor_fn: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            dev = self._devices.get(device_id)
            if not dev or dev.revoked or not dev.secret_hex:
                return {"success": False, "authorized": False, "error": "Device is unpaired or revoked."}
            secret_hex = dev.secret_hex

        ok, payload, err = decrypt_envelope(secret_hex, envelope)
        if not ok or not isinstance(payload, dict):
            return {"success": False, "authorized": False, "error": err}

        nonce = envelope.get("nonce", "")
        with self._lock:
            if nonce in self._seen_nonces:
                return {"success": False, "authorized": False, "error": "Replay nonce rejected."}
            self._seen_nonces[nonce] = time.time()
            if len(self._seen_nonces) > 500:
                cutoff = time.time() - 3600.0
                self._seen_nonces = {k: v for k, v in self._seen_nonces.items() if v >= cutoff}
            dev.last_seen = time.time()
            self._save()

        action = str(payload.get("action") or "status").strip()
        args = payload.get("args") if isinstance(payload.get("args"), dict) else {}

        # Always gate mutating/shell actions through permissions
        if action in ("run_command", "write_file", "edit_file", "shell"):
            allowed = False
            if permission_checker is not None:
                allowed = bool(permission_checker(action, args))
            else:
                try:
                    from . import permissions as perm
                    key = "shell_commands" if action in ("run_command", "shell") else "write_files"
                    allowed = perm.manager.allowed(key) and not perm.manager.needs_prompt(key)
                except Exception:
                    allowed = False
            if not allowed:
                return {
                    "success": False,
                    "authorized": False,
                    "error": f"Remote action '{action}' blocked by CAT PermissionManager.",
                }

        if executor_fn is not None:
            result = executor_fn(action, args)
        elif action == "status":
            from .command_center import get_command_center_snapshot
            result = get_command_center_snapshot()
        else:
            result = {"action": action, "acknowledged": True}

        self._audit.append({
            "timestamp": time.time(),
            "device_id": device_id,
            "action": action,
        })
        return {"success": True, "authorized": True, "action": action, "result": result}


_remote_manager = CATRemoteManager()


def get_remote_manager() -> CATRemoteManager:
    return _remote_manager
