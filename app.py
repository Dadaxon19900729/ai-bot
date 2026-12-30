import os, threading, time, requests
from flask import Flask
app = Flask(__name__)
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"

def send(chat, text):
    requests.post(f"{API}/sendMessage", json={"chat_id": chat, "text": text}, timeout=10)

def bot():
    offset = 0
    while True:
        try:
            r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 30}, timeout=35).json()
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                m = u.get("message", {})
                text = m.get("text", "")
                chat = m.get("chat", {}).get("id")
                if chat and text:
                    if text == "/start":
                        send(chat, "Salom! Men ishlayapman.")
                    else:
                        send(chat, f"Sen yozding: {text}")
        except Exception:
            time.sleep(3)

threading.Thread(target=bot, daemon=True).start()

@app.route("/")
def home():
    return "Bot ishlayapti"
