"""aiboom (https://aiboom.ai): 59 live video, image, and Suno V6 music models via MCP.

Model lists are read live from https://aiboom.ai/prices.json (cached for six hours,
matching providers/openrouter.py and providers/vercel.py). Generations run against
https://aiboom.ai/mcp using the MCP initialize -> quote -> start -> status lifecycle.

Billing & Confirmation Note:
- aiboom MCP (`source='mcp'`) bills in aiboom credits (not Web Club USD directly).
- Because Open-Higgsfield's Provider interface has no separate confirmation step after `quote`,
  pass a confirmed `quote_token` in `body` OR explicitly opt in via `AIBOOM_AUTO_CONFIRM_QUOTE=1`.
- Completed media is downloaded via pinned-DNS HTTPS (blocking redirects, non-public IPs,
  and oversized responses) and returned as `Output(content=...)` so upstream `saving.keep()`
  never fetches arbitrary external URLs blindly.
"""

from __future__ import annotations

import asyncio
import hashlib
import http.client
import ipaddress
import json
import math
import os
import re
import socket
import ssl
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

from .base import Output, Provider, ProviderError, VideoStatus

MCP_URL = os.environ.get("AIBOOM_MCP_URL", "https://aiboom.ai/mcp").strip()
PRICES_URL = os.environ.get("AIBOOM_PRICES_URL", "https://aiboom.ai/prices.json").strip()
MCP_PROTOCOL_VERSION = "2025-03-26"
TRUSTED_HOSTS = frozenset({"aiboom.ai", "getaireels.com"})
TIMEOUT = httpx.Timeout(120.0, connect=15.0)
SYNC_CATALOG_TIMEOUT = 10.0
CATALOG_TTL = 6 * 3600
SESSION_TTL = 1800.0
MAX_SESSION_CACHE = 256
MAX_IMAGE_BYTES = 50 * 1024 * 1024
MAX_AUDIO_BYTES = 50 * 1024 * 1024
MAX_VIDEO_BYTES = 250 * 1024 * 1024
TERMINAL_DONE = frozenset({"done", "completed", "succeeded"})
TERMINAL_FAILED = frozenset({"failed", "error", "canceled", "cancelled"})
BLOCKED_HOSTS = frozenset({"localhost", "localhost.localdomain", "metadata.google.internal"})
BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".home.arpa")
IMAGE_RATIOS = ["1:1", "9:16", "16:9", "3:4", "4:5"]
VIDEO_RATIOS = ["16:9", "9:16", "1:1", "4:3", "3:4"]
AUDIO_REF_MODELS = frozenset({"seedance25", "seedance25_flash"})


def _same_rpc_id(actual: Any, expected: Any) -> bool:
    """Strict type-safe JSON-RPC id comparison (prevents Python bool True == int 1)."""
    return type(actual) is type(expected) and actual == expected


def _select_rpc_message(items: list[Any], expected_id: Optional[int]) -> Any:
    objs = [m for m in items if isinstance(m, dict)]
    if not objs:
        return None
    if expected_id is not None:
        for msg in objs:
            if _same_rpc_id(msg.get("id"), expected_id):
                return msg
        return {"__id_mismatch__": True}
    for msg in objs:
        if msg.get("error") is not None:
            return msg
    return objs[-1]


