import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi import FastAPI, UploadFile

from backend import main
from backend.security import LocalOnlyMiddleware, host_name, is_loopback, max_upload_mb

LIMIT = 4096


def small_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(LocalOnlyMiddleware, allowed_hosts=frozenset({"foliotrace.lan"}))

    @app.get("/read")
    def read() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/upload", max_body_size=LIMIT)
    async def upload(file: UploadFile) -> dict[str, int]:
        return {"size": len(await file.read())}

    @app.post("/json", max_body_size=1024)
    def json_body(payload: dict[str, str]) -> dict[str, int]:
        return {"keys": len(payload)}

    @app.delete("/thing")
    def delete() -> dict[str, bool]:
        return {"deleted": True}

    return app


def request(app: FastAPI, method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


class HostTests(TestCase):
    def test_loopback_names_are_local(self):
        for host in (
            "127.0.0.1:8000",
            "localhost:5173",
            "[::1]:8000",
            "app.localhost",
            "127.0.0.2",
        ):
            name = host_name(host)
            self.assertIsNotNone(name, host)
            self.assertTrue(is_loopback(name or ""), host)

    def test_other_names_are_not_local(self):
        for host in ("evil.example:8000", "127.0.0.1.evil.example", "192.168.1.5:8000"):
            self.assertFalse(is_loopback(host_name(host) or ""), host)

    def test_malformed_hosts_are_rejected(self):
        for host in (
            "",
            "127.0.0.1:abc",
            "[::1",
            "evil.example@localhost",
            "localhost/path",
        ):
            self.assertIsNone(host_name(host), host)

    def test_foreign_host_is_refused_even_for_reads(self):
        response = request(
            small_app(), "GET", "/read", headers={"host": "evil.example:8000"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["detail"], "This server only accepts local requests."
        )

    def test_configured_host_is_allowed(self):
        response = request(
            small_app(), "GET", "/read", headers={"host": "foliotrace.lan:8000"}
        )
        self.assertEqual(response.status_code, 200)


class OriginTests(TestCase):
    def test_same_origin_post_is_allowed(self):
        response = request(
            small_app(),
            "POST",
            "/json",
            json={"a": "b"},
            headers={"origin": "http://127.0.0.1:8000"},
        )
        self.assertEqual(response.status_code, 200)

    def test_vite_proxy_keeps_host_and_origin_in_step(self):
        headers = {"host": "localhost:5173", "origin": "http://localhost:5173"}
        response = request(small_app(), "DELETE", "/thing", headers=headers)
        self.assertEqual(response.status_code, 200)

    def test_requests_without_origin_are_allowed(self):
        response = request(small_app(), "DELETE", "/thing")
        self.assertEqual(response.status_code, 200)

    def test_cross_site_writes_are_refused(self):
        cases = [
            {"origin": "https://evil.example"},
            {"origin": "http://127.0.0.1:5173"},
            {"origin": "https://127.0.0.1:8000"},
            {"origin": "http://[::1"},
            {"origin": "http://127.0.0.1:8000/path"},
            {"origin": "null"},
            {"sec-fetch-site": "cross-site"},
            {"sec-fetch-site": "same-site"},
        ]
        for headers in cases:
            for method, url in (("POST", "/json"), ("DELETE", "/thing")):
                with self.subTest(headers=headers, method=method):
                    response = request(
                        small_app(), method, url, json={}, headers=headers
                    )
                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(
                        response.json()["detail"],
                        "Requests from other websites are not allowed.",
                    )

    def test_large_cross_site_upload_is_refused_as_cross_site(self):
        files = {"file": ("book.pdf", b"x" * (LIMIT * 2), "application/pdf")}
        headers = {"origin": "https://evil.example"}
        response = request(small_app(), "POST", "/upload", files=files, headers=headers)
        self.assertEqual(response.status_code, 403)

    def test_cross_site_reads_are_allowed(self):
        response = request(
            small_app(), "GET", "/read", headers={"origin": "https://evil.example"}
        )
        self.assertEqual(response.status_code, 200)


class BodySizeTests(TestCase):
    def test_upload_under_limit_is_accepted(self):
        files = {"file": ("book.pdf", b"x" * 1000, "application/pdf")}
        response = request(small_app(), "POST", "/upload", files=files)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"size": 1000})

    def test_upload_over_declared_length_is_refused(self):
        files = {"file": ("book.pdf", b"x" * (LIMIT * 2), "application/pdf")}
        response = request(small_app(), "POST", "/upload", files=files)
        self.assertEqual(response.status_code, 413)

    def test_streamed_upload_over_limit_is_refused(self):
        async def chunks() -> AsyncIterator[bytes]:
            yield b'--zz\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'
            for _ in range(8):
                yield b"x" * 1024

        response = request(
            small_app(),
            "POST",
            "/upload",
            content=chunks(),
            headers={"content-type": "multipart/form-data; boundary=zz"},
        )
        self.assertEqual(response.status_code, 413)

    def test_json_bodies_use_the_small_limit(self):
        response = request(small_app(), "POST", "/json", json={"a": "x" * 2048})
        self.assertEqual(response.status_code, 413)


