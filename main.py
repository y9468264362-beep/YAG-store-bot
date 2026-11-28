import os, time, json, requests, random, threading, zipfile, io

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

SENT_FILE = "sent.json"

def load_sent():
    try:
        with open(SENT_FILE) as f: return json.load(f)
    except: return []

def save_sent(data):
    with open(SENT_FILE, "w") as f: json.dump(data, f)

sent_ids = load_sent()

# كلمات الرفض - عربي وانجليزي
BAD = ["sex","porn","xxx","nude","adult","erotic","hentai","onlyfans",
"سكس","بورن","اباحي","اباحية","جنس","عارية","للكبار","18+","+18"]

def is_bad(text):
    text = text.lower()
    return any(w in text for w in BAD)

def send_msg(text):
    requests.post(f"{API}/sendMessage", data={"chat_id": CHANNEL_ID, "text": text})

def fetch_games():
    r = requests.get("https://f-droid.org/api/v1/packages.json", timeout=30).json()
    games = []
    for pkg, info in r.items():
        if "Games" not in info.get("metadata", {}).get("categories", []):
            continue
        if not info.get("versions"): continue
        latest = info["versions"][0]
        title = info.get("metadata", {}).get("name", {}).get("en-US", pkg)
        summary = info.get("metadata", {}).get("summary", {}).get("en-US", "")
        desc = info.get("metadata", {}).get("description", {}).get("en-US", "")
        # فحص اباحي
        if is_bad(title + " " + summary + " " + desc):
            continue
        apk_url = f"https://f-droid.org/repo/{latest.get('file', {}).get('name','')}"
        # لازم يبقى apk بس
        if not apk_url.endswith(".apk"):
            continue
        icon = info.get("metadata", {}).get("icon", {}).get("en-US", {}).get("name","")
        icon_url = f"https://f-droid.org/repo/{icon}" if icon else ""
        games.append({"id": pkg, "title": title, "summary": summary, "apk_url": apk_url, "icon_url": icon_url})
    return games

def check_apk_ok(data):
    # 1. لازم يبقى ملف apk حقيقي مش html ولا فاضي
    if len(data) < 50000: return False
    if not data.startswith(b'PK\x03\x04'): return False
    # 2. يتأكد انه شغال - يفتح كـ zip ويتأكد فيه AndroidManifest
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        if "AndroidManifest.xml" not in names: return False
        return True
    except:
        return False

def publish(game):
    print(f"بحمل {game['title']}...")
    try:
        apk = requests.get(game["apk_url"], timeout=180).content
    except: return False

    # فحص انه apk وشغال
    if not check_apk_ok(apk):
        print(f"مرفوض - مش apk سليم: {game['title']}")
        return False

    size_mb = len(apk) / 1024 / 1024
    print(f"تمام - {game['title']} - {size_mb:.1f} MB - اي مساحة مقبولة")

    # صورة اللعبة
    icon_data = None
    if game["icon_url"]:
        try: icon_data = requests.get(game["icon_url"], timeout=20).content
        except: pass

    caption = f"🎮 {game['title']}\n\n{game['summary'][:250]}\n\n📦 الحجم: {size_mb:.1f} MB\n📱 أندرويد - APK جاهز\n⬇️ دوس على الملف عشان يتحمل"

    # 1. ابعت صورة اللعبة الأول
    if icon_data:
        requests.post(f"{API}/sendPhoto", data={"chat_id": CHANNEL_ID, "caption": caption}, files={"photo": ("icon.png", icon_data)})

    # 2. ابعت الملف جاهز للتحميل
    res = requests.post(f"{API}/sendDocument", data={"chat_id": CHANNEL_ID, "caption": "⬇️ حمل من هنا 👆"}, files={"document": (f"{game['title']}.apk", apk)})
    return res.status_code == 200

def auto():
    # أول ما يشتغل
    send_msg("✅ البوت اشتغل 🎮")
    time.sleep(2)

    all_games = fetch_games()
    fresh = [g for g in all_games if g["id"] not in sent_ids]
    random.shuffle(fresh)
    today = fresh[:50]
    print(f"هبعت {len(today)} لعبة")

    for i, game in enumerate(today):
        ok = publish(game)
        if ok:
            sent_ids.append(game['id'])
            save_sent(sent_ids)

        if i == len(today)-1: break

        # نظام التوقيت: 1440 دقيقة / 50 لعبة = 28.8
        # بنخليها عشوائي بين 24 و 33 دقيقة عشان تبان طبيعية
        wait = random.randint(24, 33)
        print(f"هستنى {wait} دقيقة...")
        time.sleep(wait * 60)

    time.sleep(3600)

def main():
    threading.Thread(target=auto, daemon=True).start()
    while True: time.sleep(1)

if __name__ == "__main__":
    main()