import os
import threading
from pathlib import Path

import pyotp
import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from backend_api import create_app


@pytest.fixture
def server(tmp_path):
    assert Path("frontend/dist/index.html").exists(), "Build the React UI before pytest"
    app = create_app({"DATABASE": str(tmp_path/"browser.db"), "TESTING": True})
    httpd = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


@pytest.mark.parametrize("width", [375, 1280])
def test_journey(server, width):
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width":width, "height":850})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type=="error" else None)
        page.set_default_timeout(6000)
        page.goto(server)
        button = lambda name: page.get_by_role("button", name=name, exact=True)
        button("Register").click()
        assert page.locator("input:invalid").count() >= 1
        page.get_by_label("Email").fill("qa@example.test")
        page.get_by_label("Password").fill("a long test password")
        button("Register").click()
        key = page.get_by_test_id("secret").inner_text()
        button("Login").click()
        button("Back").click()
        button("Login").click()
        page.get_by_label("Authenticator code").fill(pyotp.TOTP(key).now())
        button("Verify OTP").click()
        expect(page.get_by_text("healthy", exact=True)).to_be_visible()
        page.get_by_role("link", name="Records").click()
        expect(page.get_by_text("No records yet")).to_be_visible()
        label = "<b>résumé 東京</b>"
        page.get_by_label("Record label").fill(label)
        button("Save record").click()
        expect(page.get_by_text(label, exact=True)).to_be_visible()
        assert not page.locator("b").count()
        page.reload()
        button("Archive").click()
        expect(page.get_by_text("Archived", exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("link", name="Dashboard").click()
        expect(page.get_by_text("healthy", exact=True)).to_be_visible()
        button("Logout").click()
        expect(page).to_have_url(server+"/login")
        page.reload()
        expect(button("Login")).to_be_visible()
        assert not errors
        assert not page.evaluate("sessionStorage.getItem('token')")
        page.evaluate("sessionStorage.setItem('token', 'expired')")
        page.route("**/health", lambda route: route.abort())
        page.goto(server+"/")
        expect(page.get_by_role("alert")).to_be_visible()
        page.goto(server+"/attacks")
        expect(page).to_have_url(server+"/login")
        browser.close()
