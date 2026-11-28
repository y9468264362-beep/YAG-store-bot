import os, time, random, requests, json, zipfile, io, math

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL = os.getenv("CHANNEL_ID")

def send_msg(text):
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHANNEL, "text": text}, timeout=20)
    except:
        pass

# ===== فحص سريع - اللعبة الواحدة في دقيقة =====
def fast_check(content, name):
    print(f"🔍 بفحص اللي داخل: {name}")
    if not content.startswith(b'PK'):
        print("❌ اللي داخل بايظ - مش APK")
        return False
    try:
        z = zipfile.ZipFile(io.BytesIO(content))
        if "AndroidManifest.xml" not in z.namelist():
            print("❌ اللي داخل بايظ - مفيش Manifest")
            return False
        print("✅ اللي داخل سليم")
        return True
    except Exception as e:
        print(f"❌ اللي داخل بايظ: {e}")
        return False

def check_sent(response, name):
    try:
        if response.status_code == 200 and response.json().get("ok"):
            print(f"✅ اللي طالع سليم - {name} وصلت")
            return True
        else:
            print(f"❌ اللي طالع بايظ - {name} موصلتش")
            return False
    except:
        return False

# ===== الذكاء: يقسم لوحده 49 - 49 - لحد ما يخلص =====
def smart_split(content):
    MAX = 49 * 1024 * 1024
    size = len(content)
    if size <= MAX:
        return [content]
    parts = []
    start = 0
    part_num = 1
    while start < size:
        end = min(start + MAX, size)
        parts.append(content[start:end])
        print(f"🧠 حتة {part_num}: {len(content[start:end])/1024/1024:.1f}MB")
        start = end
        part_num += 1
    print(f"🧠 قسمت لـ {len(parts)} حتت")
    return parts

def send_game(name, desc, apk_url, developer="غير معروف"):
    print(f"\n=== بجيب: {name} ===")
    res = requests.get(apk_url, timeout=120)
    content = res.content
    total_size_mb = len(content) / 1024 / 1024
    print(f"الحجم الكلي: {total_size_mb:.1f}MB - المطور: {developer}")

    if not fast_check(content, name):
        print("هسيبها واشوف اللي بعدها")
        return False

    parts = smart_split(content)
    caption = f"🎮 {name}\n\n{desc}\n\n📦 الحجم الكلي: {total_size_mb:.1f} MB\n👨‍💻 المطور: {developer}\n💰 مجاني"

    # لو 49 او اقل - ابعتها على طول
    if len(parts) == 1:
        print("49 او اقل - هبعت على طول")
        files = {"document": (f"{name}.apk", parts[0])}
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument", data={"chat_id": CHANNEL, "caption": caption}, files=files, timeout=300)
        return check_sent(r, name)

    # لو متقسمة - جمعهم بره وابعت الخمسة او الستة في رسالة واحدة
    print(f"متقسمة - هبعت الـ {len(parts)} حتت في رسالة واحدة")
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
    ok = check_sent(r, name)

    # بعد ما يبعت المتقسم، يبعت رسالة الشرح
    if ok:
        send_msg(
            f"⚠️ اللعبة دي لم استطع ان ابعتها سليمة\n"
            f"لانها اكبر مما يمكنني حمله\n\n"
            f"فبعتها متجزأة على {len(parts)} حتت\n\n"
            f"🎮 الاسم: {name}\n"
            f"📦 الحجم الكلي: {total_size_mb:.1f} MB\n"
            f"👨‍💻 المطور: {developer}\n"
            f"📝 المواصفات: {desc}\n"
            f"💰 مجاني"
        )
    return ok

BAD = ["sex", "porn", "xxx", "nude", "adult", "erotic", "hentai", "onlyfans", "عارية", "جنس", "اباحية", "اباحي", "بورن", "سكس", "18+", "+18", "للكبار"]
def is_bad(t):
    return any(b in t.lower() for b in BAD)

def main():
    # ===== اول ما يدخل =====
    send_msg("مرحبا يا يوسف انا جاهز للعمل ✅")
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
                author = meta.get("author", {})
                if isinstance(author, dict):
                    developer = author.get("name", "غير معروف")
                else:
                    developer = str(author) if author else "غير معروف"
                if is_bad(name + " " + desc):
                    continue
                pkgs = info.get("packages", [])
                if not pkgs:
                    continue
                apk_name = pkgs[0].get("apkName", "")
                if apk_name:
                    games.append((name, desc, f"https://f-droid.org/repo/{apk_name}", developer))
            random.shuffle(games)

            for name, desc, apk_url, developer in games:
                ok = send_game(name, desc, apk_url, developer)
                if ok:
                    send_msg(f"✅ خلصت {name}")
                    print("⏳ هستنى 10 دقايق لوحده...")
                    time.sleep(600)
                else:
                    time.sleep(5)
        except Exception as e:
            print("خطأ:", e)
            time.sleep(60)

if __name__ == "__main__":
    main()