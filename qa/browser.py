"""Browser integration for a built SPA, mounted with FastAPI on loopback only."""

import argparse
import json
import os
import re
import socket
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app import app

if os.getenv("PLAYWRIGHT_PYTHON_PATH"):
    sys.path.append(os.environ["PLAYWRIGHT_PYTHON_PATH"])
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend/dist"
site = FastAPI()
site.mount("/api", app)
site.mount("/assets", StaticFiles(directory=DIST / "assets"))
ROUTES = {
    "": "Discover the",
    "dashboard": "Research Dashboard",
    "molecules": "Molecule Explorer",
    "simulations": "Simulation Workspace",
    "hydration": "Hydration analysis",
    "compare": "Molecular Comparison",
    "results": "Results & provenance",
    "ml-lab": "Machine learning lab",
}


@site.get("/{route:path}")
def spa(route: str):
    return FileResponse(DIST / ("logo.svg" if route == "logo.svg" else "index.html"))


def ready(page, route):
    expect(page.locator("main h1")).to_contain_text(ROUTES[route])
    expect(page.get_by_text(re.compile("API Online")).first).to_be_attached()
    if route in ("dashboard", "hydration", "compare"):
        expect(page.locator(".recharts-line-curve")).to_have_count(2)
    if route == "molecules":
        expect(page.locator("canvas").first).to_be_visible()
        expect(
            page.get_by_text(re.compile("RDKit ETKDG|Simulation input SDF"))
        ).to_be_visible()
    if route == "simulations":
        expect(page.locator("main details")).to_have_count(6)
    if route == "results":
        expect(page.locator("tbody tr")).to_have_count(6)
    if route == "ml-lab":
        expect(page.locator("main table")).to_have_count(3)
        expect(page.locator(".recharts-scatter-symbol")).to_have_count(6)
    page.wait_for_timeout(510)
    body = page.locator("main").inner_text()
    assert len(body) > 100 and not re.search(r"\b(NaN|undefined|Infinity)\b", body), (
        route,
        body[:200],
    )
    width = page.evaluate("document.documentElement.scrollWidth-innerWidth")
    assert width <= 1, (
        route,
        width,
        page.locator("main *").evaluate_all(
            "els=>els.filter(e=>e.getBoundingClientRect().right>innerWidth+2).slice(0,5).map(e=>e.outerHTML.slice(0,110))"
        ),
    )


def navigate(page, route, base, mobile=False):
    if mobile:
        page.get_by_label("Open navigation menu").click()
    link = page.locator(f'nav:visible a[href="/{route}"]')
    link.click()
    expect(page).to_have_url(base + "/" + route)
    if mobile:
        expect(page.locator("nav:visible")).to_have_count(0)
    ready(page, route)


def routes(page, base, shots, requests):
    for mobile in (False, True):
        size = "mobile" if mobile else "desktop"
        page.set_viewport_size(
            {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 960}
        )
        page.goto(base + "/")
        ready(page, "")
        if mobile:
            page.get_by_label("Open navigation menu").click()
            page.get_by_label("Close navigation menu").click()
            expect(page.locator("nav:visible")).to_have_count(0)
        for route in ROUTES:
            navigate(page, route, base, mobile)
            before = len(requests)
            page.reload()
            ready(page, route)
            page.wait_for_load_state("networkidle")
            endpoints = {item.split("?")[0] for item in requests[before:]}
            required = {
                "/api/health",
                "/api/categories",
                "/api/molecules",
                "/api/benchmark",
            }
            if route == "compare":
                required.add("/api/compare")
            if route == "molecules":
                assert any(i.endswith("/structure") for i in endpoints)
            assert required <= endpoints, (route, required - endpoints)
            assert page.locator("main .stacked").evaluate_all(
                "ts=>ts.every(t=>t.scrollWidth<=t.parentElement.clientWidth+1)"
            ), ("clipped table", route, size)
            if shots:
                target = shots / size
                target.mkdir(parents=True, exist_ok=True)
                page.screenshot(
                    path=target / f"{route or 'home'}.png",
                    full_page=True,
                    animations="disabled",
                )
            print(
                "PASS",
                size,
                "/" + route,
                "navigation, refresh, layout, API",
                flush=True,
            )
    navigate(page, "hydration", base, True)
    page.get_by_label("Molecule", exact=True).select_option("1-propanol")
    page.get_by_label("Seed", exact=True).select_option("303")
    expect(page.locator(".recharts-line-curve")).to_have_count(1)
    expect(page.locator("main details")).to_have_count(1)
    page.goto(base + "/no-such-page")
    expect(page).to_have_url(base + "/")
    print("PASS fallback redirect", flush=True)