def _parse_mcp_response_body(response: Any, expected_id: Optional[int] = None) -> Any:
    headers = getattr(response, "headers", None) or {}
    content_type = ""
    if hasattr(headers, "get"):
        content_type = str(headers.get("content-type") or headers.get("Content-Type") or "").lower()
    raw_text = str(getattr(response, "text", "") or "")
    if "text/event-stream" in content_type or re.match(r"^\s*(event:|data:)", raw_text):
        messages: list[dict[str, Any]] = []
        for block in re.split(r"\n\n+", raw_text.replace("\r\n", "\n")):
            data_lines = [
                line[5:].lstrip(" ")
                for line in block.split("\n")
                if line.startswith("data:")
            ]
            if not data_lines:
                continue
            joined = "\n".join(data_lines).strip()
            if not joined or joined == "[DONE]":
                continue
            try:
                parsed = json.loads(joined)
            except ValueError:
                continue
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict):
                        messages.append(item)
            elif isinstance(parsed, dict):
                messages.append(parsed)
        if messages:
            return _select_rpc_message(messages, expected_id)
        return None
    try:
        parsed_json = response.json()
    except ValueError:
        return None
    if isinstance(parsed_json, list):
        return _select_rpc_message(parsed_json, expected_id)
    if isinstance(parsed_json, dict) and expected_id is not None and not _same_rpc_id(parsed_json.get("id"), expected_id):
        return {"__id_mismatch__": True}
    return parsed_json


def _key_fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _sanitize(text: Any, key: str = "") -> str:
    out = str(text or "").strip()
    if key:
        out = out.replace(key, "[REDACTED]")
    out = re.sub(r"mcp_[0-9a-fA-F]{12,}", "[REDACTED_TOKEN]", out)
    out = re.sub(r"(?i)Bearer\s+\S+", "Bearer [REDACTED]", out)
    return out[:400]


def _is_public_ip(ip_str: str) -> bool:
    try:
        obj = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return False
    if obj.is_private or obj.is_loopback or obj.is_link_local or obj.is_multicast or obj.is_reserved or obj.is_unspecified:
        return False
    if isinstance(obj, ipaddress.IPv6Address) and obj.ipv4_mapped is not None:
        return _is_public_ip(str(obj.ipv4_mapped))
    return obj.is_global


def _validate_https_url(raw_url: str, *, allowed_hosts: Optional[frozenset[str]] = None) -> str:
    cleaned = str(raw_url or "").strip()
    if not cleaned or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in cleaned):
        raise ProviderError("Invalid URL.", 400)
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme.lower() != "https":
        raise ProviderError("aiboom only accepts public https:// URLs.", 400)
    if parsed.username or parsed.password:
        raise ProviderError("URLs with embedded credentials are not allowed.", 400)
    if parsed.port not in (None, 443):
        raise ProviderError("Non-standard HTTPS ports are not allowed.", 400)
    host = (parsed.hostname or "").rstrip(".").lower()
    if not host:
        raise ProviderError("URL is missing a hostname.", 400)
    if allowed_hosts is not None and host not in allowed_hosts:
        raise ProviderError(f"Untrusted aiboom host '{host}'.", 400)
    if host in BLOCKED_HOSTS or any(host.endswith(s) for s in BLOCKED_SUFFIXES):
        raise ProviderError("Internal or local URLs are not allowed.", 400)
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not _is_public_ip(host):
            raise ProviderError("Private or loopback IP URLs are not allowed.", 400)
    return cleaned


