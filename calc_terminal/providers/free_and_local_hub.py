"""CAT CLI — Verified Free Cloud & Live Local Daemon Hub.

Provides fast, non-blocking detection of running local inference daemons
(Ollama, LM Studio, llama.cpp, vLLM, Jan, KoboldCpp, LocalAI, SGLang,
Aphrodite, Text Generation WebUI, GPT4All, TabbyAPI, ExLlamaV2, Docker Model
Runner, MLX-LM, Lemonade, Ramalama) plus live model-catalog refresh and
optional completion verification for trusted free no-API-key cloud endpoints
(Kilo Gateway, OVHcloud AI Endpoints, Pollinations AI) and OpenRouter's
public ``:free`` catalog.

Zero blocking on startup: TCP checks are deduplicated by port with a short
0.18s timeout so probing all 18 local daemons finishes in <0.4s when offline.
"""

from __future__ import annotations

import concurrent.futures
import shutil
import socket
import subprocess
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

import requests

# Trusted anonymous zero-key cloud gateways (verified live)
FREE_CLOUD_GATEWAYS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "kilo-free",
        "name": "Kilo Gateway (Free No-Key)",
        "base_url": "https://api.kilo.ai/api/gateway",
        "models_url": "https://api.kilo.ai/api/gateway/models",
        "default_model": "kilo-auto/free",
        "trust_tier": "verified_cloud",
        "limits": "Anonymous free tier; auto-failover across 8 verified models",
    },
    {
        "id": "ovhcloud-free",
        "name": "OVHcloud AI Endpoints (Free No-Key)",
        "base_url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
        "models_url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/models",
        "default_model": "Qwen3.8-27B",
        "trust_tier": "sovereign_cloud",
        "limits": "Anonymous 2 RPM per IP per model (GDPR EU cloud); free key raises cap",
    },
    {
        "id": "pollinations",
        "name": "Pollinations AI (Free No-Key)",
        "base_url": "https://text.pollinations.ai/openai",
        "models_url": "https://text.pollinations.ai/models",
        "default_model": "openai-fast",
        "trust_tier": "community_cloud",
        "limits": "Anonymous Classic API: 1 concurrent request per network",
    },
)

