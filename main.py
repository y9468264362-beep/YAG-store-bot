import os
import time
import json
import threading
import requests

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")  # آيدي القناة الواحدة بس
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

GAMES_FILE = "games.json"

def load_games():
    try:
        with open(GAMES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_games():
    try:
        with open(GAMES_FILE, "w", encoding="utf-8") as f:
            json.dump(games, f, ensure_ascii=False)
    except:
        pass

games = load_games()
offset = 0

# ================= الفحص - حاجة واحدة بس =================
# لو فيه حاجة عيب يشيل اللعبة، لو نضيفة ينزلها بالصور بتاعتها
BAD_WORDS = ["sex", "porn", "xxx", "سكس", "اباحي", "اباحية", "بورن", "+18", "18+", "nude", "hot"]

def check_file(data, file_name, caption=""):
    text = (file_name + " " + caption).lower()
    for w in BAD_WORDS:
        if w in text:
            return False, "فيها حاجة عيب"
    return True, "سليمة"

def send_message(chat_id, text):
    requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text})

def edit_message(chat_id, message_id, text):
    requests.post(f"{API}/editMessageText", data={
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text
    })

def get_keyboard(game_id):
    return json.dumps({
        "inline_keyboard": [[
            {"text": "⬇️ تحميل", "callback_data": f"download_{game_id}"}
        ]]
    })

# ================= اللي داخل: انت نشرت لعبة =================
def do_publish(msg):
    chat_id = msg["chat"]["id"]
    doc = msg.get("document")
    if not doc:
        return

    caption = msg.get("caption", "")

    # هات الملف
    file_info = requests.get(f"{API}/getFile", params={"file_id": doc["file_id"]}).json()
    if "result" not in file_info:
        return
    file_path = file_info["result"]["file_path"]
    data = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}").content

    # الفحص: فيها حاجة عيب ولا لأ؟
    ok, reason = check_file(data, doc["file_name"], caption)
    if not ok:
        # فيها حاجة عيب - شيلها من القناة ومتنشرهاش
        requests.post(f"{API}/deleteMessage", data={
            "chat_id": chat_id,
            "message_id": msg["message_id"]
        })
        send_message(chat_id, "❌ اللعبة اتشالت عشان فيها حاجة عيب")
        return

    # نضيفة - خزنها
    game_id = doc["file_id"][:10]
    photo_id = ""
    if "photo" in msg:
        photo_id = msg["photo"][-1]["file_id"]

    games[game_id] = {
        "title": doc["file_name"],
        "apk_name": doc["file_name"],
        "file_id": doc["file_id"],
        "image": photo_id
    }
    save_games()

    # انشرها بالصور بتاعتها
    if photo_id:
        requests.post(f"{API}/sendPhoto", data={
            "chat_id": CHANNEL_ID,
            "photo": photo_id,
            "caption": f"🎮 {doc['file_name']}",
            "reply_markup": get_keyboard(game_id)
        })
    else:
        requests.post(f"{API}/sendMessage", data={
            "chat_id": CHANNEL_ID,
            "text": f"🎮 {doc['file_name']}",
            "reply_markup": get_keyboard(game_id)
        })

# ================= اللي طالع: حد داس تحميل =================
def do_download(chat_id, game_id, callback_id):
    if game_id not in games:
        send_message(chat_id, "❌ اللعبة مش موجودة")
        return

    game = games[game_id]

    requests.post(f"{API}/answerCallbackQuery", data={
        "callback_query_id": callback_id,
        "text": "جارى التحميل... ⏳"
    })

    m = requests.post(f"{API}/sendMessage", data={
        "chat_id": chat_id,
        "text": "⬇️ جارى التحميل...\n▓░░░░░░░░░ 0%"
    }).json()
    if "result" not in m:
        return
    load_msg_id = m["result"]["message_id"]

    for p in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]:
        bar = "▓" * (p // 10) + "░" * (10 - p // 10)
        edit_message(chat_id, load_msg_id, f"⬇️ جارى التحميل...\n{bar} {p}%")
        time.sleep(0.5)

    edit_message(chat_id, load_msg_id, "✅ تم التحميل، جارى التثبيت...")

    # بنبعت APK بس عشان هو اللعبة نفسها اللي بتتثبت
    # الصورة دي غلاف بس، وبتتبعت مع المنشور فوق
    requests.post(f"{API}/sendDocument", data={
        "chat_id": chat_id,
        "document": game["file_id"],
        "caption": f"🎮 {game['title']}\nدوس عليها عشان تتثبت"
    })

# ================= استقبال الرسايل - كذا حاجة في نفس الوقت =================
def handle_updates():
    global offset
    try:
        r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 10}).json()
    except:
        return

    for u in r.get("result", []):
        offset = u["update_id"] + 1

        if "callback_query" in u:
            cb = u["callback_query"]
            chat_id = cb["message"]["chat"]["id"]
            game_id = cb["data"].replace("download_", "")
            threading.Thread(target=do_download, args=(chat_id, game_id, cb["id"]), daemon=True).start()

        if "message" in u:
            msg = u["message"]
            chat_id = msg.get("chat", {}).get("id")
            if str(chat_id) == str(CHANNEL_ID) and "document" in msg:
                threading.Thread(target=do_publish, args=(msg,), daemon=True).start()

def main():
    print("البوت شغال...")
    while True:
        handle_updates()
        time.sleep(1)

if __name__ == "__main__":
    main()