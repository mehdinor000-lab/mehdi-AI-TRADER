import os
import json
import time
import urllib.request
import urllib.parse
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer

TOKEN = os.getenv("TELEGRAM_TOKEN")
if not TOKEN:
    raise RuntimeError("TELEGRAM_TOKEN is not set")

BASE = f"https://api.telegram.org/bot{TOKEN}/"
paused = False
offset = 0


def api(method, data=None):
    url = BASE + method
    body = urllib.parse.urlencode(data or {}).encode()
    req = urllib.request.Request(url, data=body)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode())


def send(chat_id, text):
    api("sendMessage", {"chat_id": chat_id, "text": text})


def price(symbol):
    url = "https://data-api.binance.vision/api/v3/ticker/price?symbol=" + symbol
    with urllib.request.urlopen(url, timeout=15) as response:
        data = json.loads(response.read().decode())
    return data["price"]


def get_klines(symbol="BTCUSDT", interval="1h", limit=60):
    url = (
        "https://data-api.binance.vision/api/v3/klines"
        f"?symbol={symbol}&interval={interval}&limit={limit}"
    )
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=15) as response:
        data = json.loads(response.read().decode())
    return [float(k[4]) for k in data]


def sma(values, n):
    if len(values) < n:
        raise ValueError("داده کافی برای محاسبه میانگین وجود ندارد")
    return sum(values[-n:]) / n


def analyze(symbol="BTCUSDT"):
    closes = get_klines(symbol)
    fast = sma(closes, 10)
    slow = sma(closes, 50)
    last = closes[-1]

    if fast > slow:
        trend = "صعودی"
    elif fast < slow:
        trend = "نزولی"
    else:
        trend = "خنثی"

    return (
        f"{symbol}\n"
        f"قیمت آخرین کندل: {last:,.2f}\n"
        f"میانگین ۱۰ کندل: {fast:,.2f}\n"
        f"میانگین ۵۰ کندل: {slow:,.2f}\n"
        f"روند بر اساس میانگین‌ها: {trend}\n"
        "این تحلیل آزمایشی است و سیگنال قطعی معامله نیست."
    )


def handle(chat_id, command):
    global paused

    if command == "/start":
        send(chat_id, "سلام! به MEHDI AI TRADER خوش آمدی.\nبرای راهنما /help را بزن.")

    elif command == "/help":
        send(chat_id, "/status وضعیت ربات\n/price قیمت بیت‌کوین و اتریوم\n/signal تحلیل آزمایشی بیت‌کوین\n/markets بازارها\n/pause توقف\n/resume ادامه")

    elif command == "/status":
        send(chat_id, "ربات فعال است." if not paused else "ربات متوقف است.")

    elif command == "/price":
        try:
            btc = price("BTCUSDT")
            eth = price("ETHUSDT")
            send(chat_id, f"قیمت بازار:\nBTC: {btc} USDT\nETH: {eth} USDT")
        except Exception as error:
            print("Price error:", error)
            send(chat_id, "دریافت قیمت ناموفق بود. دوباره تلاش کن.")

    elif command == "/markets":
        send(chat_id, "بازارهای مورد بررسی:\nBitcoin\nEthereum\nGold و Forex در نسخه‌های بعدی")

    elif command == "/signal":
        try:
            send(chat_id, analyze("BTCUSDT"))
        except Exception as error:
            print("Analysis error:", error)
            send(chat_id, "تحلیل بازار ناموفق بود. کمی بعد دوباره تلاش کن.")

    elif command == "/pause":
        paused = True
        send(chat_id, "ربات متوقف شد.")

    elif command == "/resume":
        paused = False
        send(chat_id, "ربات دوباره فعال شد.")

    elif command == "/settings":
        send(chat_id, "تنظیمات در نسخه‌های بعدی اضافه می‌شود.")

    else:
        send(chat_id, "دستور نامعتبر است. /help را بزن.")


class PingHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, *args):
        pass


def run_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), PingHandler).serve_forever()


Thread(target=run_server, daemon=True).start()


def main():
    global offset
    print("MEHDI AI TRADER started")

    while True:
        try:
            result = api("getUpdates", {"offset": offset, "timeout": 25})

            for update in result.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message", {})
                chat = message.get("chat", {})
                text = message.get("text", "")

                if chat and text.startswith("/"):
                    command = text.split()[0].split("@")[0]
                    handle(chat["id"], command)

        except Exception as error:
            print("Telegram polling error:", error)
            time.sleep(5)


if __name__ == "__main__":
    main()
