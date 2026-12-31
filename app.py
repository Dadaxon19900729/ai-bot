import os, threading, time, requests, base64, asyncio, edge_tts
from flask import Flask
app = Flask(__name__)
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI = os.environ.get("GEMINI_KEY", "")
API = f"https://api.telegram.org/bot{TOKEN}"
MODEL = "gemini-3.5-flash-lite"
TANLOV, TARJIMON = {}, set()
TUGMA = {"keyboard": [[{"text": "🇺🇿 O'zbekcha"}, {"text": "🇹🇷 Turkcha"}], [{"text": "🇷🇺 Ruscha"}, {"text": "🇬🇧 Inglizcha"}], [{"text": "🌍 Hamma til"}, {"text": "🎙 Tarjimon"}], [{"text": "❌ Tarjimonni o'chirish"}]], "resize_keyboard": True}
PROMPT = "Sen Yordamchi AI san. Oddiy gap yuborilsa 4 tilda yoz, har biri yangi qatordan: 🇺🇿 o'zbekcha, 🇹🇷 turkcha, 🇷🇺 ruscha, 🇬🇧 inglizcha. Ariza/e'lon so'rasa tayyor yoz. Savol so'rasa o'zbekcha qisqa javob ber. Xabar: "
TILLAR = [("o'zbek", "uz-UZ-MadinaNeural"), ("turk", "tr-TR-EmelNeural"), ("rus", "ru-RU-SvetlanaNeural"), ("ingliz", "en-US-AriaNeural")]
def send(chat, text):
    requests.post(f"{API}/sendMessage", json={"chat_id": chat, "text": text[:4000], "reply_markup": TUGMA})
def gemini(parts):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI}"
    d = requests.post(url, json={"contents": [{"parts": parts}]}, timeout=60).json()
    return d["candidates"][0]["content"]["parts"][0]["text"] if "candidates" in d else str(d)[:500]
def download(fid):
    p = requests.get(f"{API}/getFile", params={"file_id": fid}, timeout=30).json()["result"]["file_path"]
    return requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{p}", timeout=30).content
def ai_voice(fid):
    data = base64.b64encode(download(fid)).decode()
    return gemini([{"text": "Bu ovozlikni tingla. " + PROMPT}, {"inline_data": {"mime_type": "audio/ogg", "data": data}}])
def ai_photo(fid, cap):
    data = base64.b64encode(download(fid)).decode()
    t = "Rasmdagi yozuvni 4 tilda yoz: 🇺🇿 🇹🇷 🇷🇺 🇬🇧 har biri yangi qatordan. Yozuv bo'lmasa rasmni o'zbekcha tushuntir. " + cap
    return gemini([{"text": t}, {"inline_data": {"mime_type": "image/jpeg", "data": data}}])
async def yasa(text, voice):
    data = b""
    async for c in edge_tts.Communicate(text, voice).stream():
        if c["type"] == "audio": data += c["data"]
    return data
def ovoz_yubor(chat, text, i):
    for urinish in range(3):
        try:
            data = asyncio.run(yasa(text[:300], TILLAR[i][1]))
            if len(data) > 1000:
                requests.post(f"{API}/sendVoice", data={"chat_id": chat}, files={"voice": ("j.mp3", data, "audio/mpeg")}, timeout=60)
            break
        except Exception:
            time.sleep(2)
def speak(chat, text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    tanlov = TANLOV.get(chat, 4)
    sonlar = range(min(4, len(lines))) if tanlov == 4 or len(lines) < 4 else [tanlov]
    for i in sonlar:
        line = lines[i]
        for b in ["🇺🇿", "🇹🇷", "🇷🇺", "🇬🇧"]: line = line.replace(b, "")
        ovoz_yubor(chat, line.strip(), i)
def tarjima(chat, parts):
    tanlov = TANLOV.get(chat, 1)
    if tanlov in (0, 4): tanlov = 1
    til = TILLAR[tanlov][0]
    t = f"Sen jonli tarjimonisan. Avval gap qaysi tilda ekanini o'zing aniqla. Gap o'zbek tilida bo'lsa {til} tiliga tarjima qil va raqam {tanlov} yoz. Gap boshqa har qanday tilda bo'lsa o'zbek tiliga tarjima qil va raqam 0 yoz. Faqat shu shaklda yoz, boshqa hech narsa yozma: raqam|tarjima"
    j = gemini([{"text": t}] + parts).strip()
    try:
        raqam, matn = j.split("|", 1)
        i = int(raqam.strip())
        if i not in (0, 1, 2, 3): i = tanlov
    except Exception:
        i, matn = tanlov, j
    send(chat, matn.strip())
    ovoz_yubor(chat, matn.strip(), i)
def bot():
    offset = 0
    tillar = {"🇺🇿 O'zbekcha": 0, "🇹🇷 Turkcha": 1, "🇷🇺 Ruscha": 2, "🇬🇧 Inglizcha": 3, "🌍 Hamma til": 4}
    while True:
        try:
            r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 30}, timeout=40)
            for u in r.json().get("result", []):
                offset = u["update_id"] + 1
                m = u.get("message", {})
                chat = m.get("chat", {}).get("id")
                if not chat: continue
                try:
                    if m.get("text") in tillar:
                        TANLOV[chat] = tillar[m["text"]]
                        send(chat, "Bo'ldi ✅ Endi ovoz " + m["text"] + " keladi.")
                    elif m.get("text") == "🎙 Tarjimon":
                        TARJIMON.add(chat)
                        send(chat, "🎙 Tarjimon yoqildi. Qaysi tilda gapirsang ham o'zim taniyman, ovozlik yuboraver.")
                    elif m.get("text") == "❌ Tarjimonni o'chirish":
                        TARJIMON.discard(chat)
                        send(chat, "Tarjimon o'chdi ✅")
                    elif m.get("voice") and chat in TARJIMON:
                        data = base64.b64encode(download(m["voice"]["file_id"])).decode()
                        tarjima(chat, [{"inline_data": {"mime_type": "audio/ogg", "data": data}}])
                    elif m.get("voice"):
                        j = ai_voice(m["voice"]["file_id"]); send(chat, j); speak(chat, j)
                    elif m.get("photo"):
                        send(chat, ai_photo(m["photo"][-1]["file_id"], m.get("caption", "")))
                    elif m.get("text") == "/start":
                        send(chat, "Salom! Gap yoz, ovozlik yoki rasm yubor. Jonli tarjima uchun 🎙 Tarjimon ni bos.")
                    elif m.get("text") and chat in TARJIMON:
                        tarjima(chat, [{"text": m["text"]}])
                    elif m.get("text"):
                        send(chat, gemini([{"text": PROMPT + m["text"]}]))
                except Exception:
                    send(chat, "Xato bo'ldi, qayta urinib ko'r.")
        except Exception:
            time.sleep(3)
@app.route("/")
def home(): return "Bot ishlayapti"
threading.Thread(target=bot, daemon=True).start()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
