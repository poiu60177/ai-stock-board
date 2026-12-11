"""選用的瀏覽器煙霧測試：需另外安裝 playwright（不在 requirements.txt）。

用法（專案根目錄）：py -X utf8 tests/ui_smoke.py
截圖寫到 .cache/shots/，請人工打開檢查。
"""
import glob
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / ".cache" / "shots"


def launch_browser(p):
    """依序嘗試：預設 chromium → msedge → chrome → Playwright 已安裝的 chromium 執行檔。"""
    attempts = [
        lambda: p.chromium.launch(),
        lambda: p.chromium.launch(channel="msedge"),
        lambda: p.chromium.launch(channel="chrome"),
    ]
    base = os.environ.get("LOCALAPPDATA", "")
    pattern = os.path.join(base, "ms-playwright", "chromium-*", "chrome-win*", "chrome.exe")
    for exe in sorted(glob.glob(pattern), reverse=True):
        attempts.append(lambda exe=exe: p.chromium.launch(executable_path=exe))
    last = None
    for attempt in attempts:
        try:
            return attempt()
        except Exception as e:  # 換下一種啟動方式
            last = e
    raise RuntimeError(f"找不到可用的瀏覽器：{last}")


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        browser = launch_browser(p)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto((ROOT / "index.html").as_uri())
        page.wait_for_selector("#chart canvas")
        page.wait_for_timeout(800)
        page.screenshot(path=str(SHOTS / "01-all.png"))

        quotes = page.locator("#quotes .quote-row").count()
        ticker = page.locator("#ticker .ticker-item").count()
        buttons = page.locator("#ranges button").count()
        print(f"報價列 {quotes}、跑馬燈項目 {ticker}、區間按鈕 {buttons}")
        if (quotes, ticker, buttons) != (8, 16, 5):
            errors.append("元件數量不符（預期 8 / 16 / 5）")

        page.click("#ranges button:has-text('6M')")
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS / "02-6m.png"))

        box = page.locator("#chart").bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.4)
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "03-hover.png"))

        page.locator("#quotes .quote-row").nth(0).click()
        page.wait_for_timeout(400)
        pressed = page.locator("#quotes .quote-row").nth(0).get_attribute("aria-pressed")
        page.screenshot(path=str(SHOTS / "04-toggled-off.png"))
        if pressed != "false":
            errors.append("點擊報價列後 aria-pressed 應為 false")

        browser.close()

    if errors:
        print("FAIL:", *errors, sep="\n  ")
        sys.exit(1)
    print("OK，截圖在 .cache/shots/")


if __name__ == "__main__":
    main()
