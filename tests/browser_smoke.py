"""Optional Chromium integration check (requires playwright and a local Chromium executable)."""
import http.server,threading,functools,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
Handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT/"frontend"))
with http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
    t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":1100,"height":800})
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_function("document.querySelector('#status').textContent.includes('NOAA')")
        assert "2026-12-14" in page.locator("#status").inner_text()
        page.select_option("#projection","globe")
        page.wait_for_timeout(500)
        assert page.locator("#base").evaluate("(c)=>c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data[3]") == 255
        page.select_option("#layer","temperature")
        assert "temperature" in page.locator("#legend").inner_text().lower()
        page.select_option("#layer","pm25")
        assert "unavailable" in page.locator("#status").inner_text().lower()
        page.select_option("#layer","wind")
        page.click("#pause");assert "Resume" in page.locator("#pause").inner_text()
        page.click("#reload")
        page.wait_for_function("document.querySelector('#status').textContent.includes('NOAA')")
        assert not errors,errors
        if os.environ.get("SCREENSHOT"):page.screenshot(path=os.environ["SCREENSHOT"])
        browser.close()
    server.shutdown()
print("PASS: Chromium Canvas 2D field rendering, projection, unavailable PM, particle pause, reload")