def _resolve_public_ips(
    host: str,
    port: int = 443,
    resolver: Optional[Callable[[str, int], list[str]]] = None,
) -> list[str]:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        is_literal = False
    else:
        is_literal = True

    if is_literal:
        if not _is_public_ip(host):
            raise ProviderError("Blocked non-public IP address.", 400)
        return [host]

    if resolver is not None:
        ips = list(resolver(host, port))
    else:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ProviderError(f"Could not resolve host '{host}'.", 502) from exc
        ips = [info[4][0] for info in infos if info and info[4]]

    if not ips:
        raise ProviderError(f"Host '{host}' resolved to no IP addresses.", 502)
    unique: list[str] = []
    for ip_addr in ips:
        if not _is_public_ip(ip_addr):
            raise ProviderError(f"Blocked host '{host}' resolving to a non-public IP.", 400)
        if ip_addr not in unique:
            unique.append(ip_addr)
    return unique


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connects TCP directly to a verified public IP while verifying TLS SNI/certificate against the hostname."""

    def __init__(self, host: str, pinned_ip: str, *, timeout: float = 60.0) -> None:
        super().__init__(host=host, port=443, timeout=timeout, context=ssl.create_default_context())
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        raw_sock = socket.create_connection((self._pinned_ip, 443), self.timeout)
        self.sock = self._context.wrap_socket(raw_sock, server_hostname=self.host)


def _download_pinned_https_bytes(
    media_url: str,
    *,
    max_bytes: int,
    timeout: float = 120.0,
    resolver: Optional[Callable[[str, int], list[str]]] = None,
    conn_factory: Optional[Callable[[str, str, float], Any]] = None,
) -> tuple[bytes, str]:
    """Download media via pinned-DNS HTTPS with redirect blocking and incremental byte cap."""
    safe_url = _validate_https_url(media_url)
    parsed = urllib.parse.urlsplit(safe_url)
    host = (parsed.hostname or "").rstrip(".").lower()
    ips = _resolve_public_ips(host, 443, resolver=resolver)
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    conn = conn_factory(host, ips[0], timeout) if conn_factory else _PinnedHTTPSConnection(host, ips[0], timeout=timeout)
    try:
        conn.request("GET", path, headers={"Host": host, "User-Agent": "Open-Higgsfield-aiboom/1.0"})
        resp = conn.getresponse()
        if 300 <= resp.status < 400:
            raise ProviderError(f"Blocked redirect during media download (HTTP {resp.status}).", 502)
        if resp.status < 200 or resp.status >= 300:
            raise ProviderError(f"Media download failed (HTTP {resp.status}).", 502)
        content_len = resp.getheader("Content-Length")
        if content_len and content_len.isdigit() and int(content_len) > max_bytes:
            raise ProviderError("Downloaded media exceeded maximum allowed size.", 502)

        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ProviderError("Downloaded media exceeded maximum allowed size.", 502)
            chunks.append(chunk)

        content_type = (resp.getheader("Content-Type") or "").split(";", 1)[0].strip()
        return b"".join(chunks), content_type
    except ProviderError:
        raise
    except (OSError, http.client.HTTPException) as exc:
        raise ProviderError(f"Media download failed: {_sanitize(exc)}", 502) from exc
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _unwrap_mcp(result: Any, key: str = "") -> dict:
    if not isinstance(result, dict):
        raise ProviderError("Unexpected MCP response from aiboom.", 502)
    if result.get("isError") is True:
        content = result.get("content")
        err_text = (
            content[0].get("text")
            if isinstance(content, list) and content and isinstance(content[0], dict) and isinstance(content[0].get("text"), str)
            else "aiboom MCP tool returned an error."
        )
        raise ProviderError(_sanitize(err_text, key), 502)
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    content = result.get("content")
    if isinstance(content, list) and content and isinstance(content[0], dict) and content[0].get("type") == "text":
        try:
            parsed = json.loads(content[0].get("text") or "")
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            pass
    return result


def _extract_urls(payload: dict) -> list[str]:
    urls: list[str] = []
    for k in ("urls", "resultUrls"):
        val = payload.get(k)
        if isinstance(val, list) and val:
            urls = [u.strip() for u in val if isinstance(u, str) and u.strip()]
            if urls:
                break
    if not urls and isinstance(payload.get("tracks"), list):
        for tr in payload["tracks"]:
            if isinstance(tr, dict):
                u = (tr.get("audioUrl") or tr.get("streamAudioUrl") or "").strip()
                if u:
                    urls.append(u)
    if not urls:
        for k in ("signedUrl", "resultUrl", "url"):
            val = payload.get(k)
            if isinstance(val, str) and val.strip():
                urls = [val.strip()]
                break
    return [_validate_https_url(u) for u in urls]


def _creator_of(name: str) -> str:
    low = name.lower()
    if "kling" in low:
        return "Kuaishou"
    if "seedance" in low or "seedream" in low:
        return "ByteDance"
    if "happywan" in low or "wan" in low or "qwen" in low:
        return "Alibaba"
    if "flux" in low:
        return "Black Forest Labs"
    if "veo" in low or "imagen" in low or "gemini" in low or "nano banana" in low:
        return "Google"
    if "magi" in low:
        return "Sand AI"
    if "vivix" in low:
        return "Vivix"
    if "suno" in low:
        return "Suno"
    return "aiboom"


def _image_row(item: dict) -> dict:
    slug = str(item["id"])
    name = str(item.get("name") or slug)
    return {
        "key": re.sub(r"[^a-z0-9]", "", slug.lower()),
        "label": name,
        "creator": _creator_of(name),
        "providers": [{
            "slug": slug,
            "provider": "aiboom",
            "modes": ["text_to_image", "reference_to_image"],
            "price": None,
            "price_value": None,
            "end_image": False,
            "ratios": list(IMAGE_RATIOS),
            "img_tiers": [],
            "img_qualities": [],
            "custom_size": "",
            "durations": None,
            "ref_max_total_secs": None,
            "resolutions": [],
            "res_prices": None,
            "ref_video_billed": False,
            "default_resolution": None,
            "img_formats": [],
            "img_backgrounds": [],
            "img_format_text_only": False,
        }],
    }


def _video_row(item: dict, extra_durations: Optional[set[int]] = None) -> dict:
    slug = str(item["id"])
    name = str(item.get("name") or slug)
    base_sec = int(item.get("seconds") or 5)
    res_entries = item.get("resolutions") or []
    resolutions = [str(e.get("resolution") or e.get("label") or "").strip() for e in res_entries if isinstance(e, dict)]
    resolutions = [r for r in resolutions if r]

    dur_range = item.get("durationRange") or {}
    if dur_range and dur_range.get("min") and dur_range.get("max"):
        step = max(1, int(dur_range.get("step") or 1))
        durations = [float(d) for d in range(int(dur_range["min"]), int(dur_range["max"]) + 1, step)]
    elif isinstance(item.get("durations"), list) and item["durations"]:
        durations = [float(d) for d in item["durations"]]
    elif extra_durations:
        durations = [float(d) for d in sorted(extra_durations | {base_sec})]
    else:
        durations = [float(base_sec)]

    return {
        "key": re.sub(r"[^a-z0-9]", "", slug.lower()),
        "label": name,
        "creator": _creator_of(name),
        "providers": [{
            "slug": slug,
            "provider": "aiboom",
            "modes": ["text_to_video", "image_to_video", "reference_to_video"],
            "price": None,
            "price_value": None,
            "end_image": slug == "kling45",
            "ratios": list(VIDEO_RATIOS),
            "img_tiers": [],
            "img_qualities": [],
            "custom_size": "",
            "durations": durations,
            "ref_max_total_secs": None,
            "resolutions": resolutions or ["720p"],
            "res_prices": None,
            "ref_video_billed": False,
            "default_resolution": resolutions[0] if resolutions else "720p",
            "img_formats": [],
            "img_backgrounds": [],
            "img_format_text_only": False,
        }],
    }


class AiboomProvider(Provider):
    id = "aiboom"
    name = "aiboom"
    key_env = "AIBOOM_MCP_TOKEN"
    key_url = "https://aiboom.ai/#mcp"
    key_placeholder = "mcp_..."

    def __init__(
        self,
        *,
        mcp_url: str = MCP_URL,
        prices_url: str = PRICES_URL,
        download_fn: Optional[Callable[[str, int], tuple[bytes, str]]] = None,
    ) -> None:
        self._mcp_url = _validate_https_url(mcp_url, allowed_hosts=TRUSTED_HOSTS)
        self._prices_url = _validate_https_url(prices_url, allowed_hosts=TRUSTED_HOSTS)
        self._download_fn = download_fn or (lambda url, max_b: _download_pinned_https_bytes(url, max_bytes=max_b))
        self._images: list[dict] = []
        self._videos: list[dict] = []
        self._at = 0.0
        self._lock = threading.Lock()
        self._rpc_id = 0
        # Bounded TTL cache keyed ONLY by SHA-256 fingerprint -> (mcp_session_id, initialized_flag, expires_at); never retains raw Bearer tokens!
        self._sessions: dict[str, tuple[Optional[str], bool, float]] = {}

    def _apply_catalog_payload(self, payload: dict) -> None:
        wholesale = payload.get("wholesale") or []
        row_durs: dict[str, set[int]] = {}
        for row in payload.get("rows") or []:
            if not isinstance(row, dict) or row.get("kind") != "video":
                continue
            mid = str(row.get("modelId") or "")
            m = re.search(r"\b(\d+)s\b", str(row.get("variant") or ""))
            if mid and m:
                row_durs.setdefault(mid, set()).add(int(m.group(1)))
        self._images = [_image_row(m) for m in wholesale if m.get("kind") == "image"]
        self._videos = [_video_row(m, row_durs.get(str(m.get("id") or ""))) for m in wholesale if m.get("kind") == "video"]
        self._at = time.time()

    def _load(self) -> None:
        if (self._images or self._videos) and time.time() - self._at < CATALOG_TTL:
            return
        with self._lock:
            if (self._images or self._videos) and time.time() - self._at < CATALOG_TTL:
                return
            try:
                response = httpx.get(self._prices_url, timeout=SYNC_CATALOG_TIMEOUT, follow_redirects=False)
                response.raise_for_status()
                payload = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                if self._images or self._videos:
                    return
                raise ProviderError("Could not load the aiboom model catalog. Try again shortly.") from exc
            self._apply_catalog_payload(payload)

    def catalog(self, kind: str) -> list[dict]:
        self._load()
        return list(self._images if kind == "image" else self._videos)

    def options(self) -> dict:
        return {
            "caps": {},
            "auto_locks_duration": [],
            "auto_upscale": [],
            "draft": [],
            "ultrawide": ["kling45", "happywan", "magi2", "seedance25", "kling4"],
            "seed": [],
            "no_auto": [],
            "no_ref_video": [],
            "pinned": False,
            "prompt_extend": [],
            "audio": ["kling45", "happywan", "magi2", "seedance25"],
        }

    def video_caps(self, slug: str) -> dict:
        self._load()
        for row in self._videos:
            for p in row["providers"]:
                if p["slug"] == slug:
                    return {"image": True, "refs": True, "durations": p.get("durations")}
        return {"image": True, "refs": True}

    def audio(self) -> dict:
        return {
            "music": {
                "models": [{"id": "suno-v6", "label": "Suno V6 (returns Track 1 of 2; billed in MCP credits)"}],
                "default": "suno-v6",
            }
        }

    def _get_cached_session(self, key_fp: str) -> Optional[tuple[Optional[str], bool, float]]:
        now_t = time.monotonic()
        entry = self._sessions.get(key_fp)
        if entry is None:
            return None
        if entry[2] <= now_t:
            self._sessions.pop(key_fp, None)
            return None
        return entry

    def _put_cached_session(self, key_fp: str, session_id: Optional[str], initialized: bool) -> None:
        now_t = time.monotonic()
        if len(self._sessions) >= MAX_SESSION_CACHE:
            expired = [k for k, (_, _, exp) in self._sessions.items() if exp <= now_t]
            for k in expired:
                self._sessions.pop(k, None)
        if len(self._sessions) >= MAX_SESSION_CACHE:
            oldest_key = min(self._sessions.items(), key=lambda kv: kv[1][2])[0]
            self._sessions.pop(oldest_key, None)
        self._sessions[key_fp] = (session_id, initialized, now_t + SESSION_TTL)

    async def _rpc(self, key: str, method: str, params: Optional[dict] = None, *, notification: bool = False) -> Any:
        clean_key = str(key or "").strip()
        if not clean_key or any(c.isspace() for c in clean_key):
            raise ProviderError("Enter a valid personal aiboom MCP token from aiboom.ai.", 401)
        key_fp = _key_fingerprint(clean_key)
        cached = self._get_cached_session(key_fp)
        sent_session_id = cached[0] if cached else None

        headers = {
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if method != "initialize":
            headers["MCP-Protocol-Version"] = MCP_PROTOCOL_VERSION
        if sent_session_id:
            headers["Mcp-Session-Id"] = sent_session_id

        req_id: Optional[int] = None
        if notification:
            req_body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
            if params is not None:
                req_body["params"] = params
        else:
            self._rpc_id += 1
            req_id = self._rpc_id
            req_body = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}

        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
                response = await client.post(self._mcp_url, headers=headers, json=req_body)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not reach aiboom MCP: {_sanitize(exc, clean_key)}", 502) from exc

        if 300 <= response.status_code < 400:
            raise ProviderError(f"Blocked redirect from aiboom MCP (HTTP {response.status_code}).", 502)

        if response.status_code == 404 and sent_session_id:
            self._sessions.pop(key_fp, None)
            raise ProviderError("MCP session expired (HTTP 404).", 404)

        resp_headers = getattr(response, "headers", None) or {}
        returned_sid = resp_headers.get("mcp-session-id") or resp_headers.get("Mcp-Session-Id") if hasattr(resp_headers, "get") else None
        if isinstance(returned_sid, str) and returned_sid.strip():
            # Preserve current initialized state (False during handshake until notifications/initialized succeeds!)
            was_init = bool(cached[1]) if cached else False
            self._put_cached_session(key_fp, returned_sid.strip(), was_init)

        if notification and response.status_code in (202, 204):
            return None

        data = _parse_mcp_response_body(response, expected_id=req_id)

        if response.status_code == 401:
            raise ProviderError("aiboom did not accept this MCP token. Create one at aiboom.ai (#mcp).", 401)
        if response.status_code == 402:
            raise ProviderError("Insufficient aiboom credits. Top up at aiboom.ai.", 402)
        if response.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
            err = data.get("error") if isinstance(data, dict) else None
            msg = err.get("message") if isinstance(err, dict) else (err or f"aiboom error ({response.status_code})")
            raise ProviderError(_sanitize(msg, clean_key), response.status_code if response.status_code >= 400 else 502)
        if notification:
            return None
        if not isinstance(data, dict) or data.get("__id_mismatch__"):
            raise ProviderError("Invalid or mismatched JSON-RPC response id from aiboom MCP.", 502)

        return data.get("result")

    async def _ensure_initialized(self, key: str) -> None:
        clean_key = str(key or "").strip()
        if not clean_key or any(c.isspace() for c in clean_key):
            raise ProviderError("Enter a valid personal aiboom MCP token from aiboom.ai.", 401)
        key_fp = _key_fingerprint(clean_key)
        cached = self._get_cached_session(key_fp)
        if cached is not None and cached[1] is True:
            return
        try:
            await self._rpc(
                clean_key,
                "initialize",
                {"protocolVersion": MCP_PROTOCOL_VERSION, "capabilities": {}, "clientInfo": {"name": "open-higgsfield-aiboom", "version": "1.0.0"}},
            )
            await self._rpc(clean_key, "notifications/initialized", notification=True)
            existing = self._get_cached_session(key_fp)
            self._put_cached_session(key_fp, existing[0] if existing else None, True)
        except BaseException:
            # BaseException catches asyncio.CancelledError too so partial handshakes NEVER leak into _sessions!
            self._sessions.pop(key_fp, None)
            raise

    async def _call_tool(self, key: str, name: str, arguments: dict) -> dict:
        try:
            await self._ensure_initialized(key)
            res = await self._rpc(key, "tools/call", {"name": name, "arguments": arguments})
        except ProviderError as exc:
            if exc.status == 404 and "session expired" in exc.message.lower():
                await self._ensure_initialized(key)
                res = await self._rpc(key, "tools/call", {"name": name, "arguments": arguments})
            else:
                raise
        return _unwrap_mcp(res, key)

    async def _resolve_quote_token(self, key: str, body: dict, quote_args: dict) -> tuple[str, Optional[int]]:
        """Honor explicit `quote_token` if provided; otherwise require explicit opt-in AIBOOM_AUTO_CONFIRM_QUOTE=1."""
        explicit = str(body.get("quote_token") or "").strip()
        if explicit:
            return explicit, None
        quote = await self._call_tool(key, "quote", quote_args)
        credits = quote.get("credits")
        qtok = str(quote.get("quoteToken") or "").strip()
        if not qtok or not isinstance(credits, (int, float)) or isinstance(credits, bool) or not math.isfinite(credits) or credits <= 0:
            raise ProviderError("aiboom MCP quote returned an invalid credit amount or missing quoteToken.", 502)
        if os.environ.get("AIBOOM_AUTO_CONFIRM_QUOTE", "").strip() != "1":
            raise ProviderError(
                f"aiboom MCP quote requires confirmation ({credits} credits). Re-submit with quote_token={qtok} or set AIBOOM_AUTO_CONFIRM_QUOTE=1.",
                400,
            )
        return qtok, int(credits)

    async def check_key(self, key: str) -> None:
        await self._call_tool(key, "catalog", {})

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        raise ProviderError(
            "aiboom MCP takes public https:// URLs for reference images. Provide an HTTPS image link.",
            400,
        )

    def _extract_refs(self, body: dict, *, model_id: str = "") -> tuple[list[str], list[str]]:
        if body.get("input_video_url"):
            raise ProviderError("aiboom MCP does not accept input_video_url video references.", 400)
        image_urls: list[str] = []
        audio_urls: list[str] = []
        for field_name in ("start_image_url", "end_image_url"):
            u = body.get(field_name)
            if isinstance(u, str) and u.strip():
                image_urls.append(_validate_https_url(u))
        for ref in body.get("input_references") or []:
            if not isinstance(ref, dict):
                continue
            rtype = str(ref.get("type") or "")
            if rtype == "image_url":
                u = (ref.get("image_url") or {}).get("url")
                if isinstance(u, str) and u.strip():
                    image_urls.append(_validate_https_url(u))
            elif rtype == "audio_url":
                u = (ref.get("audio_url") or {}).get("url")
                if isinstance(u, str) and u.strip():
                    if model_id not in AUDIO_REF_MODELS:
                        raise ProviderError("Audio references are supported only on Seedance 2.5 and Seedance 2.5 Flash.", 400)
                    audio_urls.append(_validate_https_url(u))
            elif rtype == "video_url":
                raise ProviderError("aiboom MCP does not accept video references.", 400)
        return image_urls, audio_urls

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        raw_n = body.get("n")
        n = 1 if raw_n is None else int(raw_n)
        if n != 1:
            raise ProviderError("aiboom generates exactly 1 image per request (set n=1).", 400)
        refs, audios = self._extract_refs(body, model_id=str(body["model"]))
        if audios:
            raise ProviderError("Image models do not accept audio references.", 400)
        quote_args: dict[str, Any] = {"modelId": body["model"], "refCount": len(refs)}
        if body.get("aspect_ratio") and body["aspect_ratio"] != "auto":
            quote_args["aspect"] = body["aspect_ratio"]
        quote_token, _ = await self._resolve_quote_token(key, body, quote_args)
        start_args: dict[str, Any] = {"quoteToken": quote_token, "prompt": body.get("prompt") or ""}
        if refs:
            start_args["imageUrls"] = refs
        started = await self._call_tool(key, "start", start_args)
        job_id = str(started.get("jobId") or started.get("taskId") or "")
        for _ in range(90):
            st = await self._call_tool(key, "status", {"jobId": job_id})
            state = str(st.get("status") or "").lower()
            if state in TERMINAL_DONE:
                urls = _extract_urls(st)
                if not urls:
                    raise ProviderError("aiboom returned no image URL.", 502)
                outputs: list[Output] = []
                for u in urls:
                    raw_bytes, ctype = await asyncio.to_thread(self._download_fn, u, MAX_IMAGE_BYTES)
                    outputs.append(Output(content=raw_bytes, content_type=ctype or "image/png"))
                return outputs
            if state in TERMINAL_FAILED:
                raise ProviderError(_sanitize(st.get("error") or "Image generation failed.", key), 502)
            await asyncio.sleep(2.0)
        raise ProviderError("Timed out waiting for aiboom image generation.", 504)

    async def start_video(self, key: str, body: dict) -> str:
        model_id = str(body["model"])
        refs, audios = self._extract_refs(body, model_id=model_id)
        quote_args: dict[str, Any] = {"modelId": model_id, "refCount": len(refs)}
        if body.get("duration_secs"):
            quote_args["seconds"] = int(round(float(body["duration_secs"])))
        if body.get("aspect_ratio") and body["aspect_ratio"] != "auto":
            quote_args["aspect"] = body["aspect_ratio"]
        if body.get("resolution"):
            quote_args["resolution"] = str(body["resolution"]).lower()

        quote_token, _ = await self._resolve_quote_token(key, body, quote_args)
        start_args: dict[str, Any] = {"quoteToken": quote_token, "prompt": body.get("prompt") or ""}
        if refs:
            start_args["imageUrls"] = refs
        if audios:
            start_args["audioUrls"] = audios
        started = await self._call_tool(key, "start", start_args)
        job_id = str(started.get("jobId") or started.get("taskId") or "")
        if not job_id:
            raise ProviderError("aiboom did not return a job ID.", 502)
        return job_id

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        st = await self._call_tool(key, "status", {"jobId": job_id})
        state = str(st.get("status") or "").lower()
        if state in TERMINAL_FAILED:
            return VideoStatus("failed", error=_sanitize(st.get("error") or "Video generation failed.", key))
        if state not in TERMINAL_DONE:
            return VideoStatus("pending")
        urls = _extract_urls(st)
        if not urls:
            return VideoStatus("failed", error="Video completed without a download URL.")
        outputs: list[Output] = []
        for u in urls:
            raw_bytes, ctype = await asyncio.to_thread(self._download_fn, u, MAX_VIDEO_BYTES)
            outputs.append(Output(content=raw_bytes, content_type=ctype or "video/mp4"))
        return VideoStatus("done", outputs=outputs)

    async def music(self, key: str, body: dict) -> tuple[Output, Optional[float]]:
        """Generate music via Suno V6. Returns Track 1 bytes as Output (Open-Higgsfield interface accepts 1 Output) and None USD (billed in MCP credits)."""
        quote_token, _ = await self._resolve_quote_token(key, body, {"modelId": "suno-v6", "refCount": 0})
        started = await self._call_tool(key, "start", {"quoteToken": quote_token, "prompt": body.get("prompt") or ""})
        job_id = str(started.get("jobId") or started.get("taskId") or "")
        for _ in range(120):
            st = await self._call_tool(key, "status", {"jobId": job_id})
            state = str(st.get("status") or "").lower()
            if state in TERMINAL_DONE:
                urls = _extract_urls(st)
                if not urls:
                    raise ProviderError("Suno V6 completed without an audio URL.", 502)
                raw_bytes, ctype = await asyncio.to_thread(self._download_fn, urls[0], MAX_AUDIO_BYTES)
                return Output(content=raw_bytes, content_type=ctype or "audio/mpeg"), None
            if state in TERMINAL_FAILED:
                raise ProviderError(_sanitize(st.get("error") or "Music generation failed.", key), 502)
            await asyncio.sleep(2.5)
        raise ProviderError("Timed out waiting for Suno V6.", 504)

    async def estimate(self, key: str, query: dict) -> dict:
        # MCP executions bill in aiboom credits rather than Web Club USD, so USD estimate is intentionally unavailable.
        return {"available": False}


provider = AiboomProvider()