# Local inference daemons & their default OpenAI-compatible / native endpoints
LOCAL_DAEMONS: Tuple[Dict[str, Any], ...] = (
    {"id": "ollama", "name": "Ollama", "port": 11434, "base_url": "http://localhost:11434", "probe_path": "/api/tags", "style": "ollama"},
    {"id": "ollama-local", "name": "Ollama (OpenAI v1)", "port": 11434, "base_url": "http://localhost:11434/v1", "probe_path": "/api/tags", "style": "ollama"},
    {"id": "lmstudio", "name": "LM Studio", "port": 1234, "base_url": "http://localhost:1234/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "jan-local", "name": "Jan Local", "port": 1337, "base_url": "http://localhost:1337/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "aphrodite-engine", "name": "Aphrodite Engine", "port": 2242, "base_url": "http://localhost:2242/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "gpt4all", "name": "GPT4All", "port": 4891, "base_url": "http://localhost:4891/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "text-generation-webui", "name": "Text Gen WebUI", "port": 5000, "base_url": "http://localhost:5000/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "exllamav2-local", "name": "ExLlamaV2", "port": 5000, "base_url": "http://localhost:5000/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "koboldcpp", "name": "KoboldCpp", "port": 5001, "base_url": "http://localhost:5001/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "vllm", "name": "vLLM", "port": 8000, "base_url": "http://localhost:8000/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "lemonade-local", "name": "Lemonade Server", "port": 8000, "base_url": "http://localhost:8000/api/v1", "probe_path": "/api/v1/models", "style": "openai"},
    {"id": "llamacpp_server", "name": "llama.cpp Server", "port": 8080, "base_url": "http://localhost:8080/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "localai", "name": "LocalAI", "port": 8080, "base_url": "http://localhost:8080/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "tabby-ml", "name": "TabbyAPI", "port": 8080, "base_url": "http://localhost:8080/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "mlx-lm", "name": "MLX-LM Server", "port": 8080, "base_url": "http://localhost:8080/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "ramalama", "name": "Ramalama", "port": 8080, "base_url": "http://localhost:8080/v1", "probe_path": "/v1/models", "style": "openai"},
    {"id": "docker-model-runner", "name": "Docker Model Runner", "port": 12434, "base_url": "http://localhost:12434/engines/llama.cpp/v1", "probe_path": "/engines/llama.cpp/v1/models", "style": "openai"},
    {"id": "sglang_hosted", "name": "SGLang", "port": 30000, "base_url": "http://localhost:30000/v1", "probe_path": "/v1/models", "style": "openai"},
)

_DAEMON_ID_MAP = {d["id"]: d for d in LOCAL_DAEMONS}


def _tcp_open(host: str, port: int, timeout: float = 0.18) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _extract_models_payload(data: Any, style: str) -> List[str]:
    out: List[str] = []
    if not isinstance(data, dict):
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    mid = item.get("id") or item.get("name")
                    if mid:
                        out.append(str(mid))
                elif isinstance(item, str):
                    out.append(item)
        return list(dict.fromkeys(out))

    if style == "ollama" and isinstance(data.get("models"), list):
        for item in data["models"]:
            if isinstance(item, dict):
                mid = item.get("name") or item.get("model")
                if mid:
                    out.append(str(mid))
    if isinstance(data.get("data"), list):
        for item in data["data"]:
            if isinstance(item, dict):
                mid = item.get("id") or item.get("name")
                if mid:
                    out.append(str(mid))
    return list(dict.fromkeys(out))


def _infer_port_owner(port: int, server_hdr: str, payload: Any, path_used: str) -> Optional[str]:
    """Disambiguate shared default ports (8080, 8000, 5000) when HTTP headers or payloads reveal the server."""
    hdr = (server_hdr or "").lower()
    raw = str(payload)[:400].lower() if payload is not None else ""
    if port == 11434:
        return None  # both ollama & ollama-local are valid views of Ollama
    if port == 8000:
        if "/api/v1" in path_used or "lemonade" in hdr or "lemonade" in raw:
            return "lemonade-local"
        if "vllm" in hdr or "vllm" in raw:
            return "vllm"
    if port == 8080:
        if "llama.cpp" in hdr or "llamacpp" in hdr or "owned_by': 'llamacpp'" in raw or '"llamacpp"' in raw:
            return "llamacpp_server"
        if "localai" in hdr or "localai" in raw:
            return "localai"
        if "mlx" in hdr or "mlx" in raw:
            return "mlx-lm"
        if "ramalama" in hdr or "ramalama" in raw:
            return "ramalama"
        if "tabby" in hdr or "tabby" in raw:
            return "tabby-ml"
    if port == 5000:
        if "exllama" in hdr or "exllama" in raw or "tabby" in hdr:
            return "exllamav2-local"
    return None


def detect_local_daemons(
    tcp_timeout: float = 0.18,
    http_timeout: float = 0.8,
    write_model_cache: bool = True,
) -> Dict[str, Dict[str, Any]]:
    """Probe all known local AI daemons quickly and return status per provider ID.

    Returns ``{provider_id: {"online": bool, "models": [...], "base_url": str,
    "port": int, "latency_ms": float, "error": str}}``.
    """
    results: Dict[str, Dict[str, Any]] = {}
    ports = sorted({int(d["port"]) for d in LOCAL_DAEMONS})
    open_ports: Dict[int, bool] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, len(ports) or 1)) as pool:
        futs = {pool.submit(_tcp_open, "127.0.0.1", p, tcp_timeout): p for p in ports}
        for fut in concurrent.futures.as_completed(futs):
            p = futs[fut]
            try:
                open_ports[p] = bool(fut.result())
            except Exception:
                open_ports[p] = False

    # Probe HTTP once per (port, probe_path) on open ports only
    http_cache: Dict[Tuple[int, str], Tuple[bool, List[str], float, str, Any, str]] = {}
    probes_needed = sorted({
        (int(d["port"]), str(d["probe_path"]), str(d["style"]))
        for d in LOCAL_DAEMONS
        if open_ports.get(int(d["port"]), False)
    })

    def _http_probe(port: int, path: str, style: str):
        t0 = time.monotonic()
        url = f"http://127.0.0.1:{port}{path}"
        try:
            r = requests.get(url, timeout=http_timeout, headers={"User-Agent": "CAT-CLI/1.0"})
            lat = (time.monotonic() - t0) * 1000.0
            if not r.ok:
                return (port, path), (False, [], lat, r.headers.get("Server", ""), None, f"HTTP {r.status_code}")
            payload = r.json()
            models = _extract_models_payload(payload, style)
            return (port, path), (True, models, lat, r.headers.get("Server", ""), payload, "")
        except Exception as exc:
            lat = (time.monotonic() - t0) * 1000.0
            return (port, path), (False, [], lat, "", None, str(exc)[:100])

    if probes_needed:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(probes_needed))) as pool:
            for key, val in pool.map(lambda item: _http_probe(*item), probes_needed):
                http_cache[key] = val

    writer: Optional[Callable[[str, List[str]], None]] = None
    if write_model_cache:
        try:
            from ..models.manager import write_cache
            writer = write_cache
        except Exception:
            writer = None

    for d in LOCAL_DAEMONS:
        pid = d["id"]
        port = int(d["port"])
        path = str(d["probe_path"])
        if not open_ports.get(port, False):
            results[pid] = {
                "online": False,
                "models": [],
                "base_url": d["base_url"],
                "port": port,
                "latency_ms": None,
                "error": "Daemon not running",
            }
            continue
        ok, models, lat, srv_hdr, payload, err = http_cache.get(
            (port, path), (False, [], 0.0, "", None, "No response")
        )
        owner = _infer_port_owner(port, srv_hdr, payload, path) if ok else None
        is_match = ok and (owner is None or owner == pid)
        results[pid] = {
            "online": bool(is_match),
            "models": list(models) if is_match else [],
            "base_url": d["base_url"],
            "port": port,
            "latency_ms": round(lat, 1) if is_match else None,
            "error": "" if is_match else (err or f"Port {port} owned by {owner}"),
        }
        if is_match and models and writer is not None:
            try:
                writer(pid, models)
            except Exception:
                pass

    return results


