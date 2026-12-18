"""Optional headless Chromium smoke test. pip install playwright; set CHROMIUM_BIN."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
import os,shutil
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
def main():
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=ROOT))
    th=Thread(target=server.serve_forever,daemon=True);th.start()
    base=f"http://127.0.0.1:{server.server_address[1]}/frontend/timeline_examples/"
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or shutil.which("chromium"),headless=True,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1100,"height":800})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            for example,frames in (("synthetic_forecast_wind",6),("synthetic_ocean_ocean_speed",5),("noaa_atmos_forecast_wind",2),("archived_noaa_single_wind",1)):
                page.goto(base+example+"/index.html")
                page.wait_for_function(f"document.getElementById('date').options.length==={frames}",timeout=30000)
                assert f"frame 1/{frames}" in page.locator("#status").inner_text()
                assert ("SYNTHETIC" in page.locator("#status").inner_text())==example.startswith("synthetic")
                page.locator("#projection").select_option("globe")
                page.locator("#projection").select_option("map")
                if frames>1:
                    page.locator("#next").click();assert f"frame 2/{frames}" in page.locator("#status").inner_text()
                    page.locator("#date").select_option("0")
                    page.locator("#speed").select_option("300")
                    page.locator("#play").click()
                    page.wait_for_function("Number(document.getElementById('frame').value)>0",timeout=10000)
                    # Date selection stops playback; selecting final frame disables Next.
                    page.locator("#date").select_option(str(frames-1))
                    assert page.locator("#next").is_disabled()
                    assert page.locator("#play").inner_text()=="Play"
                else:assert page.locator("#play").is_disabled()
                print("PASS Chromium:",example)
            assert not errors,errors
            browser.close()
    finally:server.shutdown()
if __name__=="__main__":main()
