"""Save real etrain.info pages into tests/fixtures so parsers can be tested offline.

Run from backend/:  .venv/bin/python tools/capture_fixtures.py

What it saves:
  station_code.js            - the full station list (plain HTTP, no browser needed)
  trains_bnj_sdah.html       - rendered <tr data-train> rows for Bangaon Jn -> Sealdah
  fare_bnj_sdah_33812.json   - fare-calculator cell text for a local train
  fare_hwh_ndls.json         - fare-calculator cell text for a long-distance train
  fare_bnj_koaa_30342.json   - a train that ends at KOAA, not SDAH (selects check)

It also prints whether a URL with a wrong name slug still works (see SLUG_PROBE).
Finding 2026-11-27: only the codes matter - X-BNJ-to-Y-SDAH and BNJ-to-SDAH both list 30 trains.
Finding 2026-11-27: the fare calculator preselects the train's own end points (30342 -> BNJ/MJT),
not the searched pair, so the scraper must select src/dest itself.
"""
import json
import pathlib
import httpx
from playwright.sync_api import sync_playwright

FIX = pathlib.Path(__file__).resolve().parent.parent / "tests" / "fixtures"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"

# JS run in the page: cell-text matrix of the table holding the fare calculator.
READ_FARE_TABLE = """() => {
  const t = document.querySelector('select[name=src]').closest('table');
  return {
    src: document.querySelector('select[name=src]').value,
    dest: document.querySelector('select[name=dest]').value,
    rows: [...t.querySelectorAll('tr')].map(r => [...r.cells].map(c => c.innerText.trim())),
    stops: [...document.querySelectorAll('select[name=src] option')].map(o => ({code: o.value, name: o.textContent.trim()}))
  };
}"""


def capture_fare(page, url, train_no, out_name):
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector("tr[data-train]")
    row = page.locator(f'tr[data-train*=\'"num":"{train_no}"\']').first
    row.locator("td:nth-child(4)").click()  # departure-time cell; opens the detail panel
    page.click("a.falcsmenu:visible")
    page.wait_for_selector("select[name=src]")
    page.wait_for_timeout(1000)
    data = page.evaluate(READ_FARE_TABLE)
    (FIX / out_name).write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(out_name, "src/dest =", data["src"], data["dest"])


def main():
    FIX.mkdir(parents=True, exist_ok=True)
    js = httpx.get("https://etrain.info/jscss/station_code.js", headers={"User-Agent": UA}, timeout=30).text
    (FIX / "station_code.js").write_text(js)

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        page = b.new_page()
        page.goto("https://etrain.info/trains/Bangaon-Jn-BNJ-to-Sealdah-SDAH", wait_until="domcontentloaded")
        page.wait_for_selector("tr[data-train]")
        rows = page.eval_on_selector_all("tr[data-train]", "els => els.map(e => e.outerHTML)")
        (FIX / "trains_bnj_sdah.html").write_text("<table>\n" + "\n".join(rows) + "\n</table>\n")
        print("trains rows:", len(rows))

        capture_fare(page, "https://etrain.info/trains/Bangaon-Jn-BNJ-to-Sealdah-SDAH", "33812", "fare_bnj_sdah_33812.json")
        capture_fare(page, "https://etrain.info/trains/Bangaon-Jn-BNJ-to-Sealdah-SDAH", "30342", "fare_bnj_koaa_30342.json")
        page.goto("https://etrain.info/trains/Howrah-Jn-HWH-to-New-Delhi-NDLS", wait_until="domcontentloaded")
        page.wait_for_selector("tr[data-train]")
        first = json.loads(page.get_attribute("tr[data-train] >> nth=0", "data-train"))["num"]
        capture_fare(page, "https://etrain.info/trains/Howrah-Jn-HWH-to-New-Delhi-NDLS", first, "fare_hwh_ndls.json")

        # SLUG_PROBE: does etrain care about the name part of the URL?
        for probe in ["https://etrain.info/trains/X-BNJ-to-Y-SDAH", "https://etrain.info/trains/BNJ-to-SDAH"]:
            page.goto(probe, wait_until="domcontentloaded")
            try:
                page.wait_for_selector("tr[data-train]", timeout=8000)
                n = page.locator("tr[data-train]").count()
            except Exception:
                n = 0
            print("SLUG_PROBE", probe, "rows:", n)
        b.close()


if __name__ == "__main__":
    main()