def refresh_and_verify_free_cloud(
    verify_completion: bool = False,
    timeout: float = 5.0,
    write_model_cache: bool = True,
) -> Dict[str, Dict[str, Any]]:
    """Fetch live model catalogs for trusted free cloud gateways (+ OpenRouter :free)
    and optionally verify a real tiny completion on each zero-key endpoint."""
    from ..models import manager as models_mgr

    out: Dict[str, Dict[str, Any]] = {}

    def _check_one(gw: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        pid = gw["id"]
        t0 = time.monotonic()
        info: Dict[str, Any] = {
            "online": False,
            "verified": False,
            "models": [],
            "new_count": 0,
            "latency_ms": None,
            "error": "",
        }
        try:
            r = requests.get(gw["models_url"], timeout=timeout, headers={"User-Agent": "CAT-CLI/1.0"})
            info["latency_ms"] = round((time.monotonic() - t0) * 1000.0, 1)
            if not r.ok:
                info["error"] = f"HTTP {r.status_code}"
                return pid, info
            raw_models = _extract_models_payload(r.json(), "openai")
            filtered = models_mgr._filter_free_gateway_models(pid, raw_models)
            info["online"] = bool(filtered)
            info["models"] = filtered
            if filtered and write_model_cache:
                prev = models_mgr.get_cached(pid)
                prev_set = set(prev[0]) if prev else set()
                info["new_count"] = len([m for m in filtered if m not in prev_set])
                models_mgr.write_cache(pid, filtered)
            if verify_completion and filtered:
                probe_model = gw["default_model"] if gw["default_model"] in filtered else filtered[0]
                cr = requests.post(
                    f"{gw['base_url'].rstrip('/')}/chat/completions",
                    timeout=min(10.0, timeout + 4.0),
                    headers={"Content-Type": "application/json", "User-Agent": "CAT-CLI/1.0"},
                    json={
                        "model": probe_model,
                        "messages": [{"role": "user", "content": "Reply OK."}],
                        "max_tokens": 16,
                        "stream": False,
                    },
                )
                if cr.ok:
                    info["verified"] = True
                elif cr.status_code == 429:
                    # Rate-limited momentarily but reachable & authentic
                    info["verified"] = False
                    info["error"] = "Reachable (rate-limited right now)"
                else:
                    info["error"] = f"Probe HTTP {cr.status_code}"
        except Exception as exc:
            info["error"] = str(exc)[:100]
        return pid, info

    def _refresh_openrouter_free() -> Tuple[str, Dict[str, Any]]:
        t0 = time.monotonic()
        info: Dict[str, Any] = {
            "online": False,
            "verified": False,
            "models": [],
            "new_count": 0,
            "latency_ms": None,
            "error": "",
        }
        try:
            r = requests.get("https://openrouter.ai/api/v1/models", timeout=timeout, headers={"User-Agent": "CAT-CLI/1.0"})
            info["latency_ms"] = round((time.monotonic() - t0) * 1000.0, 1)
            if r.ok:
                raw = _extract_models_payload(r.json(), "openai")
                free_ids = [
                    m for m in raw
                    if m.lower().endswith(":free") and m not in models_mgr._KNOWN_BAD_KILO_FREE
                ]
                info["online"] = True
                info["models"] = free_ids
                # Do NOT overwrite OpenRouter's full cache; only store a free-catalog sidecar if needed
        except Exception as exc:
            info["error"] = str(exc)[:100]
        return "openrouter", info

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_check_one, gw) for gw in FREE_CLOUD_GATEWAYS]
        futs.append(pool.submit(_refresh_openrouter_free))
        for fut in concurrent.futures.as_completed(futs):
            pid, info = fut.result()
            out[pid] = info

    return out


