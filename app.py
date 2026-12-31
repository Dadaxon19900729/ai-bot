import os, threading, time, requests, base64
from flask import Flask
app = Flask(__name__)
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI = os.environ.get("GEMINI_KEY", "")
API = f"https://api.telegram.org/bot{TOKEN}"

def send(chat, text):
    requests.post(f"{API}/sendMessage", json={"chat_id": chat, "text": text[:4000]})

def ai(text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI}"
    prompt = "Sen professional tarjimonсан. Yuborilgan gapning ma'nosini juda aniq va tiniq tarjima qil, har bir so'zning ma'nosini to'g'ri yetkaz, grammatika xatosi qilma, tabiiy tilda yoz. Gapni 4 tilda yoz, har birini yangi qatordan: 🇺🇿 o'zbekcha, 🇹🇷 turkcha, 🇷🇺 ruscha, 🇬🇧 inglizcha. Faqat tarjimalarni yoz, boshqa gap qo'shma. Gap: " + text
    r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
    d = r.json()
    if "candidates" not in d:
        return str(d)[:500]
    return d["candidates"][0]["content"]["parts"][0]["text"]

def ai_voice(file_id):
    f = requests.get(f"{API}/getFile", params={"file_id": file_id}, timeout=30).json()
    path = f["result"]["file_path"]
    data = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=30).content
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI}"
    prompt = "Bu ovozlik xabarni diqqat bilan tingla. Aytilgan gapning ma'nosini juda aniq va tiniq tarjima qil, har bir so'zning ma'nosini to'g'ri yetkaz, grammatika xatosi qilma, tabiiy tilda yoz. Gapni 4 tilda yoz, har birini yangi qatordan: 🇺🇿 o'zbekcha, 🇹🇷 turkcha, 🇷🇺 ruscha, 🇬🇧 inglizcha. Faqat tarjimalarni yoz, boshqa gap qo'shma."
    parts = [{"text": prompt}, {"inline_data": {"mime_type": "audio/ogg", "data": base64.b64encode(data).decode()}}]
    r = requests.post(url, json={"contents": [{"parts": parts}]}, timeout=60)
    d = r.json()
    if "candidates" not in d:
        return str(d)[:500]
    return d["candidates"][0]["content"]["parts"][0]["text"]

def bot():
    offset = 0
    while True:
        try:
            r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 30}, timeout=40)
            for u in r.json().get("result", []):
                offset = u["update_id"] + 1
                m = u.get("message", {})
                text = m.get("text", "")
                chat = m.get("chat", {}).get("id")
                voice = m.get("voice")
                if not chat:
                    continue
                try:
                    if voice:
                        send(chat, ai_voice(voice["file_id"]))
                    elif text == "/start":
                        send(chat, "Salom! Gap yoz yoki ovozlik yubor, 4 tilga aniq tarjima qilaman: o'zbek, turk, rus, ingliz.")
                    elif text:
                        send(chat, ai(text))
                except Exception as e:
                    send(chat, "Xato bo'ldi, qayta urinib ko'r.")
        except Exception:
            time.sleep(3)

@app.route("/")
def home():
    return "Bot ishlayapti"

threading.Thread(target=bot, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
