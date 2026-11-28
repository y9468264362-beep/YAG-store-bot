import os, requests, time

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL = os.getenv("CHANNEL_ID") # مثلا @yag_store_channel

# كلمات مرفوضة - الحارس
BAD_WORDS = ["porn", "sex", "xxx", "nude", "adult", "erotic"]

def is_clean(title, desc):
    text = (title + " " + desc).lower()
    for w in BAD_WORDS:
        if w in text:
            return False
    return True

def send_to_channel(game):
    msg = f"🎮 {game['title']}\n\n📂 النوع: {game['type']}\n⭐ التقييم: {game['rating']}\n\n{game['desc']}\n\n⬇️ حمل من YAG Store"
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHANNEL, "text": msg})

def fetch_games():
    # هنا بنجيب 50 لعبة مجانية مفتوحة المصدر
    # دلوقتي مثال، وبعدين هنربطه بمواقع حقيقية
    games = []
    for i in range(50):
        games.append({
            "title": f"لعبة مجانية {i+1}",
            "type": "اكشن",
            "rating": "4.5",
            "desc": "لعبة اكشن مجانية ومفحوصة"
        })
    return games

print("البوت صحي وبدأ شغل...")
for game in fetch_games():
    if is_clean(game['title'], game['desc']):
        print(f"مقبول: {game['title']}")
        send_to_channel(game)
    else:
        print(f"مرفوض: {game['title']}")
    time.sleep(1)

print("خلص 50 لعبة")
