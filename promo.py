import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

URL = "https://standknife.org/promo"
NOTES = Path("promo_notes.txt")

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}

PROMO_RE = re.compile(r"CASE_[A-Za-z0-9]{4,}")


def extract_codes(*texts):
    found = []
    for text in texts:
        if not text:
            continue
        found.extend(PROMO_RE.findall(text))
    return list(dict.fromkeys(found))


def fetch_with_requests():
    r = requests.get(
        URL,
        headers=HEADERS,
        params={"_": int(time.time())},
        timeout=20,
    )
    r.raise_for_status()
    print("Requests HTTP:", r.status_code, "len:", len(r.text))
    return extract_codes(r.text)


def fetch_with_playwright():
    try:
        import playwright  # noqa
    except ImportError:
        print("Устанавливаю playwright...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--quiet", "playwright"]
        )

    subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    from playwright.sync_api import sync_playwright

    def launch_browser(p):
        return p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
            ],
        )

    with sync_playwright() as p:
        try:
            browser = launch_browser(p)
        except Exception as e:
            print("Ставлю системные зависимости Chromium:", e)
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "playwright",
                    "install",
                    "--with-deps",
                    "chromium",
                ],
                check=False,
            )
            browser = launch_browser(p)

        context = browser.new_context(
            user_agent=HEADERS["User-Agent"],
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            viewport={"width": 1280, "height": 800},
            extra_http_headers={
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
            },
        )
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        page = context.new_page()
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print("goto warning:", e)

        try:
            page.wait_for_function(
                "() => /CASE_[A-Za-z0-9]{4,}/.test(document.documentElement.innerHTML)",
                timeout=15000,
            )
        except Exception:
            page.wait_for_timeout(3000)

        body_text = page.inner_text("body")
        html = page.content()
        browser.close()

    codes = extract_codes(html, body_text)
    print("Playwright найденные коды:", codes)
    if not codes:
        print("HTML превью:", html[:500])
    return codes


def fetch_promos():
    try:
        codes = fetch_with_playwright()
        if codes:
            return codes
        print("Playwright не нашёл коды, пробую requests...")
    except Exception as e:
        print("Ошибка Playwright:", e)

    return fetch_with_requests()


def send_telegram(code):
    api = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": f"🎮 Новый промокод StandKnife:\n<code>{code}</code>",
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    r = requests.post(api, json=payload, timeout=15)
    r.raise_for_status()


def main():
    seen = set()
    if NOTES.exists():
        seen.update(PROMO_RE.findall(NOTES.read_text(encoding="utf-8")))

    codes = fetch_promos()
    new_codes = [c for c in codes if c not in seen]

    for code in new_codes:
        send_telegram(code)
        with NOTES.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {code}\n")
        seen.add(code)
        print("Отправлен:", code)

    if not new_codes:
        print("Новых промокодов нет. Всего найдено:", len(codes))


if __name__ == "__main__":
    main()
