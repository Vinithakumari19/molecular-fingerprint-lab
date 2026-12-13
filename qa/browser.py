"""Test a built SPA against the actual FastAPI app on an ephemeral loopback port."""

from pathlib import Path
import socket
import threading
import time
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright, expect
from backend.app import app

dist = Path(__file__).resolve().parents[1] / "frontend/dist"
test = FastAPI()
test.mount("/api", app)
test.mount("/assets", StaticFiles(directory=dist / "assets"))


@test.get("/{path:path}")
def spa(path: str):
    return FileResponse(dist / ("logo.svg" if path == "logo.svg" else "index.html"))


def check():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    base = "http://127.0.0.1:" + str(sock.getsockname()[1])
    server = uvicorn.Server(uvicorn.Config(test, log_level="error"))
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.05)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                channel="chrome", headless=True, args=["--enable-unsafe-swiftshader"]
            )
            page = browser.new_page(viewport={"width": 1400, "height": 900})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_default_timeout(12000)
            published = bool(page.request.get(base + "/api/benchmark").json()["runs"])
            for route in (
                "",
                "dashboard",
                "molecules",
                "simulations",
                "compare",
                "hydration",
                "ml-lab",
            ):
                page.goto(base + "/" + route, wait_until="networkidle")
                assert len(page.locator("body").inner_text()) > 80
                print(route or "home", flush=True)
                if route == "dashboard" and published:
                    expect(
                        page.get_by_text("Completed MD Runs", exact=True)
                    ).to_be_visible()
                    assert page.locator(".recharts-line-curve").count() == 2
                if route == "compare" and published:
                    expect(page.get_by_text("3 runs", exact=True)).to_have_count(2)
                    expect(
                        page.get_by_text("Hydration Data Loaded", exact=True)
                    ).to_be_visible()
                if route == "molecules":
                    page.get_by_placeholder("Search by name", exact=False).fill(
                        "1-propanol"
                    )
                    expect(
                        page.get_by_text("Simulation input SDF", exact=True)
                    ).to_be_visible()
                    page.get_by_role("button", name="Space filling").click()
                    expect(page.locator("canvas").first).to_be_visible()
                if route == "simulations" and published:
                    assert page.locator("details").count() == 6
                    page.locator("summary").first.click()
                    expect(page.locator("pre").first).to_contain_text("sha256")
                if route == "hydration":
                    if not published:
                        expect(
                            page.get_by_text("No validated production", exact=False)
                        ).to_be_visible()
                    else:
                        page.get_by_label("Seed", exact=True).select_option("202")
                        page.get_by_label("RDF site").select_option("g_nonpolar_carbon")
                        assert page.locator(".recharts-line-curve").count() == 2
                        page.get_by_label("Molecule", exact=True).select_option(
                            "methanol"
                        )
                        expect(
                            page.get_by_text("No production trajectory", exact=False)
                        ).to_be_visible()
                if route == "ml-lab" and published:
                    assert page.locator("table").count() == 3
                    expect(page.get_by_text("Linear SVM")).to_be_visible()
            page.route(
                "**/api/benchmark", lambda route: route.fulfill(status=503, body="{}")
            )
            page.goto(base + "/hydration", wait_until="networkidle")
            expect(page.get_by_role("button", name="Retry", exact=True)).to_be_visible()
            page.unroute("**/api/benchmark")
            page.get_by_role("button", name="Retry", exact=True).click()
            expect(
                page.get_by_text(
                    "Radial distribution" if published else "No validated production",
                    exact=False,
                ).first
            ).to_be_visible()
            assert not errors, errors
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    check()