def actions(page, base, pub, requests):
    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def text(value):
        return page.get_by_text(value, exact=False).first

    page.goto(base + "/")
    ready(page, "")
    for name, target in [
        ("Explore Molecule Registry", "molecules"),
        ("Compare Isomers", "compare"),
    ]:
        button(name).click()
        ready(page, target)
        navigate(page, "", base)
    button("Open Research Dashboard").click()
    ready(page, "dashboard")
    with page.expect_response("**/api/benchmark"):
        button("Refresh API").click()
    ready(page, "dashboard")
    page.get_by_label("Molecule", exact=True).select_option("2-propanol")
    expect(page.locator(".recharts-line-curve")).to_have_count(1)
    page.locator('main a[href="/molecules?category=sugar"]').click()
    expect(text("2 of 13 Shown")).to_be_visible()
    page.get_by_label("Search molecules").fill("not-in-catalogue")
    expect(text("No molecules match")).to_be_visible()
    button("Reset Filters").click()
    expect(text("13 of 13 Shown")).to_be_visible()
    search = page.get_by_label("Search molecules")
    search.fill("C3H8O")
    expect(text("2 of 13 Shown")).to_be_visible()
    page.get_by_role("button", name=re.compile("^2-Propanol", re.I)).click()
    expect(text("Registry ID: 2-propanol")).to_be_visible()
    expect(text("Simulation input SDF")).to_be_visible()
    # Exercise copy without changing the user's OS clipboard.
    page.evaluate(
        "Object.defineProperty(navigator,'clipboard',{value:{writeText:async v=>{window.copied=v}}})"
    )
    button("Copy").click()
    expect(button("Copied")).to_be_visible()
    assert (
        page.evaluate("window.copied") == page.locator("main code").first.inner_text()
    )
    canvas = page.locator("main canvas").first
    canvas.scroll_into_view_if_needed()
    page.wait_for_timeout(380)
    box = canvas.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    before = canvas.screenshot()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 80, y + 45, steps=12)
    page.mouse.up()
    after = canvas.screenshot()
    assert before != after, "Rotation did not change rendered pixels"
    page.mouse.move(x, y)
    page.mouse.wheel(0, -160)
    page.wait_for_timeout(240)
    zoom = canvas.screenshot()
    assert zoom != after, "Zoom did not change rendered pixels"
    count = len(requests)
    button("Space filling").click()
    expect(button("Ball and stick")).to_be_visible()
    assert canvas.screenshot() != zoom
    button("Ball and stick").click()
    assert not any(r.endswith("/structure") for r in requests[count:])
    search.fill("glucose")
    expect(text("RDKit ETKDG")).to_be_visible()
    page.get_by_label("Clear search").click()
    print(
        "PASS dashboard refresh, filters, selection, copy stub, SDF and RDKit, 3D rotation, zoom and styles",
        flush=True,
    )

    navigate(page, "simulations", base)
    for i, run in enumerate(pub["runs"]):
        d = page.locator("main details").nth(i)
        d.locator("summary").click()
        expect(d.locator("pre")).to_contain_text(run["sha256"])
        d.locator("summary").click()
    page.locator("#sim-molecule").select_option("glucose")
    page.locator("#sim-water").select_option("SPC/E")
    page.locator("#sim-temp").fill("300")
    page.locator("#sim-box").fill("1.6")
    page.locator("#sim-duration").fill("5")
    expect(text("SPC/E · 300 K · 1.6 nm padding · 5 ns")).to_be_visible()
    page.locator("#sim-duration").fill("-2")
    expect(text("Enter positive")).to_be_visible()
    expect(button("Offline execution")).to_be_disabled()
    print("PASS six simulation manifests and planner controls", flush=True)

    navigate(page, "hydration", base)
    mol = page.get_by_label("Molecule", exact=True)
    seed = page.get_by_label("Seed", exact=True)
    site = page.get_by_label("RDF site")
    paths = page.locator(".recharts-line-curve")
    values = page.locator("tbody tr").first.locator("td")
    expect(values.nth(1)).to_contain_text(
        f"{pub['stats']['1-propanol']['water_count']['mean']:.4f}"
    )
    for m in pub["ml"]["classes"]:
        mol.select_option(m)
        expect(paths).to_have_count(1)
        for r in [r for r in pub["runs"] if r["molecule"] == m]:
            seed.select_option(str(r["seed"]))
            expect(values.nth(1)).to_have_text(f"{r['features']['water_count']:.4f}")
            expect(page.locator("main details")).to_have_count(1)
            shapes = set()
            for k in ("g_polar_oxygen", "g_nonpolar_carbon", "g_heavy_total"):
                site.select_option(k)
                shapes.add(paths.first.get_attribute("d"))
            assert len(shapes) == 3 and all("NaN" not in s for s in shapes)
        seed.select_option("all")
    mol.select_option("methanol")
    expect(text("No production trajectory")).to_be_visible()
    expect(paths).to_have_count(0)
    expect(page.locator("main table")).to_have_count(0)
    mol.select_option("all")
    expect(paths).to_have_count(2)
    chart = page.locator(".recharts-wrapper").first
    chart.hover(position={"x": 310, "y": 170})
    expect(page.locator(".recharts-tooltip-wrapper")).to_contain_text("Å")
    print(
        "PASS two molecules × three seeds × three RDF sites, means, hover, missing and reset",
        flush=True,
    )

    navigate(page, "compare", base)
    expect(text("Hydration Data Loaded")).to_be_visible()
    with page.expect_response(
        re.compile(r"/compare\?molecule_a=glucose&molecule_b=fructose")
    ):
        button("C₆H₁₂O₆ Isomers").click()
    expect(text("Both molecules need")).to_be_visible()
    expect(paths).to_have_count(0)
    button("Pharmaceuticals").click()
    expect(text("Select exactly two")).to_be_visible()
    button("C₃H₈O Isomers").click()
    expect(paths).to_have_count(2)
    site.select_option("g_nonpolar_carbon")
    seed.select_option("202")
    expect(page.locator("main details")).to_have_count(2)
    for n in [1, 2]:
        page.get_by_role(
            "button", name=re.compile("^" + str(n) + "-Propanol", re.I)
        ).click()
    expect(text("0 selected")).to_be_visible()
    expect(paths).to_have_count(0)
    print(
        "PASS selected API pair, three presets, 0/1/2/3 selections and chart controls",
        flush=True,
    )

    navigate(page, "results", base)
    for key, value in pub["runs"][0]["features"].items():
        page.get_by_label("Measurement").select_option(key)
        expect(page.locator("tbody tr").first.locator("td").nth(2)).to_have_text(
            f"{value:.5f}"
        )
    page.locator("summary").first.click()
    expect(text(pub["runs"][0]["sha256"])).to_be_visible()
    page.locator('main a[href="/ml-lab"]').click()
    ready(page, "ml-lab")
    for i, s in enumerate(pub["ml"]["scores"]):
        d = page.locator("main details").nth(i)
        d.locator("summary").click()
        expect(d.locator("p")).to_have_count(6)
        expect(page.locator("main table").nth(i).locator("tbody td")).to_have_text(
            [str(n) for row in s["matrix"] for n in row]
        )
        d.locator("summary").click()
    page.locator(".recharts-scatter-symbol").first.hover()
    expect(page.locator(".recharts-tooltip-wrapper")).to_contain_text("seed")
    navigate(page, "results", base)
    page.locator('main a[href="/hydration"]').click()
    ready(page, "hydration")
    print(
        "PASS 16 descriptors, hash, three prediction tables, matrices and PCA hover",
        flush=True,
    )


