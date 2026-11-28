import os
import time
import json
import threading
import requests
import random

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

GAMES_FILE = "games.json"
SENT_FILE = "sent.json"

def load_json(name):
    try:
        with open(name, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {} if name == GAMES_FILE else []

def save_json(name, data):
    try:
        with open(name, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except:
        pass

games = load_json(GAMES_FILE)
sent_ids = load_json(SENT_FILE)
offset = 0

BAD_WORDS = ["sex", "porn", "xxx", "سكس", "اباحي", "اباحية", "بورن", "+18", "18+", "nude", "hot"]

def check_file(file_name, caption=""):
    text = (file_name + " " + caption).lower()
    for w in BAD_WORDS:
        if w in text:
            return False, "فيها حاجة عيب"
    return True, "سليمة"

def send_message(chat_id, text):
    requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text})

def edit_message(chat_id, message_id, text):
    requests.post(f"{API}/editMessageText", data={"chat_id": chat_id, "message_id": message_id, "text": text})

def get_keyboard(game_id):
    return json.dumps({
        "inline_keyboard": [[
            {"text": "⬇️ تحميل", "callback_data": f"download_{game_id}"}
        ]]
    })

# ================= البوت هو اللي يروح يجيب لوحده من F-Droid =================
# F-Droid ده متجر مفتوح المصدر، ألعابه مسموح تنشرها

def fetch_fdroid_games():
    try:
        # هات قايمة كل التطبيقات مفتوحة المصدر
        r = requests.get("https://f-droid.org/api/v1/packages.json", timeout=30).json()
        all_games = []
        for pkg_name, info in r.items():
            # أندرويد بس + ألعاب بس
            cats = info.get("metadata", {}).get("categories", [])
            if "Games" not in cats:
                continue
            
            # خد آخر نسخة بس
            versions = info.get("versions", [])
            if not versions:
                continue
            latest = versions[0]
            
            title = info.get("metadata", {}).get("name", {}).get("en-US", pkg_name)
            summary = info.get("metadata", {}).get("summary", {}).get("en-US", "")
            apk_url = f"https://f-droid.org/repo/{latest.get('file', {}).get('name', '')}"
            icon = info.get("metadata", {}).get("icon", {}).get("en-US", {}).get("name", "")
            icon_url = f"https://f-droid.org/repo/{icon}" if icon else ""
            
            # الفحص: لو فيها حاجة عيب متاخدهاش من الأول
            ok, _ = check_file(title, summary)
            if not ok:
                continue

            all_games.append({
                "id": pkg_name,
                "title": title,
                "summary": summary,
                "apk_url": apk_url,
                "icon_url": icon_url
            })
        return all_games
    except Exception as e:
        print(f"خطأ في الجلب: {e}")
        return []

def publish_one_game(game):
    # حمل الـ APK
    try:
        apk_data = requests.get(game["apk_url"], timeout=60).content
        if len(apk_data) < 100000:
            return False
    except:
        return False

    # حمل الصورة
    icon_data = None
    if game["icon_url"]:
        try:
            icon_data = requests.get(game["icon_url"], timeout=20).content
        except:
            icon_data = None

    game_id = game["id"][:20].replace(".", "_")
    games[game_id] = {
        "title": game["title"],
        "apk_name": f"{game['title']}.apk",
        "apk_url": game["apk_url"],
        "image_url": game["icon_url"]
    }
    save_json(GAMES_FILE, games)

    caption = f"🎮 {game['title']}\n\n{game['summary'][:200]}\n\n📱 أندرويد | مفتوح المصدر"

    # ابعت بالصورة بتاعتها
    if icon_data:
        requests.post(f"{API}/sendPhoto", data={
            "chat_id": CHANNEL_ID,
            "caption": caption,
            "reply_markup": get_keyboard(game_id)
        }, files={"photo": ("icon.png", icon_data)})
    else:
        requests.post(f"{API}/sendMessage", data={
            "chat_id": CHANNEL_ID,
            "text": caption,
            "reply_markup": get_keyboard(game_id)
        })
    return True

def auto_publisher():
    print("الناشر التلقائي شغال... 50 لعبة في اليوم")
    while True:
        # هات الألعاب اللي لسه متبعتتش
        all_games = fetch_fdroid_games()
        fresh = [g for g in all_games if g["id"] not in sent_ids]
        random.shuffle(fresh)
        
        # خد 50 لعبة بس لليوم ده
        today_games = fresh[:50]
        print(f"هبعت {len(today_games)} لعبة النهاردة")

        for game in today_games:
            ok = publish_one_game(game)
            if ok:
                sent_ids.append(game["id"])
                save_json(SENT_FILE, sent_ids)
                print(f"اتنشرت: {game['title']}")

            # 1440 / 50 = 28.8 دقيقة
            # هنخليها عشوائي من 24 لـ 33 دقيقة عشان تليجرام ميعرفش انها ثابتة
            wait_min = random.randint(24, 33)
            print(f"هستنى {wait_min} دقيقة للعبة اللي بعدها...")
            time.sleep(wait_min * 60)
        
        # خلص الـ 50، استنى لليوم اللي بعده
        print("خلصت الـ 50، هستنى بكرة...")
        time.sleep(60 * 60)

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
    # بنبعت الـ APK من اللينك بتاع F-Droid عشان هو اللعبة نفسها
    requests.post(f"{API}/sendMessage", data={
        "chat_id": chat_id,
        "text": f"🎮 {game['title']}\n\nلينك التحميل المباشر:\n{game['apk_url']}"
    })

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

def main():
    print("البوت شغال...")
    # شغل الناشر التلقائي في خيط لوحده
    threading.Thread(target=auto_publisher, daemon=True).start()
    while True:
        handle_updates()
        time.sleep(1)

if __name__ == "__main__":
    main()