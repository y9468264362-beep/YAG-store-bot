import os, time, random, requests, json, zipfile, io, math

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL = os.getenv("CHANNEL_ID")

def send_msg(text):
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHANNEL, "text": text}, timeout=20)
    except: pass

# ===== فحص سريع - اقل من دقيقة =====
def fast_check(content, name):
    print(f"🔍 بفحص اللي داخل: {name}")
    start = time.time()
    # 1. فحص اللي داخل: هل هو APK اصلا؟
    if not content.startswith(b'PK'):
        print("❌ اللي داخل بايظ - مش APK")
        return False
    try:
        z = zipfile.ZipFile(io.BytesIO(content))
        if "AndroidManifest.xml" not in z.namelist():
            print("❌ اللي داخل بايظ - مفيش Manifest")
            return False
        # فحص سريع بس، مش بنفك كله
        print(f"✅ اللي داخل سليم - خد {time.time()-start:.1f} ثانية")
        return True
    except Exception as e:
        print(f"❌ اللي داخل بايظ: {e}")
        return False

def check_sent(response, name):
    # 2. فحص اللي طالع: هل وصل تليجرام ولا لأ؟
    if response.status_code == 200 and response.json().get("ok"):
        print(f"✅ اللي طالع سليم - {name} وصلت تليجرام")
        return True
    else:
        print(f"❌ اللي طالع بايظ - {name} موصلتش: {response.text[:200]}")
        return False

def smart_split(content):
    MAX = 49 * 1024 * 1024
    size = len(content)
    if size <= MAX:
        return [content]
    parts = []
    start = 0
    while start < size:
        end = min(start + MAX, size)
        parts.append(content[start:end])
        start = end
    print(f"🧠 قسمت لـ {len(parts)} حتت: 49 - 49 - لحد ما خلص")
    return parts

def send_game(name, desc, apk_url):
    print(f"\n=== بجيب: {name} ===")
    res = requests.get(apk_url, timeout=120)
    content = res.content

    # فحص اللي داخل - سريع
    if not fast_check(content, name):
        print("هسيبها واشوف اللي بعدها")
        return False

    # قسمهم بره قبل ما تبعت
    parts = smart_split(content)
    caption = f"🎮 {name}\n\n{desc}\n\n💰 مجاني"

    # لو حتة واحدة - ابعتها على طول
    if len(parts) == 1:
        print("49 او اقل - هبعت على طول")
        files = {"document": (f"{name}.apk", parts[0])}
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument", data={"chat_id": CHANNEL, "caption": caption}, files=files, timeout=300)
        return check_sent(r, name)

    # لو متقسمة - جمعهم بره، اختارهم، ابعتهم كلهم في رسالة واحدة
    # 5 ولا 6 على حسب الحسبة بتاعته
    print(f"متقسمة - هجمع الـ {len(parts)} حتت بره وبعتهم في رسالة واحدة")
    media = []
    files = {}
    for idx, part in enumerate(parts):
        part_name = f"{name} Part {idx+1}.apk"
        files[f"doc{idx}"] = (part_name, part)
        item = {"type": "document", "media": f"attach://doc{idx}"}
        if idx == 0:
            item["caption"] = f"{caption}\n\n📦 متقسم على {len(parts)} حتت - التطبيق هيجمعهم لوحده"
        media.append(item)

    data = {"chat_id": CHANNEL, "media": json.dumps(media)}
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMediaGroup", data=data, files=files, timeout=300)
    return check_sent(r, name)

BAD = ["sex", "porn", "xxx", "nude", "adult", "erotic", "hentai", "onlyfans", "عارية", "جنس", "اباحية", "اباحي", "بورن", "سكس", "18+", "+18", "للكبار"]
def is_bad(t):
    return any(b in t.lower() for b in BAD)

def main():
    send_msg("انا اشتغلت ✅")
    time.sleep(2)
    while True:
        try:
            r = requests.get("https://f-droid.org/api/v1/packages.json", timeout=60)
            data = r.json()
            games = []
            for pkg, info in data.items():
                meta = info.get("metadata", {})
                name = meta.get("name", {}).get("en-US", pkg)
                desc = meta.get("summary", {}).get("en-US", "")
                if is_bad(name + " " + desc): continue
                pkgs = info.get("packages", [])
                if not pkgs: continue
                apk_name = pkgs[0].get("apkName", "")
                if apk_name:
                    games.append((name, desc, f"https://f-droid.org/repo/{apk_name}"))
            random.shuffle(games)

            # امشي لعبة لعبة
            for name, desc, apk_url in games:
                ok = send_game(name, desc, apk_url)
                if ok:
                    send_msg(f"✅ خلصت {name}")
                    # اهم حاجة: بعد ما يخلص، يستنى 10 دقايق لوحده
                    print("⏳ هستنى 10 دقايق لوحده قبل اللعبة اللي بعدها...")
                    time.sleep(600)  # 10 دقايق = 600 ثانية
                else:
                    time.sleep(5)

        except Exception as e:
            print("خطأ:", e)
            time.sleep(60)

if __name__ == "__main__":
    main()