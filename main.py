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
            return False
    return True

def send_message(chat_id, text):
    requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text})

def fetch_fdroid_games():
    try:
        r = requests.get("https://f-droid.org/api/v1/packages.json", timeout=30).json()
        all_games = []
        for pkg_name, info in r.items():
            cats = info.get("metadata", {}).get("categories", [])
            if "Games" not in cats:
                continue
            versions = info.get("versions", [])
            if not versions:
                continue
            latest = versions[0]
            title = info.get("metadata", {}).get("name", {}).get("en-US", pkg_name)
            summary = info.get("metadata", {}).get("summary", {}).get("en-US", "")
            apk_url = f"https://f-droid.org/repo/{latest.get('file', {}).get('name', '')}"
            icon = info.get("metadata", {}).get("icon", {}).get("en-US", {}).get("name", "")
            icon_url = f"https://f-droid.org/repo/{icon}" if icon else ""
            if not check_file(title, summary):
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
    print(f"بحمل: {game['title']} ...")
    try:
        apk_data = requests.get(game["apk_url"], timeout=120).content
    except:
        return False
    if len(apk_data) < 100000 or len(apk_data) > 50 * 1024 * 1024:
        print(f"تخطيت {game['title']} - الحجم {len(apk_data)//1024//1024} ميجا")
        return False
    icon_data = None
    if game["icon_url"]:
        try:
            icon_data = requests.get(game["icon_url"], timeout=20).content
        except:
            icon_data = None
    game_id = game["id"][:20].replace(".", "_")
    games[game_id] = {"title": game["title"], "apk_url": game["apk_url"]}
    save_json(GAMES_FILE, games)
    caption = f"🎮 {game['title']}\n\n{game['summary'][:200]}\n\n📱 أندرويد | مفتوح المصدر\n⬇️ دوس على الملف عشان يتحمل ويتثبت"
    files = {"document": (f"{game['title']}.apk", apk_data)}
    if icon_data:
        files["thumb"] = ("icon.png", icon_data)
    res = requests.post(f"{API}/sendDocument", data={
        "chat_id": CHANNEL_ID,
        "caption": caption
    }, files=files)
    if res.status_code == 200:
        print(f"اتنشرت: {game['title']}")
        return True
    else:
        print(f"فشل النشر: {res.text[:200]}")
        return False

def auto_publisher():
    print("الناشر التلقائي شغال...")

    # ===== يبدأ على طول أول ما يشتغل، ميستناش =====
    # 1. ابعت رسالة انه اشتغل عشان تتأكد
    send_message(CHANNEL_ID, "✅ البوت اشتغل، وهبدأ أبعت الألعاب دلوقتي... 🎮")
    time.sleep(2)

    # 2. هات الألعاب
    all_games = fetch_fdroid_games()
    fresh = [g for g in all_games if g["id"] not in sent_ids]
    random.shuffle(fresh)
    today_games = fresh[:50]
    print(f"هبعت {len(today_games)} لعبة النهاردة")

    for i, game in enumerate(today_games):
        ok = publish_one_game(game)
        if ok:
            sent_ids.append(game["id"])
            save_json(SENT_FILE, sent_ids)

        # أول لعبة اتبعتت خلاص فوق
        # لو دي آخر لعبة، متستناش
        if i == len(today_games) - 1:
            break

        # بعد أول لعبة، استنى عشوائي 24 لـ 33 دقيقة
        # 1440 / 50 = 28.8
        wait_min = random.randint(24, 33)
        print(f"هستنى {wait_min} دقيقة للعبة اللي بعدها...")
        time.sleep(wait_min * 60)

    print("خلصت الـ 50، هستنى بكرة...")
    time.sleep(60 * 60)

def handle_updates():
    global offset
    try:
        r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 10}).json()
    except:
        return
    for u in r.get("result", []):
        offset = u["update_id"] + 1

def main():
    print("البوت شغال...")
    threading.Thread(target=auto_publisher, daemon=True).start()
    while True:
        handle_updates()
        time.sleep(1)

if __name__ == "__main__":
    main()