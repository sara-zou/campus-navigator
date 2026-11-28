# End-to-end tests: a real Chromium (Playwright) drives the frontend against a live server on the repo's
# data/ (demo-university is the default campus). Separate from tests/, so plain `pytest` stays fast and
# browser-free. Run: cd server && .venv/bin/pytest tests_e2e   (once: .venv/bin/playwright install chromium)
# Needs internet: Leaflet loads from unpkg. OSM tiles are stubbed out.

import base64
import socket
import threading
import time

import pytest
import uvicorn
from playwright.sync_api import Page, expect

from api import create_app

# A 1x1 transparent PNG for every map tile: no traffic to OSM, and no failed-load console errors.
BLANK_TILE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def server_url():
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError("the test server didn't start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def app(page: Page, server_url):
    """The page, opened on the default campus with its buildings drawn. Fails the test on any console
    error or uncaught exception, so every test also checks for a clean console."""
    errors = []
    page.on("console", lambda msg: errors.append(f"console: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
    page.route("https://tile.openstreetmap.org/**", lambda route: route.fulfill(body=BLANK_TILE, content_type="image/png"))
    page.goto(server_url)
    expect(page.locator("path.door").first).to_be_visible()  # /buildings is drawn
    yield page
    assert errors == []