_OPENCODE_MODELS_CACHE: Tuple[float, List[str]] = (0.0, [])
_OPENCODE_CACHE_TTL = 120.0

_OPENCODE_LEGACY_ALIASES = {
    "opencode-auto": "opencode/deepseek-v4.1-flash-free",
    "deepseek-v4.1-flash": "opencode/deepseek-v4.1-flash-free",
    "deepseek-v4-flash": "omniroute/oc/deepseek-v4-flash-free",
    "big-pickle": "opencode/big-pickle",
}


def find_opencode_bin() -> Optional[str]:
    """Locate the local ``opencode`` CLI executable (prefers .cmd/.exe on Windows)."""
    for name in ("opencode.cmd", "opencode.exe", "opencode"):
        path = shutil.which(name)
        if path:
            return path
    return None


def normalize_opencode_model(model: str) -> str:
    m = str(model or "").strip()
    if not m:
        return "opencode/deepseek-v4.1-flash-free"
    low = m.lower()
    if low in _OPENCODE_LEGACY_ALIASES:
        return _OPENCODE_LEGACY_ALIASES[low]
    if "/" not in m:
        return f"opencode/{m}"
    return m


def list_opencode_models(timeout: float = 8.0, force: bool = False) -> List[str]:
    """Discover real active models from the installed ``opencode`` CLI harness."""
    global _OPENCODE_MODELS_CACHE
    ts, cached = _OPENCODE_MODELS_CACHE
    if not force and cached and (time.monotonic() - ts) < _OPENCODE_CACHE_TTL:
        return list(cached)
    oc_bin = find_opencode_bin()
    if not oc_bin:
        return []
    try:
        proc = subprocess.run(
            [oc_bin, "models"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            return list(cached)
        models: List[str] = []
        for raw in (proc.stdout or "").splitlines():
            line = raw.strip()
            if not line or " " in line or "/" not in line:
                continue
            if line not in models:
                models.append(line)
        # Prioritize opencode/deepseek-v4.1-flash-free and opencode/big-pickle first
        preferred = [
            "opencode/deepseek-v4.1-flash-free",
            "opencode/big-pickle",
            "opencode/nemotron-3.5-lightning-free",
            "opencode/nemotron-3.5-super-vl-free",
            "opencode/mimo-v2.6-flash-free",
        ]
        ordered = [m for m in preferred if m in models] + [m for m in models if m not in preferred]
        if ordered:
            _OPENCODE_MODELS_CACHE = (time.monotonic(), ordered)
            try:
                from ..models.manager import write_cache
                write_cache("opencode", ordered)
            except Exception:
                pass
        return ordered
    except Exception:
        return list(cached)


def detect_opencode_harness(timeout: float = 8.0) -> Dict[str, Any]:
    oc_bin = find_opencode_bin()
    if not oc_bin:
        return {"online": False, "bin": "", "models": [], "error": "opencode CLI not installed"}
    t0 = time.monotonic()
    models = list_opencode_models(timeout=timeout)
    lat = round((time.monotonic() - t0) * 1000.0, 1)
    return {
        "online": bool(models),
        "bin": oc_bin,
        "models": models,
        "latency_ms": lat,
        "error": "" if models else "opencode CLI returned no active models",
    }


def sync_free_and_local_providers(
    verify_completion: bool = False,
    tcp_timeout: float = 0.18,
    http_timeout: float = 0.8,
    cloud_timeout: float = 5.0,
) -> Dict[str, Any]:
    """Run local daemon detection, OpenCode CLI harness scan, and free-cloud refresh concurrently."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_local = pool.submit(detect_local_daemons, tcp_timeout, http_timeout, True)
        f_cloud = pool.submit(refresh_and_verify_free_cloud, verify_completion, cloud_timeout, True)
        f_oc = pool.submit(detect_opencode_harness, 8.0)
        local_res = f_local.result()
        cloud_res = f_cloud.result()
        oc_res = f_oc.result()
    if oc_res.get("online"):
        cloud_res["opencode"] = {
            "online": True,
            "verified": True,
            "models": oc_res["models"],
            "new_count": 0,
            "latency_ms": oc_res.get("latency_ms"),
            "error": "",
        }
    return {
        "local": local_res,
        "cloud": cloud_res,
        "opencode": oc_res,
        "local_online": [pid for pid, st in local_res.items() if st.get("online")],
        "cloud_online": [pid for pid, st in cloud_res.items() if st.get("online")],
    }