def errors(page, base, pub):
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    from unittest.mock import patch

    def visible(message):
        expect(page.get_by_text(message, exact=False).first).to_be_visible()
        assert not re.search(
            r"\b(NaN|undefined|Infinity)\b", page.locator("main").inner_text()
        )

    def retry(label):
        page.get_by_role("button", name=label, exact=True).click()

    bench = "**/api/benchmark"
    curves = page.locator(".recharts-line-curve")
    # Simulate a network outage on the API while the static site remains reachable.
    page.route("**/api/**", lambda r: r.abort("connectionrefused"))
    page.goto(base + "/hydration")
    visible("Registry unavailable")
    expect(curves).to_have_count(0)
    page.unroute("**/api/**")
    retry("Retry Connection")
    ready(page, "hydration")
    print("PASS refused API connection and recovery", flush=True)

    page.route(
        "**/api/compare?*",
        lambda r: r.fulfill(
            status=500, json={"detail": "Comparison temporarily unavailable"}
        ),
    )
    page.goto(base + "/compare")
    visible("Comparison temporarily unavailable")
    expect(curves).to_have_count(0)
    page.unroute("**/api/compare?*")
    retry("Retry comparison")
    ready(page, "compare")
    page.route(
        "**/api/compare?*",
        lambda r: r.fulfill(json={"status": "success", "comparison": {}}),
    )
    page.reload()
    visible("Invalid comparison response")
    expect(curves).to_have_count(0)
    page.unroute("**/api/compare?*")
    page.route(
        "**/api/molecules/*/structure",
        lambda r: r.fulfill(status=503, json={"detail": "Structure unavailable"}),
    )
    page.goto(base + "/molecules")
    visible("3D view unavailable")
    page.unroute("**/api/molecules/*/structure")
    page.goto(base + "/molecules?category=invalid-id")
    visible("No molecules match")
    retry("Reset Filters")
    ready(page, "molecules")
    print(
        "PASS comparison HTTP 500, retry, missing structure and invalid selection",
        flush=True,
    )

    with TemporaryDirectory() as folder:
        path = Path(folder) / "hydration_features.csv"
        report = path.with_name("benchmark.json")
        with patch("backend.app.HYDRATION_DATA_PATH", path):
            page.goto(base + "/hydration")
            visible("No validated production results")
            report.write_bytes((ROOT / "data/benchmark.json").read_bytes())
            page.reload()
            visible("Production CSV or protocol file missing")
            path.write_text("corrupt,header\n")
            page.reload()
            visible("Production data failed validation")
            expect(curves).to_have_count(0)
            path.write_bytes((ROOT / "data/hydration_features.csv").read_bytes())
            data = json.loads(report.read_text())
            original = data.pop("ml")
            report.write_text(json.dumps(data))
            page.goto(base + "/ml-lab")
            visible("No evaluation available")
            data["ml"] = {"scores": original["scores"][:1]}
            report.write_text(json.dumps(data))
            page.reload()
            visible("Evaluation failed validation")
            expect(page.locator("main table")).to_have_count(0)
            navigate(page, "hydration", base)
            page.goto(base + "/ml-lab")
            visible("Evaluation failed validation")
    retry("Retry evaluation")
    ready(page, "ml-lab")
    print(
        "PASS real service with no publication, missing/malformed CSV, missing/invalid ML, isolation and retry",
        flush=True,
    )

    bad = deepcopy(pub)
    bad["runs"][0]["rdf"] = bad["runs"][0]["rdf"][:1]
    page.route(bench, lambda r: r.fulfill(json=bad))
    page.goto(base + "/hydration")
    visible("Incomplete or invalid production results")
    expect(curves).to_have_count(0)
    page.unroute(bench)
    page.route(
        bench,
        lambda r: r.fulfill(status=200, body="{", content_type="application/json"),
    )
    page.reload()
    visible("API returned invalid JSON")
    page.unroute(bench)
    bad = deepcopy(pub)
    bad["ml"]["points"] = []
    page.route(bench, lambda r: r.fulfill(json=bad))
    page.goto(base + "/ml-lab")
    visible("Evaluation failed validation")
    page.unroute(bench)
    print("PASS incomplete RDF, invalid JSON and malformed ML response", flush=True)

    delayed = []
    page.route(bench, lambda route: delayed.append(route))
    page.goto(base + "/hydration")
    visible("Loading production results")
    page.wait_for_timeout(900)
    visible("Loading production results")
    delayed.pop().continue_()
    ready(page, "hydration")
    page.reload()
    visible("Loading production results")
    expect(page.get_by_text("timed out after", exact=False)).to_be_visible(
        timeout=20000
    )
    page.unroute(bench)
    retry("Retry benchmark")
    ready(page, "hydration")
    print(
        "PASS delayed response, actual 15 s timeout, no stale chart and retry",
        flush=True,
    )


