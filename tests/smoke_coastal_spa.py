"""Optional local browser smoke test. Provider data here are explicit synthetic fixtures."""
import sys,threading,json,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import serve_coastal_v10a as server

def main(browser=False):
    def fake(kind,points,variables,*args):
        return [dict(kind=kind,source="SYNTHETIC TEST FIXTURE",requested=list(x),grid=list(x),times=["2025-06-01T00:00:00Z","2025-06-01T01:00:00Z"],interval="hourly",series={v:[1.,2.] for v in variables},units={v:"test unit" for v in variables},retrieved="2025-06-01T00:00:00Z",model="fixture") for x in points]
    with patch.object(server.p,"get_series",side_effect=fake),ThreadingHTTPServer(("127.0.0.1",0),server.Handler) as http:
        t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
        url=f"http://127.0.0.1:{http.server_port}"
        try:
            def get(path):return urllib.request.urlopen(url+path,timeout=10).read()
            assert b"Global coastal observatory" in get("/")
            assert ET.fromstring(get("/coastline.kml")).tag.endswith("kml")
            assert json.loads(get("/data?kind=weather&lat=12.91&lon=74.85"))["source"]=="SYNTHETIC TEST FIXTURE"
            assert ET.fromstring(get("/live.kml?kind=rain&lat=12.91&lon=74.85")).find(".//{*}TimeStamp") is not None
            try:get("/data?kind=unknown")
            except urllib.error.HTTPError as e:assert e.code==400
            else:raise AssertionError("Invalid input not blocked")
            print("HTTP routes: 5/5 PASS")
            if browser:
                from playwright.sync_api import sync_playwright
                import shutil
                path=shutil.which("chromium") or shutil.which("google-chrome")
                with sync_playwright() as pw:
                    instance=pw.chromium.launch(executable_path=path,args=["--no-sandbox","--disable-dev-shm-usage"])
                    page=instance.new_page(viewport={"width":1200,"height":900})
                    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(url,wait_until="networkidle");page.locator("#map").wait_for()
                    assert page.locator("#map").evaluate("(c) => c.width>0 && c.height>0")
                    page.locator("#plus").click();page.locator("#reset").click()
                    page.locator("#fetch").click();page.wait_for_function("document.querySelector('#status').textContent.includes('SYNTHETIC TEST FIXTURE')")
                    assert "Download selected layer" in page.locator("#kml").inner_text()
                    assert page.locator("#data").inner_text()
                    # Mouse zoom then reset, coordinate inspection.
                    page.locator("#map").hover(position={"x":500,"y":220})
                    page.mouse.wheel(0,-100);page.locator("#reset").click()
                    assert not errors,errors
                    page.screenshot(path="/tmp/coastal_spa_internal_check.png")
                    instance.close()
                print("Chromium canvas render/zoom/reset/fetch/data/KML-link: PASS (mocked provider data)")
        finally:http.shutdown();t.join()
if __name__=="__main__":main("--browser" in sys.argv)
