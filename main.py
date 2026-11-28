import os, json, time, random, re, requests

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# ملف التخزين
DB_FILE = "games.json"

# كلمات ممنوعة - فحص اللي داخل واللي طالع
BAD_WORDS = ["sex", "porn", "xxx", "18+", "casino", "betting"]

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"games": [], "queue": []}

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def clean_text(text):
    # بيسمح بالعربي والانجليزي
    return re.sub(r"[^\w\s\u0600-\u06FF]", " ", text.lower())

def is_clean(game):
    # فحص اللي داخل واللي طالع
    text = (game.get("title","") + " " + game.get("desc","")).lower()
    for w in BAD_WORDS:
        if w in text:
            return False
    return True

def is_duplicate(db, game):
    for g in db["games"]:
        if g["title"].strip().lower() == game["title"].strip().lower():
            return True
    return False

# مصادر قانونية مفتوحة المصدر بس
def fetch_open_source():
    games = []
    # 1. itch.io - العاب مجانية مفتوحة
    try:
        r = requests.get("https://itch.io/games/free/tag-open-source", timeout=15)
        # هنا بنجيب من RSS بعدين، دي نسخة مبسطة للتجربة
    except:
        pass
    # 2. GitHub - مشاريع العاب مفتوحة
    try:
        r = requests.get("https://api.github.com/search/repositories?q=topic:game+topic:open-source&sort=stars&per_page=20", timeout=15)
        for repo in r.json().get("items", []):
            games.append({
                "title": repo["name"],
                "developer": repo["owner"]["login"],
                "type": "open-source",
                "desc": repo.get("description") or "",
                "url": repo["html_url"],
                "image": repo["owner"]["avatar_url"]
            })
    except Exception as e:
        print("fetch error:", e)
    return games

def send_to_channel(game):
    # ارسال للقناة - صورة + اسم + مطور + نوع + زرار
    caption = f"🎮 {game['title']}\n\n👨‍💻 المطور: {game['developer']}\n🏷️ النوع: {game['type']}\n\nاضغط /start في البوت للتحميل الخاص"
    data = {
        "chat_id": CHANNEL_ID,
        "photo": game.get("image", ""),
        "caption": caption
    }
    requests.post(f"{API}/sendPhoto", data=data)

def send_private(chat_id, game):
    # التحميل في السر - في الخاص مش في القناة
    text = f"🎮 {game['title']}\nرابط التحميل الخاص بيك:\n{game['url']}"
    requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text})

def search_games(db, query):
    # بحث بالاسم والمطور والنوع
    q = query.lower()
    result = []
    for g in db["games"]:
        if q in g["title"].lower() or q in g["developer"].lower() or q in g["type"].lower():
            result.append(g)
    return result

def main():
    db = load_db()
    # 1. جيب العاب جديدة
    new_games = fetch_open_source()
    for g in new_games:
        if is_clean(g) and not is_duplicate(db, g):
            db["queue"].append(g)
            db["games"].append(g)
    save_db(db)

    # 2. ابعت لعبة واحدة بس كل مرة
    # الورك فلو هيشتغل كل 29 دقيقة، فهيبعت لعبة واحدة
    if db["queue"]:
        game = db["queue"].pop(0)
        # فحص تاني قبل النشر - اللي طالع
        if is_clean(game):
            send_to_channel(game)
            print(f"Sent: {game['title']}")
        save_db(db)
    else:
        print("Queue empty")

    # 3. انتظار عشوائي عشان ميبانش روبوت
    time.sleep(random.randint(5, 20))

if __name__ == "__main__":
    main()