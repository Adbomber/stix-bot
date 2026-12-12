import os, json, re, requests, video, youtube
TG = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}"
CHAT = os.environ["TELEGRAM_CHAT_ID"]
STATE = "state.json"

def load(): return json.load(open(STATE))
def save(s): json.dump(s, open(STATE, "w"), indent=1)
def say(t): requests.post(f"{TG}/sendMessage", data={"chat_id": CHAT, "text": t[:4000]})

def gemini(prompt):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key="
           + os.environ["GEMINI_KEY"])
    r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=180)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]

def send_ideas(s):
    style = open("style.md").read()
    txt = gemini(style + "\nAlready made: " + "; ".join(s["done_titles"]) +
                 "\nGive 3 NEW episode ideas. One per line, title only, no numbering.")
    ideas = [l.strip("-*0123456789. ").strip() for l in txt.splitlines() if l.strip()][:3]
    s["ideas"] = ideas
    say("Today's ideas. Reply 1, 2 or 3 to build one (or type your own idea after 'make:'):\n\n" +
        "\n".join(f"{i+1}. {t}" for i, t in enumerate(ideas)))

def build(s, title):
    say(f"Building: {title}\nThis takes about 15-30 minutes.")
    script = video.write_script(gemini, title)
    path, thumb = video.make(script, title, gemini)
    vid = youtube.upload(path, title, script["description"])  # uploads PRIVATE
    youtube.set_thumbnail(vid, thumb)
    s["pending_video"] = {"id": vid, "title": title}
    say(f"Done and uploaded PRIVATE: https://youtu.be/{vid}\nWatch it, then reply POST to make it public or DELETE to scrap it.")

def poll(s):
    r = requests.get(f"{TG}/getUpdates", params={"offset": s["offset"] + 1, "timeout": 0}).json()
    for u in r.get("result", []):
        s["offset"] = u["update_id"]
        m = u.get("message", {})
        if str(m.get("chat", {}).get("id")) != str(CHAT): continue
        t = (m.get("text") or "").strip()
        low = t.lower()
        if low in ("1", "2", "3") and s["ideas"]:
            title = s["ideas"][int(low) - 1]; save(s); build(s, title)
        elif low.startswith("make:"):
            title = t[5:].strip(); save(s); build(s, title)
        elif low == "ideas":
            send_ideas(s)
        elif low == "post" and s["pending_video"]:
            youtube.make_public(s["pending_video"]["id"])
            s["done_titles"].append(s["pending_video"]["title"])
            say("It's public: https://youtu.be/" + s["pending_video"]["id"]); s["pending_video"] = None
        elif low == "delete" and s["pending_video"]:
            youtube.delete(s["pending_video"]["id"]); say("Deleted."); s["pending_video"] = None
        elif low in ("help", "/start"):
            say("Commands: 1/2/3, make: <idea>, ideas, post, delete")
        save(s)

s = load()
try:
    send_ideas(s) if os.environ.get("MODE") == "ideas" else poll(s)
except Exception as e:
    say(f"Bot error: {e}")
save(s)