def check():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument(
        "--suite", choices=["routes", "actions", "errors", "all"], default="all"
    )
    args = parser.parse_args()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        base = "http://127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(site, log_level="error"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    channel="chrome",
                    headless=True,
                    args=["--enable-unsafe-swiftshader"],
                )
                print("Chrome", browser.version, "suite", args.suite, flush=True)
                page = browser.new_page(viewport={"width": 1440, "height": 960})
                page.set_default_timeout(9000)
                expect.set_options(timeout=9000)
                failures = []
                console = []
                requests = []
                page.on("pageerror", lambda exc: failures.append(str(exc)))
                page.on(
                    "console",
                    lambda msg: (
                        console.append(msg.text) if msg.type == "error" else None
                    ),
                )

                def observe(response):
                    u = urlsplit(response.url)
                    if u.path.startswith("/api/"):
                        requests.append(u.path + ("?" + u.query if u.query else ""))
                    if response.status >= 400:
                        failures.append(f"{response.status} {u.path}")

                page.on("response", observe)

                def failed(r):
                    if r.failure != "net::ERR_ABORTED":
                        failures.append((r.url, r.failure))

                page.on("requestfailed", failed)
                pub = page.request.get(base + "/api/benchmark").json()
                assert pub["ml_status"] == "verified" and len(pub["runs"]) == 6
                try:
                    if args.suite in ("all", "routes"):
                        routes(page, base, args.screenshots, requests)
                    if args.suite in ("all", "actions"):
                        page.set_viewport_size({"width": 1440, "height": 960})
                        actions(page, base, pub, requests)
                    assert not failures and not console, (failures, console)
                    print(
                        "PASS clean console and HTTP responses on healthy flows",
                        flush=True,
                    )
                    if args.suite in ("all", "errors"):
                        page.remove_listener("response", observe)
                        page.remove_listener("requestfailed", failed)
                        # Induced HTTP failures are expected only in this phase.
                        errors(page, base, pub)
                        unexpected = [
                            m
                            for m in console
                            if not m.startswith("Failed to load resource")
                        ]
                        assert not failures and not unexpected, (failures, unexpected)
                        print(
                            "PASS no uncaught errors in failure states, expected resource errors",
                            len(console),
                            flush=True,
                        )
                except Exception:
                    print(
                        "Failure at",
                        page.url,
                        "errors",
                        failures[:5],
                        console[:4],
                        flush=True,
                    )
                    raise
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            thread.join(5)


if __name__ == "__main__":
    check()
