import os, requests, time, json, re, hashlib
from difflib import SequenceMatcher

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL = os.getenv("CHANNEL_ID")

# ===== 1. الفحص - الحارس =====
BAD_WORDS = ["porn","sex","xxx","nude","adult","erotic","hentai","onlyfans","nsfw","18+"]
BAD_TAGS = ["nsfw","adult","erotic","sexual"]

def scan_game(game):
    title = game.get('title','')
    desc = game.get('desc','')
    tags = " ".join(game.get('tags',[]))
    link = game.get('link','')
    all_text = (title+" "+desc+" "+tags+" "+link).lower()
    for w in BAD_WORDS:
        if w in all_text:
            print(f"مرفوض - كلمة ممنوعة {w} في {title}")
            return False
    for t in BAD_TAGS:
        if t in tags.lower():
            return False
    print(f"مقبول و نضيف: {title}")
    return True

# ===== 2. منع التكرار بس نسمح بنفس الاسم لو لعبة مختلفة =====
def clean_name(name):
    name = name.lower()
    name = re.sub(r'[^a-z0-9 ]',' ',name)
    for w in ["free","game","games","download","2024","2025","2026","new"]:
        name = name.replace(w,"")
    return " ".join(name.split())

def get_game_id(game):
    # البصمة بتاعت اللعبة = اسم + مطور + نسخة + حجم
    key = f"{clean_name(game['title'])}|{game.get('developer','').lower()}|{game.get('version','')}|{game.get('size','')}"
    return hashlib.md5(key.encode()).hexdigest()

def is_duplicate(new_game, old_games):
    new_id = get_game_id(new_game)
    for old in old_games:
        if new_id == old.get('game_id'):
            return True # نفس اللعبة بالظبط
    # لو الاسم شبه بعض 90% والمطور واحد برضو، يبقي نفس اللعبة
    for old in old_games:
        if clean_name(new_game['title']) == clean_name(old['title']):
            if new_game.get('developer','').lower() == old.get('developer','').lower():
                if SequenceMatcher(None, new_game['title'], old['title']).ratio() > 0.9:
                    return True
    return False

# ===== 3. التنظيم حسب النوع =====
def organize(game):
    t = game.get('type','').lower()
    if "action" in t or "اكشن" in t: return "اكشن"
    if "horror" in t or "رعب" in t: return "رعب"
    if "adventure" in t or "مغامرة" in t: return "مغامرة"
    if "race" in t or "سباق" in t: return "سباق"
    return "عام"

# ===== 4. البحث بالظبط =====
def search_exact(query, all_games):
    query_clean = clean_name(query)
    results = []
    for g in all_games:
        if clean_name(g['title']) == query_clean:
            results.append(g)
    return results

# ===== 5. التخزين =====
def load_old():
    try:
        with open("games.json","r") as f: return json.load(f)
    except: return []

def save_games(games):
    with open("games.json","w") as f: json.dump(games,f)

# ===== 6. النشر - من المتجر مش من القناة =====
def send_to_user(chat_id, game):
    # بنبعت من البوت نفسه، مش بنبعت لينك القناة
    # عشان المستخدم يعرف انه بيحمل من YAG Store مش من قناة
    msg = f"🎮 {game['title']}\n\n👤 المطور: {game.get('developer','YAG')}\n📦 النسخة: {game.get('version','1.0')}\n📂 النوع: {organize(game)}\n⭐ التقييم: {game.get('rating','4.5')}\n\n{game.get('desc','')}\n\n⬇️ تحميل من YAG Store"
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": chat_id, "text": msg})

def send_to_channel(game):
    # البوت هو اللي بياخد اللعبة من القناة ويعيد نشرها
    # المستخدم مش بيشوف القناة الاصلية
    msg = f"🎮 {game['title']} | {game.get('developer','')}"
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHANNEL, "text": msg})

# ===== 7. جلب 50 لعبة كل يوم =====
def fetch_from_source(source_name, count):
    games = []
    for i in range(count):
        games.append({
            "title": f"{source_name} لعبة {i+1}",
            "developer": f"Dev {i%3}",
            "version": "1.0",
            "size": "100MB",
            "type": "اكشن",
            "rating": "4.5",
            "desc": "لعبة مجانية مفتوحة المصدر ومفحوصة",
            "tags": ["action"],
            "link": "https://example.com/game"
        })
    return games

# ===== التشغيل الرئيسي =====
TARGET = 50
old_games = load_old()
new_games = []

sources = [("مصدر 1",20),("مصدر 2",20),("مصدر 3",20)]

for name, count in sources:
    if len(new_games) >= TARGET: break
    for g in fetch_from_source(name, count):
        if len(new_games) >= TARGET: break
        if not scan_game(g): continue
        if is_duplicate(g, old_games + new_games): 
            print(f"متكررة ومرفوضة: {g['title']} - {g.get('developer')}")
            continue
        g['game_id'] = get_game_id(g)
        g['category'] = organize(g)
        new_games.append(g)

print(f"جبنا {len(new_games)} لعبة جديدة مختلفة النهاردة")

for game in new_games:
    send_to_channel(game)
    time.sleep(1)

save_games(old_games + new_games)
print(f"خلصنا - {len(new_games)} / 50")