class SettingsTests(TestCase):
    def test_upload_limit_defaults_and_validates(self):
        with patch.dict(os.environ, {"FOLIOTRACE_MAX_UPLOAD_MB": ""}):
            self.assertEqual(max_upload_mb(), 512)
        with patch.dict(os.environ, {"FOLIOTRACE_MAX_UPLOAD_MB": "20"}):
            self.assertEqual(max_upload_mb(), 20)
        for value in ("0", "-1", "big"):
            with (
                patch.dict(os.environ, {"FOLIOTRACE_MAX_UPLOAD_MB": value}),
                self.assertRaises(ValueError),
            ):
                max_upload_mb()

    def test_app_reports_upload_limit_and_refuses_foreign_writes(self):
        settings = request(main.app, "GET", "/api/settings")
        self.assertEqual(settings.json()["max_upload_mb"], main.MAX_UPLOAD_MB)
        response = request(
            main.app, "POST", "/api/books", headers={"origin": "https://evil.example"}
        )
        self.assertEqual(response.status_code, 403)

    def test_import_routes_accept_a_full_size_pdf(self):
        limits = {
            route.path: getattr(route, "max_body_size", None)
            for route in main.app.routes
            if getattr(route, "path", "") in {"/api/books", "/api/books/import"}
            and "POST" in getattr(route, "methods", set())
        }
        self.assertEqual(set(limits), {"/api/books", "/api/books/import"})
        for limit in limits.values():
            self.assertGreater(limit or 0, main.MAX_UPLOAD_MB * 1024 * 1024)

    def test_pdf_cap_excludes_multipart_allowance(self):
        with patch.object(main, "MAX_UPLOAD_MB", 1):
            files = {"file": ("book.pdf", b"x" * (1024 * 1024 + 1), "application/pdf")}
            for url in ("/api/books", "/api/books/import"):
                with self.subTest(url=url):
                    response = request(main.app, "POST", url, files=files)
                    self.assertEqual(response.status_code, 413)
                    self.assertIn("1 MB import limit", response.json()["detail"])

    def test_every_response_forbids_framing_and_sniffing(self):
        app = small_app()
        for response in (
            request(app, "GET", "/read"),
            request(app, "GET", "/read", headers={"Host": "evil.example"}),
            request(
                app, "DELETE", "/thing", headers={"Origin": "https://evil.example"}
            ),
        ):
            with self.subTest(status=response.status_code):
                self.assertEqual(response.headers["x-frame-options"], "DENY")
                self.assertEqual(
                    response.headers["content-security-policy"],
                    "frame-ancestors 'none'",
                )
                self.assertEqual(response.headers["x-content-type-options"], "nosniff")

    def test_pdf_range_response_keeps_security_headers(self):
        book_id = "a" * 64
        directory = Path(self.enterContext(TemporaryDirectory()))
        pdf = directory / f"{book_id}.pdf"
        pdf.write_bytes(b"%PDF-1.7")
        with (
            patch.object(
                main.library, "book", return_value={"id": book_id, "format": "pdf"}
            ),
            patch.object(main.library, "pdf_path", return_value=pdf),
        ):
            response = request(
                main.app,
                "GET",
                f"/api/books/{book_id}/pdf",
                headers={"Range": "bytes=0-4"},
            )
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, b"%PDF-")
        self.assertEqual(response.headers["content-type"], "application/pdf")
        self.assertEqual(response.headers["x-frame-options"], "DENY")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertEqual(
            response.headers["content-security-policy"], "frame-ancestors 'none'"
        )

    def test_frontend_page_revalidates_and_hashed_assets_are_cached(self):
        dist = Path(self.enterContext(TemporaryDirectory()))
        (dist / "assets").mkdir()
        (dist / "index.html").write_text("<!doctype html>")
        (dist / "assets" / "index-AbC12_d3.css").write_text("body{}")
        (dist / "assets" / "theme.css").write_text("body{}")
        (dist / "logo.svg").write_text("<svg/>")
        app = FastAPI()
        app.mount("/", main.FrontendFiles(directory=dist, html=True))
        for url, expected in (
            ("/", "no-cache"),
            ("/index.html", "no-cache"),
            ("/logo.svg", "no-cache"),
            ("/assets/theme.css", "no-cache"),
            ("/assets/index-AbC12_d3.css", "public, max-age=31536000, immutable"),
        ):
            with self.subTest(url=url):
                response = request(app, "GET", url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["cache-control"], expected)
                revalidated = request(
                    app, "GET", url, headers={"If-None-Match": response.headers["etag"]}
                )
                self.assertEqual(revalidated.status_code, 304)
                self.assertEqual(revalidated.headers["cache-control"], expected)

    def test_duplicate_origin_is_refused(self):
        response = request(
            small_app(),
            "DELETE",
            "/thing",
            headers=[
                ("origin", "https://evil.example"),
                ("origin", "http://127.0.0.1:8000"),
            ],
        )
        self.assertEqual(response.status_code, 403)

    def test_every_write_route_has_a_body_limit(self):
        for route in main.app.routes:
            methods = getattr(route, "methods", None) or set()
            if methods & {"POST", "PUT", "PATCH"}:
                with self.subTest(path=getattr(route, "path", "")):
                    self.assertIsNotNone(getattr(route, "max_body_size", None))
