import os, threading, time, requests, base64
from flask import Flask
app = Flask(__name__)
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI = os.environ.get("GEMINI_KEY", "")
API = f"https://api.telegram.org/bot{TOKEN}"
MODEL = "gemini-3.5-flash-lite"

def send(chat, text):
    requests.post(f"{API}/sendMessage", json={"chat_id": chat, "text": text[:4000]})

def gemini(parts):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI}"
    r = requests.post(url, json={"contents": [{"parts": parts}]}, timeout=60)
    d = r.json()
    if "candidates" not in d:
        return str(d)[:500]
    return d["candidates"][0]["content"]["parts"][0]["text"]

PROMPT = "Sen Yordamchi AI san. Qoidalar: 1) Oddiy gap yoki so'z yuborilsa, ma'nosini aniq va tiniq qilib 4 tilda yoz, har birini yangi qatordan: 🇺🇿 o'zbekcha, 🇹🇷 turkcha, 🇷🇺 ruscha, 🇬🇧 inglizcha. 2) Ariza, e'lon, xat yozishni so'rasa, tayyor qilib yozib ber. 3) Savol so'rasa, o'zbekcha qisqa va aniq javob ber. Xabar: "

def ai(text):
    return gemini([{"text": PROMPT + text}])

def download(file_id):
    f = requests.get(f"{API}/getFile", params={"file_id": file_id}, timeout=30).json()
    path = f["result"]["file_path"]
    return requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=30).content

def ai_voice(file_id):
    data = download(file_id)
    parts = [{"text": "Bu ovozlikni tingla. " + PROMPT}, {"inline_data": {"mime_type": "audio/ogg", "data": base64.b64encode(data).decode()}}]
    return gemini(parts)

def ai_photo(file_id, caption):
    data = download(file_id)
    text = "Bu rasmdagi yozuvni o'qib, ma'nosini aniq qilib 4 tilda yoz, har birini yangi qatordan: 🇺🇿 o'zbekcha, 🇹🇷 turkcha, 🇷🇺 ruscha, 🇬🇧 inglizcha. Yozuv bo'lmasa, rasmda nima borligini o'zbekcha tushuntir. " + caption
    parts = [{"text": text}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(data).decode()}}]
    return gemini(parts)

def speak(chat, text):
    try:
        line = text.split("\n")[0]
        for belgi in ["🇺🇿", "🇹🇷", "🇷🇺", "🇬🇧"]:
            line = line.replace(belgi, "")
        line = line.strip()[:190]
        if not line:
            return
        r = requests.get("https://translate.google.com/translate_tts", params={"ie": "UTF-8", "q": line, "tl": "tr", "client": "tw-ob", "total": 1, "idx": 0, "textlen": len(line)}, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        if r.status_code == 200 and len(r.content) > 1000:
            requests.post(f"{API}/sendVoice", data={"chat_id": chat}, files={"voice": ("javob.mp3", r.content, "audio/mpeg")}, timeout=60)
        else:
            send(chat, "Ovoz chiqmayapti: " + str(r.status_code))
    except Exception as e:
        send(chat, "Ovoz xatosi: " + str(e)[:200])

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
                photo = m.get("photo")
                if not chat:
                    continue
                try:
                    if voice:
                        javob = ai_voice(voice["file_id"])
                        send(chat, javob)
                        speak(chat, javob)
                    elif photo:
                        send(chat, ai_photo(photo[-1]["file_id"], m.get("caption", "")))
                    elif text == "/start":
                        send(chat, "Salom! Men Yordamchi AI man. Gap yoz, ovozlik yoki rasm yubor. Tarjima qilaman, ariza/e'lon yozaman, savolga javob beraman.")
                    elif text:
                        send(chat, ai(text))
                except Exception:
                    send(chat, "Xato bo'ldi, qayta urinib ko'r.")
        except Exception:
            time.sleep(3)

@app.route("/")
def home():
    return "Bot ishlayapti"

threading.Thread(target=bot, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
