"""Optional real-browser checks (requires selenium and Firefox)."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from urllib.parse import quote, urlsplit

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        if code == 404:
            body = (ROOT / "site/404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        else:
            super().send_error(code, message, explain)


def main():
    os.environ.setdefault("SE_CACHE_PATH", "/tmp/hearts4kids-selenium-cache")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT / "site")))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = "http://127.0.0.1:" + str(server.server_port)
    options = Options()
    options.add_argument("-headless")
    options.set_capability("webSocketUrl", True)
    options.page_load_strategy = "eager"
    previews = ROOT / "private/previews"
    previews.mkdir(parents=True, exist_ok=True, mode=0o700)
    checks = []
    external_images = set()
    try:
        with webdriver.Firefox(options=options) as browser:
            browser.set_page_load_timeout(30)
            wait = WebDriverWait(browser, 15)
            for label, width, height in (("desktop", 1440, 1000), ("tablet", 768, 1024), ("mobile", 390, 844), ("small-mobile", 320, 800)):
                browser.browsing_context.set_viewport(context=browser.current_window_handle,
                    viewport={"width": width, "height": height}, device_pixel_ratio=1)
                for path in ("/", "/mission-report/", "/sponsors/", "/donate/"):
                    browser.get(origin + path)
                    wait.until(lambda b: b.find_elements(By.TAG_NAME, "h1"))
                    assert browser.execute_script("return innerWidth") == width
                    browser.execute_script("document.querySelectorAll('img').forEach(i=>i.loading='eager')")
                    browser.execute_script("document.querySelectorAll('iframe').forEach(i=>i.loading='eager')")
                    wait.until(lambda b: b.execute_script("return [...document.images].filter(i=>new URL(i.src).origin===location.origin).every(i=>i.complete&&i.naturalWidth>0)"))
                    overflow = browser.execute_script("return document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
                    assert not overflow, f"Horizontal overflow on {label} {path}"
                    if path == "/":
                        update = browser.find_element(By.CSS_SELECTOR, ".mission-update")
                        assert "October 2026" in update.get_attribute("textContent")
                        assert "16 children received free heart surgery!" in update.text
                        for name in ("mission-report-2026.pdf", "newsletter-2026.pdf"):
                            assert update.find_element(By.CSS_SELECTOR, f'a[href="/assets/documents/{name}"]').is_displayed()
                    for image in browser.find_elements(By.TAG_NAME, "img"):
                        src = image.get_attribute("src")
                        if urlsplit(src).netloc != urlsplit(origin).netloc and browser.execute_script("return arguments[0].complete && !arguments[0].naturalWidth", image):
                            external_images.add(src)
                    if label in ("desktop", "mobile"):
                        slug = path.strip("/") or "home"
                        browser.get_full_page_screenshot_as_file(str(previews / f"{slug}-{label}.png"))
                    checks.append(f"{label} {path}: no overflow; local images loaded")
            browser.get(origin + "/")
            browser.find_element(By.CSS_SELECTOR, ".mobile-menu summary").click()
            donate = browser.find_element(By.CSS_SELECTOR, '.mobile-menu a[href="/donate/"]')
            assert donate.is_displayed()
            donate.click()
            wait.until(lambda b: b.current_url.endswith("/donate/"))
            assert browser.find_element(By.CSS_SELECTOR, 'a[href="https://givealittle.co.nz/org/hearts4kids"]')
            checks.append("Mobile menu navigates to Donate; Givealittle link preserved")
            assert browser.find_element(By.ID, "account-number").text == "38-9016-0867144-01"
            checks.append("Original bank account number preserved")
            browser.find_element(By.CSS_SELECTOR, ".copy-account").click()
            wait.until(lambda b: b.find_element(By.CSS_SELECTOR, ".copy-status").text == "Account number copied.")
            checks.append("Bank account copy button succeeds")
            browser.get(origin + "/mission-report/")
            all_cards = browser.find_elements(By.CSS_SELECTOR, "[data-document-kind]")
            assert len(all_cards) == 15
            assert "2026" in browser.find_element(By.CSS_SELECTOR, ".document-year h2").text
            for category, expected in (("newsletter", 4), ("media", 1), ("report", 10), ("all", 15)):
                browser.find_element(By.CSS_SELECTOR, f'[data-document-filter="{category}"]').click()
                visible = [card for card in all_cards if card.is_displayed()]
                assert len(visible) == expected, (category, len(visible))
                assert browser.find_element(By.ID, "document-count").text.startswith(str(expected))
            checks.append("All 15 documents present with 2026 first; report/newsletter/media filters work")
            redirects = json.loads((ROOT / "content/legacy-urls.json").read_text())
            legacy_image = next(path for path in redirects if path.endswith("logo_white_bg.png"))
            browser.get(origin + legacy_image)
            wait.until(lambda b: urlsplit(b.current_url).path == redirects[legacy_image])
            checks.append("Old WordPress image URL reaches its new asset URL through the custom 404")
            legacy_pdf = next(path for path in redirects if path.endswith("Mission-Report-October-2025.pdf"))
            browser.get(origin + legacy_pdf)
            wait.until(lambda b: urlsplit(b.current_url).path == redirects[legacy_pdf])
            checks.append("Old report PDF URL reaches assets/documents through the custom 404")
            browser.get(origin + "/")
            browser.find_element(By.CSS_SELECTOR, ".film-preview").click()
            iframe = browser.find_element(By.CSS_SELECTOR, ".film iframe")
            assert iframe.get_attribute("src").startswith("https://player.vimeo.com/video/155610711?")
            assert iframe.get_attribute("title")
            checks.append("Film preview creates the original Vimeo player on demand")
            browser.get(origin + "/search/?q=report")
            wait.until(lambda b: "Searching" not in b.find_element(By.ID, "search-status").text)
            results = browser.find_elements(By.CSS_SELECTOR, "#search-results a")
            assert any("mission-report" in a.get_attribute("href") for a in results)
            checks.append("Browser search finds Reports & Newsletters")
            query = '<img src=x onerror="alert(1)">'
            browser.get(origin + "/search/?q=" + quote(query))
            wait.until(lambda b: "No results" in b.find_element(By.ID, "search-status").text)
            assert not browser.find_elements(By.CSS_SELECTOR, "#search-status img")
            checks.append("Search query is displayed as text")
        result = {"checks": checks, "unavailable_external_images": sorted(external_images)}
        (ROOT / "private/browser-checks.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
