import os
import re
import time
import requests
from pathlib import Path

URL = "https://standknife.org/promo"
NOTES = Path("promo_notes.txt")

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0 Safari/537.36"
}

PROMO_RE = re.compile(r"\bCASE_[A-Za-z0-9]{4,}\b")


def fetch_promos():
    r = requests.get(URL, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return list(dict.fromkeys(PROMO_RE.findall(r.text)))


def send_telegram(text):
    api = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    r = requests.post(api, json={"chat_id": CHAT_ID, "text": text}, timeout=15)
    r.raise_for_status()


def main():
    seen = set()
    if NOTES.exists():
        seen.update(PROMO_RE.findall(NOTES.read_text(encoding="utf-8")))

    codes = fetch_promos()
    new_codes = [c for c in codes if c not in seen]

    for code in new_codes:
        with NOTES.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {code}\n")
        seen.add(code)
        send_telegram(f"🎮 Новый промокод StandKnife:\n{code}")
        print("Отправлен:", code)

    if not new_codes:
        print("Новых промокодов нет.")


if __name__ == "__main__":
    main()
