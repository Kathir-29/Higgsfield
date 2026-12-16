"""Standalone unit tests for patches/open-higgsfield/providers/aiboom.py.

Cleanly snapshots and restores sys.modules so running inside a shared test process
never pollutes neighboring test suites.
"""

from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
import types
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from unittest.mock import patch


def _load_aiboom_module():
    saved_modules = {k: sys.modules.get(k) for k in ("providers", "providers.base", "providers.aiboom", "httpx")}

    pkg = types.ModuleType("providers")
    base = types.ModuleType("providers.base")

    class ProviderError(Exception):
        def __init__(self, message: str, status: int = 502):
            super().__init__(message)
            self.message, self.status = message, status

    @dataclass
    class Output:
        url: Optional[str] = None
        content: Optional[bytes] = None
        content_type: str = ""

    @dataclass
    class VideoStatus:
        state: str
        outputs: list[Output] = field(default_factory=list)
        error: Optional[str] = None
        extra: dict = field(default_factory=dict)

    class Provider:
        pass

    base.Provider = Provider
    base.ProviderError = ProviderError
    base.Output = Output
    base.VideoStatus = VideoStatus
    sys.modules["providers"] = pkg
    sys.modules["providers.base"] = base

    if "httpx" not in sys.modules:
        httpx_stub = types.ModuleType("httpx")

        class Timeout:
            def __init__(self, *args, **kwargs):
                pass

        class HTTPError(Exception):
            pass

        httpx_stub.Timeout = Timeout
        httpx_stub.HTTPError = HTTPError
        httpx_stub.get = lambda *a, **k: None
        httpx_stub.AsyncClient = object
        sys.modules["httpx"] = httpx_stub

    here = Path(__file__).resolve().parent
    mod_path = (here / "providers" / "aiboom.py") if (here / "providers" / "aiboom.py").exists() else (here.parent / "providers" / "aiboom.py")
    try:
        spec = importlib.util.spec_from_file_location("providers.aiboom", mod_path)
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)
        return mod, base, saved_modules
    except Exception:
        _restore_modules(saved_modules)
        raise


def _restore_modules(saved: dict) -> None:
    for k, v in saved.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v


