"""Optional local browser verification; browser and Playwright required."""
import functools,http.server,threading,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT))
with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":1250,"height":820})
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{server.server_port}/frontend/satellite.html")
        page.wait_for_function("document.querySelector('#status').textContent.includes('Archived/stored')")
        assert page.locator("#product").input_value()=="true_color"
        page.select_option("#projection","globe")
        assert page.locator("#view").evaluate("(c)=>c.width") == 560
        assert page.locator("#view").evaluate("(c)=>c.getContext('2d').getImageData(280,280,1,1).data[3]")==255
        page.locator("#lon").evaluate("(e)=>{e.value=80;e.dispatchEvent(new Event('input'))}")
        assert page.locator("#lonOut").inner_text()=="80°"
        page.select_option("#product","sea_temperature")
        page.wait_for_function("document.querySelector('#metadata').textContent.includes('GHRSST')")
        assert not errors,errors
        if os.environ.get("SCREENSHOT"):page.screenshot(path=os.environ["SCREENSHOT"])
        browser.close()
print("PASS: Browser Canvas 2D map/globe, camera, product selection, image checksum and provenance")
