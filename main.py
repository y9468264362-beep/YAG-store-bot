import os
import time
import threading
import requests

BOT_TOKEN = os.getenv("BOT_TOKEN")
STORE_CHAT_ID = os.getenv("STORE_CHAT_ID")  # المتجر اللي الناس بتشوف فيه
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")  # المتجر الخاص اللي انت بتنشر فيه
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

games = {}  # game_id -> {title, apk_name, apk_url, image}
offset = 0

# ================= الفحص اللي داخل واللي طالع =================
def check_file(data, file_name):
    if not data:
        return False, "الملف فاضي"
    if not file_name.endswith(".apk"):
        return False, "مش APK"
    if len(data) < 1000000:  # اصغر من 1 ميجا يبقى بايظ
        return False, "حجمه صغير"
    if not data.startswith(b'PK'):  # الـ APK لازم يبدأ بـ PK
        return False, "مش ملف APK حقيقي"
    return True, "سليم"

def download_and_check(apk_url):
    try:
        data = requests.get(apk_url, timeout=120).content
        return data
    except:
        return None

def send_message(chat_id, text):
    requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text})

def edit_message(chat_id, message_id, text):
    requests.post(f"{API}/editMessageText", data={
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text
    })

# ================= اللي داخل: حد نشر لعبة =================
def do_publish(msg):
    chat_id = msg["chat"]["id"]
    doc = msg.get("document")
    if not doc:
        return

    # هات الملف اللي اتنشر وافحصه
    file_info = requests.get(f"{API}/getFile", params={"file_id": doc["file_id"]}).json()
    if "result" not in file_info:
        return
    file_path = file_info["result"]["file_path"]
    data = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}").content

    ok, reason = check_file(data, doc["file_name"])
    if not ok:
        send_message(chat_id, f"❌ اللعبة مرفوضة: {reason}")
        return

    game_id = doc["file_id"][:10]
    photo_id = ""
    if "photo" in msg:
        photo_id = msg["photo"][-1]["file_id"]

    # خزن اللعبة عشان اللي يحمل يلاقيها
    # هنخزن الـ file_id بتاع تليجرام نفسه عشان نبعته بسرعة
    games[game_id] = {
        "title": doc["file_name"],
        "apk_name": doc["file_name"],
        "file_id": doc["file_id"],
        "apk_url": None,
        "image": photo_id
    }

    # انشرها في المتجر تلقائي
    requests.post(f"{API}/sendPhoto", data={
        "chat_id": STORE_CHAT_ID,
        "photo": photo_id,
        "caption": f"🎮 {doc['file_name']}",
        "reply_markup": {
            "inline_keyboard": [[
                {"text": "⬇️ تحميل", "callback_data": f"download_{game_id}"}
            ]]
        }
    })

# ================= اللي طالع: حد داس تحميل في المتجر =================
def do_download(chat_id, game_id, callback_id):
    if game_id not in games:
        send_message(chat_id, "❌ اللعبة مش موجودة")
        return

    game = games[game_id]

    # رد على الزرار
    requests.post(f"{API}/answerCallbackQuery", data={
        "callback_query_id": callback_id,
        "text": "جارى التحميل... ⏳"
    })

    # رسالة شريط التحميل زي بلاي ستور - في نفس المتجر مش في الخاص
    m = requests.post(f"{API}/sendMessage", data={
        "chat_id": chat_id,
        "text": "⬇️ جارى التحميل...\n▓░░░░░░░░░ 0%"
    }).json()
    if "result" not in m:
        return
    load_msg_id = m["result"]["message_id"]

    # شريط النسبة المئوية
    for p in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]:
        bar = "▓" * (p // 10) + "░" * (10 - p // 10)
        edit_message(chat_id, load_msg_id, f"⬇️ جارى التحميل...\n{bar} {p}%")
        time.sleep(0.5)

    # هات الملف وافحصه قبل ما تبعته - فحص اللي طالع
    file_info = requests.get(f"{API}/getFile", params={"file_id": game["file_id"]}).json()
    file_path = file_info["result"]["file_path"]
    apk_data = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}").content

    ok, reason = check_file(apk_data, game["apk_name"])
    if not ok:
        edit_message(chat_id, load_msg_id, f"❌ التحميل فشل: {reason}، جرب لعبة تانية")
        return

    edit_message(chat_id, load_msg_id, "✅ تم التحميل، جارى التثبيت...")

    # ابعت الـ APK بس في نفس المتجر، مفيش لينك خالص
    requests.post(f"{API}/sendDocument", data={
        "chat_id": chat_id,
        "caption": f"🎮 {game['title']}\nدوس عليها عشان تتثبت"
    }, files={"document": (game["apk_name"], apk_data)})

# ================= استقبال الرسايل - كذا حاجة في نفس الوقت =================
def handle_updates():
    global offset
    try:
        r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 10}).json()
    except:
        return

    for u in r.get("result", []):
        offset = u["update_id"] + 1

        # 1. حد داس تحميل -> خيط لوحده
        if "callback_query" in u:
            cb = u["callback_query"]
            chat_id = cb["message"]["chat"]["id"]
            game_id = cb["data"].replace("download_", "")
            threading.Thread(target=do_download, args=(chat_id, game_id, cb["id"]), daemon=True).start()

        # 2. حد نشر لعبة في متجر الادمن -> خيط لوحده برضو
        if "message" in u:
            msg = u["message"]
            chat_id = msg.get("chat", {}).get("id")
            if str(chat_id) == str(ADMIN_CHAT_ID) and "document" in msg:
                threading.Thread(target=do_publish, args=(msg,), daemon=True).start()

def main():
    print("البوت شغال...")
    while True:
        handle_updates()
        time.sleep(1)

if __name__ == "__main__":
    main()