class TestOpenHiggsfieldAiboomProvider(unittest.TestCase):
    def setUp(self) -> None:
        self.mod, self.base, self._saved = _load_aiboom_module()

    def tearDown(self) -> None:
        _restore_modules(self._saved)

    def test_blocks_ssrf_untrusted_hosts_and_private_dns_on_download(self) -> None:
        for bad in (
            "http://aiboom.ai/mcp",
            "https://127.0.0.1/img.png",
            "https://169.254.169.254/latest/meta-data",
            "https://[::ffff:127.0.0.1]/img.png",
            "https://service.internal/img.png",
        ):
            with self.assertRaises(self.base.ProviderError):
                self.mod._validate_https_url(bad)

        with self.assertRaises(self.base.ProviderError):
            self.mod.AiboomProvider(mcp_url="https://evil.example.com/mcp")

        # DNS rebinding blocked during pinned download
        with self.assertRaises(self.base.ProviderError):
            self.mod._download_pinned_https_bytes(
                "https://cdn.example.com/clip.mp4",
                max_bytes=1024,
                resolver=lambda _h, _p: ["10.0.0.1"],
            )

        # Redirect and oversized downloads blocked
        class _FakeResp:
            def __init__(self, status: int, chunks: list[bytes]):
                self.status = status
                self._chunks = list(chunks)

            def getheader(self, name: str):
                return "video/mp4" if name.lower() == "content-type" else None

            def read(self, _n: int):
                return self._chunks.pop(0) if self._chunks else b""

        class _FakeConn:
            def __init__(self, resp):
                self._resp = resp

            def request(self, *a, **k):
                pass

            def getresponse(self):
                return self._resp

            def close(self):
                pass

        with self.assertRaises(self.base.ProviderError):
            self.mod._download_pinned_https_bytes(
                "https://media.getaireels.com/redir.mp4",
                max_bytes=1024,
                resolver=lambda _h, _p: ["93.184.216.34"],
                conn_factory=lambda _h, _ip, _t: _FakeConn(_FakeResp(302, [])),
            )
        with self.assertRaises(self.base.ProviderError):
            self.mod._download_pinned_https_bytes(
                "https://media.getaireels.com/huge.mp4",
                max_bytes=10,
                resolver=lambda _h, _p: ["93.184.216.34"],
                conn_factory=lambda _h, _ip, _t: _FakeConn(_FakeResp(200, [b"123456", b"789012"])),
            )

    def test_catalog_parsing_preserves_full_duration_range_and_no_fake_usd(self) -> None:
        prov = self.mod.AiboomProvider()
        prov._apply_catalog_payload({
            "wholesale": [
                {
                    "id": "vivix_w12",
                    "name": "Vivix W1.2",
                    "kind": "video",
                    "seconds": 5,
                    "durationRange": {"min": 5, "max": 15, "step": 1},
                    "resolutions": [{"resolution": "720p"}, {"resolution": "1080p"}],
                },
                {"id": "ltx25_pro", "name": "LTX 2.5 Pro", "kind": "video", "seconds": 6, "resolutions": [{"resolution": "720p"}]},
                {"id": "nano_banana_3", "name": "Nano Banana 3", "kind": "image"},
            ],
            "rows": [
                {"modelId": "ltx25_pro", "kind": "video", "variant": "720p · 6s"},
                {"modelId": "ltx25_pro", "kind": "video", "variant": "720p · 10s"},
            ],
        })
        vids = prov.catalog("video")
        imgs = prov.catalog("image")
        self.assertEqual(len(vids), 2)
        self.assertEqual(vids[0]["providers"][0]["durations"], [float(d) for d in range(5, 16)])
        self.assertEqual(vids[1]["providers"][0]["durations"], [6.0, 10.0])
        self.assertIsNone(vids[0]["providers"][0]["price_value"])
        self.assertEqual(len(imgs), 1)
        self.assertEqual(imgs[0]["providers"][0]["slug"], "nano_banana_3")
        est = asyncio.run(prov.estimate("mcp_tok", {"model": "vivix_w12"}))
        self.assertEqual(est, {"available": False})

    def test_sanitizes_tokens_and_rejects_mcp_is_error(self) -> None:
        tok = "mcp_0123456789abcdef0123456789abcdef"
        cleaned = self.mod._sanitize(f"Bearer {tok} leaked {tok}", tok)
        self.assertNotIn(tok, cleaned)
        with self.assertRaises(self.base.ProviderError) as ctx:
            self.mod._unwrap_mcp({"isError": True, "content": [{"type": "text", "text": f"Error {tok}"}]}, tok)
        self.assertNotIn(tok, ctx.exception.message)

    def test_enforces_quote_confirmation_gate_and_downloads_bytes_for_video_and_music(self) -> None:
        downloaded_urls = []
        prov = self.mod.AiboomProvider(
            download_fn=lambda url, max_b: (downloaded_urls.append((url, max_b)) or b"FAKE_MEDIA_BYTES", "video/mp4")
        )
        calls = []

        async def fake_call(key: str, name: str, args: dict) -> dict:
            calls.append((name, args))
            if name == "quote":
                return {"quoteToken": "qt_oh_1", "credits": 25}
            if name == "start":
                return {"jobId": "job_oh_55", "status": "queued"}
            if name == "status":
                if args["jobId"] == "job_oh_55":
                    return {"jobId": "job_oh_55", "status": "done", "resultUrl": "https://media.getaireels.com/v/oh_55.mp4"}
                return {
                    "jobId": args["jobId"],
                    "status": "done",
                    "tracks": [{"audioUrl": "https://media.getaireels.com/a/suno1.mp3"}],
                }
            raise AssertionError(f"Unexpected tool {name}")

        async def run():
            with patch.object(prov, "_call_tool", side_effect=fake_call):
                # Without quote_token AND without AIBOOM_AUTO_CONFIRM_QUOTE=1 -> must refuse auto-spend AND surface quote_token!
                with patch.dict(os.environ, {"AIBOOM_AUTO_CONFIRM_QUOTE": "0"}):
                    with self.assertRaises(self.base.ProviderError) as ctx:
                        await prov.start_video("mcp_11112222333344445555666677778888", {"model": "vivix_w12", "prompt": "test"})
                    self.assertIn("quote_token=qt_oh_1", ctx.exception.message)

                # Explicit quote_token succeeds without calling quote again and returns Output(content=bytes)
                job_id = await prov.start_video(
                    "mcp_11112222333344445555666677778888",
                    {
                        "model": "vivix_w12",
                        "quote_token": "qt_explicit_99",
                        "prompt": "neon city rain reflection",
                        "duration_secs": 5,
                        "resolution": "720p",
                        "aspect_ratio": "16:9",
                        "start_image_url": "https://cdn.example.com/frame.png",
                    },
                )
                st = await prov.video_status("mcp_11112222333344445555666677778888", job_id)
                self.assertEqual(st.state, "done")
                self.assertIsNone(st.outputs[0].url)
                self.assertEqual(st.outputs[0].content, b"FAKE_MEDIA_BYTES")

                # Reject unsupported n=0, n=2, top-level input_video_url, and video_url ref
                with self.assertRaises(self.base.ProviderError):
                    await prov.generate_image("mcp_11112222333344445555666677778888", {"model": "nano_banana_3", "n": 0, "prompt": "hi"})
                with self.assertRaises(self.base.ProviderError):
                    await prov.generate_image("mcp_11112222333344445555666677778888", {"model": "nano_banana_3", "n": 2, "prompt": "hi"})
                with self.assertRaises(self.base.ProviderError):
                    await prov.start_video(
                        "mcp_11112222333344445555666677778888",
                        {"model": "vivix_w12", "prompt": "hi", "input_video_url": "https://cdn.example.com/in.mp4"},
                    )
                with self.assertRaises(self.base.ProviderError):
                    await prov.start_video(
                        "mcp_11112222333344445555666677778888",
                        {"model": "vivix_w12", "prompt": "hi", "input_references": [{"type": "video_url", "video_url": {"url": "https://cdn.example.com/a.mp4"}}]},
                    )

                # Music with explicit quote_token returns (Output(content=bytes), None)
                out, usd = await prov.music(
                    "mcp_11112222333344445555666677778888",
                    {"quote_token": "qt_suno_1", "prompt": "synthwave beat"},
                )
                self.assertEqual(out.content, b"FAKE_MEDIA_BYTES")
                self.assertIsNone(usd)

        asyncio.run(run())
        self.assertEqual(len(downloaded_urls), 2)

    def test_rejects_nan_or_inf_quote_credits_and_notification_jsonrpc_error(self) -> None:
        prov = self.mod.AiboomProvider()

        async def run_bad_credits():
            for bad_val in (float("nan"), float("inf"), float("-inf"), 0, -5, True, "10", None):
                async def fake_bad_quote(_key, _name, _args, _v=bad_val):
                    return {"quoteToken": "qt_bad", "credits": _v}

                with patch.object(prov, "_call_tool", side_effect=fake_bad_quote):
                    with self.assertRaises(self.base.ProviderError):
                        await prov._resolve_quote_token("mcp_11112222333344445555666677778888", {}, {"modelId": "vivix_w12"})

        asyncio.run(run_bad_credits())

        # HTTP 200 with JSON-RPC error on notifications/initialized must fail handshake
        class _FakeResp:
            def __init__(self, status_code: int, payload: dict):
                self.status_code = status_code
                self._payload = payload
                self.text = str(payload)
                self.headers = {}

            def json(self):
                return self._payload

        class _FakeAsyncClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, _url, json=None, headers=None):
                if json["method"] == "initialize":
                    return _FakeResp(200, {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-03-26"}})
                return _FakeResp(200, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "init rejected"}})

        async def run_bad_init():
            with patch.object(self.mod.httpx, "AsyncClient", _FakeAsyncClient):
                with self.assertRaises(self.base.ProviderError) as ctx:
                    await prov._call_tool("mcp_11112222333344445555666677778888", "catalog", {})
                self.assertIn("init rejected", ctx.exception.message)

        asyncio.run(run_bad_init())

    def test_streamable_http_session_id_sse_404_reinit_and_no_raw_key_retention(self) -> None:
        prov = self.mod.AiboomProvider()
        secret_tok = "mcp_deadbeef111122223333444455556666"
        seen_sessions = []
        state = {"inits": 0, "fail_notif_once": True, "expire_once": True}

        class _SseResp:
            def __init__(self, status_code: int, text: str, headers: dict, payload=None):
                self.status_code = status_code
                self.text = text
                self.headers = headers
                self._payload = payload

            def json(self):
                if self._payload is None:
                    raise ValueError("not json")
                return self._payload

        class _SseClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, _url, json=None, headers=None):
                seen_sessions.append((headers or {}).get("Mcp-Session-Id"))
                if json["method"] == "initialize":
                    state["inits"] += 1
                    rid = json["id"]
                    return _SseResp(
                        200,
                        f'{{"jsonrpc":"2.0","id":{rid},"result":{{"protocolVersion":"2025-03-26"}}}}',
                        {"Mcp-Session-Id": f"sess_oh_{state['inits']}", "Content-Type": "application/json"},
                        {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-03-26"}},
                    )
                if json["method"] == "notifications/initialized":
                    if state["fail_notif_once"]:
                        state["fail_notif_once"] = False
                        return _SseResp(500, '{"error":"notif failed"}', {}, {"error": "notif failed"})
                    return _SseResp(202, "", {})
                if state["expire_once"]:
                    state["expire_once"] = False
                    return _SseResp(404, '{"error":"session expired"}', {}, {"error": "session expired"})
                req_id = json["id"]
                return _SseResp(
                    200,
                    f'event: message\ndata: [{{"jsonrpc":"2.0","id":9999,"result":{{"wrong":true}}}},{{"jsonrpc":"2.0","id":{req_id},"result":{{"structuredContent":{{"ok":true}}}}}}]\n\n',
                    {"Content-Type": "text/event-stream"},
                )

        async def run_sse():
            with patch.object(self.mod.httpx, "AsyncClient", _SseClient):
                # First call fails during notifications/initialized -> MUST clear session (not mark initialized!)
                with self.assertRaises(self.base.ProviderError):
                    await prov._call_tool(secret_tok, "catalog", {})
                self.assertEqual(len(prov._sessions), 0)
                # Second call initializes -> gets 404 expired session -> re-initializes -> parses SSE batch matching exact id!
                res = await prov._call_tool(secret_tok, "catalog", {})
                self.assertEqual(res, {"ok": True})

        asyncio.run(run_sse())
        self.assertEqual(state["inits"], 3)
        self.assertEqual(
            seen_sessions,
            [None, "sess_oh_1", None, "sess_oh_2", "sess_oh_2", None, "sess_oh_3", "sess_oh_3"],
        )
        # Raw Bearer token MUST NOT be retained in provider memory!
        self.assertNotIn(secret_tok, prov._sessions)
        self.assertEqual(len(prov._sessions), 1)
        fp = next(iter(prov._sessions.keys()))
        self.assertEqual(len(fp), 64)
        self.assertNotIn("deadbeef", fp)

        # Foreign JSON-RPC id (including Python bool True vs int 1!) AND non-JSON HTTP 200 MUST be rejected!
        class _ForeignIdClient:
            def __init__(self, *args, **kwargs):
                pass
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                return False
            async def post(self, _url, json=None, headers=None):
                return _SseResp(
                    200,
                    '{"jsonrpc":"2.0","id":true,"result":{"structuredContent":{"ok":true}}}',
                    {"Content-Type": "application/json"},
                    {"jsonrpc": "2.0", "id": True, "result": {"structuredContent": {"ok": True}}},
                )

        async def run_foreign():
            prov_fresh = self.mod.AiboomProvider()
            with patch.object(self.mod.httpx, "AsyncClient", _ForeignIdClient):
                # req_id == 1 vs id: True -> MUST NOT match in Python!
                with self.assertRaises(self.base.ProviderError) as ctx:
                    await prov_fresh._rpc(secret_tok, "tools/call", {"name": "catalog", "arguments": {}})
                self.assertIn("mismatched JSON-RPC response id", ctx.exception.message)

            # CancelledError during notifications/initialized MUST clear partial _sessions entry!
            class _CancelNotifClient:
                def __init__(self, *args, **kwargs):
                    pass
                async def __aenter__(self):
                    return self
                async def __aexit__(self, *args):
                    return False
                async def post(self, _url, json=None, headers=None):
                    if json["method"] == "initialize":
                        return _SseResp(
                            200,
                            f'{{"jsonrpc":"2.0","id":{json["id"]},"result":{{}}}}',
                            {"Mcp-Session-Id": "sess_cancel", "Content-Type": "application/json"},
                            {"jsonrpc": "2.0", "id": json["id"], "result": {}},
                        )
                    raise asyncio.CancelledError()

            with patch.object(self.mod.httpx, "AsyncClient", _CancelNotifClient):
                with self.assertRaises(asyncio.CancelledError):
                    await prov_fresh._ensure_initialized(secret_tok)
            self.assertEqual(len(prov_fresh._sessions), 0)

        asyncio.run(run_foreign())


if __name__ == "__main__":
    unittest.main()
