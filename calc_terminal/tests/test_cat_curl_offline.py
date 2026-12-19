"""Unit tests for hardened `cat curl`, monochrome offline BIOS banner, and offline arcade."""

from __future__ import annotations

import hashlib
import io
import pathlib
import tempfile
import types
import unittest
import urllib.error
import urllib.request
from unittest.mock import MagicMock, patch

from calc_terminal.commands import curl_cmd
from calc_terminal.commands import offline_arcade


class TestCatCurlHardeningAndOffline(unittest.TestCase):
    def setUp(self):
        self.curl = curl_cmd.CatCurl()

    def test_alias_map_is_immutable(self):
        self.assertIsInstance(curl_cmd.URL_ALIASES, types.MappingProxyType)
        with self.assertRaises(TypeError):
            curl_cmd.URL_ALIASES["evil.com"] = "example.com"  # type: ignore[index]

    def test_valid_cat_cli_rewrites(self):
        self.assertEqual(curl_cmd.resolve_url_alias("cat.cli"), "https://catx.vercel.app")
        self.assertEqual(curl_cmd.resolve_url_alias("http://cat.cli/feed.xml"), "https://catx.vercel.app/feed.xml")
        self.assertEqual(
            curl_cmd.resolve_url_alias("https://CAT.CLI/atom.xml?ref=cli#top"),
            "https://catx.vercel.app/atom.xml?ref=cli#top",
        )
        self.assertEqual(curl_cmd.resolve_url_alias("https://example.com/api"), "https://example.com/api")
        self.assertEqual(curl_cmd.resolve_url_alias("https://cat.cli.example.com"), "https://cat.cli.example.com")

    def test_rejections_userinfo_port_scheme_backslash_control(self):
        bad_urls = [
            "https://evil@cat.cli",
            "https://user:pass@cat.cli/feed.xml",
            "https://cat.cli:8443/api",
            "file://cat.cli/etc/passwd",
            r"https://cat.cli\@evil.com",
            "ftp://cat.cli/file",
            "javascript:alert(1)",
            "data:text/html,hi",
            "https://cat.cli/\x00evil",
            "https://cat.cli/ok\r\nX-Inject: 1",
        ]
        for bad in bad_urls:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    curl_cmd.resolve_url_alias(bad)
                code, _, err = self.curl.run(["curl", bad], capture_output=True)
                self.assertEqual(code, 3)
                self.assertIn("invalid URL rejected", err)

    def test_redirect_blocks_downgrade_and_strips_sensitive_headers(self):
        handler = curl_cmd._SafeRedirectHandler()
        req = urllib.request.Request(
            "https://catx.vercel.app/docs",
            headers={
                "Authorization": "Bearer secret-token",
                "Cookie": "sid=abc",
                "Proxy-Authorization": "Basic xyz",
                "Accept": "text/plain",
            },
        )
        with self.assertRaises(urllib.error.URLError):
            handler.redirect_request(req, None, 302, "Found", {}, "http://catx.vercel.app/docs")
        with self.assertRaises(urllib.error.URLError):
            handler.redirect_request(req, None, 302, "Found", {}, "file:///etc/passwd")
        redir = handler.redirect_request(req, None, 302, "Found", {}, "https://other.example.org/new")
        self.assertIsNotNone(redir)
        all_hdr_keys = {k.lower() for k in redir.headers} | {k.lower() for k in redir.unredirected_hdrs}
        self.assertNotIn("authorization", all_hdr_keys)
        self.assertNotIn("cookie", all_hdr_keys)
        self.assertNotIn("proxy-authorization", all_hdr_keys)
        self.assertIn("accept", all_hdr_keys)

    def test_response_size_cap(self):
        class HugeResp:
            def __init__(self):
                self._sent = 0

            def read(self, n):
                if self._sent > curl_cmd.MAX_RESPONSE_BYTES + 1024:
                    return b""
                self._sent += n
                return b"A" * n

        with self.assertRaises(ValueError):
            curl_cmd._read_bounded(HugeResp(), curl_cmd.MAX_RESPONSE_BYTES)

    def test_strip_unsafe_terminal_escapes(self):
        dirty = "ok\x1b]52;c;ZXZpbA==\x07\x1b[2J\x1b[31mhi\x1b[0m\x00\x07!"
        clean = curl_cmd.strip_unsafe_terminal_escapes(dirty)
        self.assertEqual(clean, "okhi!")
        self.assertNotIn("\x1b", clean)
        self.assertNotIn("\x00", clean)

    def test_ssl_context_enforces_tls12(self):
        import ssl

        ctx = curl_cmd._build_ssl_context(allow_insecure=False)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        if hasattr(ssl, "TLSVersion"):
            self.assertGreaterEqual(ctx.minimum_version, ssl.TLSVersion.TLSv1_2)

    @patch("urllib.request.build_opener")
    def test_offline_cat_cli_triggers_monochrome_bios_asset(self, mock_opener_builder):
        mock_opener = MagicMock()
        mock_opener.open.side_effect = urllib.error.URLError("getaddrinfo failed")
        mock_opener_builder.return_value = mock_opener

        code, out, err = self.curl.run(["curl", "cat.cli"], capture_output=True)
        self.assertEqual(code, 6)
        self.assertIn("CAT-BIOS v1.0.0", out)
        self.assertIn("█", out)
        self.assertNotIn("\x1b[", out)
        self.assertIn("offline fallback triggered", err)

        for key in ("MEOW", "QALA", "1984", "IDDQD", "UP UP DOWN DOWN LEFT RIGHT LEFT RIGHT B A"):
            egg = curl_cmd.lookup_offline_easter_egg(key)
            self.assertIsNotNone(egg)
            self.assertNotIn("\x1b[", egg)

    @patch("urllib.request.build_opener")
    def test_offline_github_and_external_url_trigger_arcade(self, mock_opener_builder):
        mock_opener = MagicMock()
        mock_opener.open.side_effect = urllib.error.URLError("connection refused")
        mock_opener_builder.return_value = mock_opener

        for target in ("https://github.com/kazizillani-oss/CAT_v1.0", "https://example.com"):
            with self.subTest(target=target):
                code, out, _ = self.curl.run(["curl", target], capture_output=True)
                self.assertEqual(code, 7)
                self.assertIn("LINK INTERRUPT / NO CARRIER", out)
                self.assertIn(target, out)
                self.assertNotIn("\x1b[", out)

        self.assertGreaterEqual(len(offline_arcade.GAMES), 22)
        self.assertIn("23", offline_arcade.SECRET_GAMES)
        for code in ("00", "42", "CATX", "KITTY", "BIOS"):
            egg = offline_arcade.lookup_easter_egg(code)
            self.assertIsNotNone(egg)
            self.assertEqual(egg["unlocks_secret"], "1")
            self.assertNotIn("\x1b[", egg["art"])

    def test_sha256_tamper_detection_blocks_both_triggers(self):
        with tempfile.TemporaryDirectory() as td:
            fake_txt = pathlib.Path(td) / "cat_cli_offline.txt"
            fake_txt.write_text("TAMPERED CONTENT", encoding="utf-8")
            ok, msg = curl_cmd.load_verified_offline_banner(fake_txt, curl_cmd.CAT_CLI_OFFLINE_SHA256)
            self.assertFalse(ok)
            self.assertIn("SHA-256 mismatch", msg)

            fake_py = pathlib.Path(td) / "offline_arcade.py"
            fake_py.write_text("raise RuntimeError('should never execute')\n", encoding="utf-8")
            ok2, mod, msg2 = curl_cmd.load_verified_offline_arcade(fake_py, curl_cmd.OFFLINE_ARCADE_SHA256)
            self.assertFalse(ok2)
            self.assertIsNone(mod)
            self.assertIn("SHA-256 mismatch", msg2)

            real_txt = pathlib.Path(curl_cmd.__file__).resolve().parent.parent / "assets" / "cat_cli_offline.txt"
            self.assertEqual(hashlib.sha256(real_txt.read_bytes()).hexdigest(), curl_cmd.CAT_CLI_OFFLINE_SHA256)
            real_py = pathlib.Path(curl_cmd.__file__).resolve().parent / "offline_arcade.py"
            self.assertEqual(hashlib.sha256(real_py.read_bytes()).hexdigest(), curl_cmd.OFFLINE_ARCADE_SHA256)

    def test_offline_arcade_non_interactive_skips_loop(self):
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = offline_arcade.launch_offline_arcade("https://example.com", interactive=False)
        self.assertEqual(rc, 0)
        self.assertIn("LINK INTERRUPT / NO CARRIER", buf.getvalue())
        self.assertNotIn("\x1b[", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
