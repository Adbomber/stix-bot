import json, os, re, subprocess, urllib.parse, requests, numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1920, 1080, 30
FONT = "fonts/Anton-Regular.ttf"
os.makedirs("out", exist_ok=True)

def write_script(gemini, title):
    style = open("style.md").read()
    p = (style + f"\nWrite the full script for: {title}\nAbout 1,300-1,600 words. Return ONLY JSON:\n"
         '{"description": "YouTube description, 2 lines + 5 hashtags", '
         '"tiers": [{"name": "era or event", "verdict": "A Few Weeks"}], '
         '"scenes": [{"kind": "scene" or "title", "card": "short title card text (title scenes only, e.g. CAMBRIAN 541-485 MYA)", '
         '"line": "narration for this shot, 1-3 sentences", '
         '"image": "detailed prompt for a dark cinematic wide photoreal documentary shot, no text"}]}\n'
         "Use 60-90 scenes. Put a title scene at the start of each era/event.")
    txt = gemini(p)
    txt = re.search(r"\{.*\}", txt, re.S).group(0)
    return json.loads(txt)

def image(prompt, path, seed):
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt + ", cinematic, dark moody lighting, 35mm, ultra detailed")
           + f"?width=1920&height=1080&model=flux&nologo=true&seed={seed}")
    for _ in range(3):
        try:
            r = requests.get(url, timeout=180)
            if r.ok and len(r.content) > 20000:
                open(path, "wb").write(r.content); return path
        except Exception: pass
    Image.new("RGB", (W, H), (8, 8, 12)).save(path); return path

def title_card(text, path):
    im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 150)
    bw = d.textbbox((0, 0), text, font=f)
    d.text(((W - bw[2]) / 2, (H - bw[3]) / 2), text, font=f, fill="white")
    im.save(path); return path

_pipe = None; _voice = None
def tts(text, path):
    global _pipe, _voice
    from kokoro import KPipeline
    if _pipe is None:
        _pipe = KPipeline(lang_code="a")
        _voice = 0.6 * _pipe.load_voice("am_michael") + 0.4 * _pipe.load_voice("am_puck")
    chunks = [a for _, _, a in _pipe(text, voice=_voice, speed=1.08)]
    audio = np.concatenate([np.asarray(c) for c in chunks] + [np.zeros(int(24000 * 0.25))])
    sf.write(path, audio, 24000); return len(audio) / 24000

def ass_time(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def make(script, title, gemini):
    segs, subs, t = [], [], 0.0
    for i, sc in enumerate(script["scenes"]):
        img = f"out/{i:03d}.png"; wav = f"out/{i:03d}.wav"; mp4 = f"out/{i:03d}.mp4"
        if sc.get("kind") == "title" and sc.get("card"): title_card(sc["card"].upper(), img)
        else: image(sc["image"], img, i + 7)
        dur = tts(sc["line"], wav)
        n = int(dur * FPS) + 1
        zoom = "zoompan=z='min(zoom+0.0006,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", img, "-i", wav,
            "-vf", f"scale=2304:1296,{zoom}:d={n}:s={W}x{H}:fps={FPS},format=yuv420p",
            "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-ar", "48000", mp4], check=True)
        words = sc["line"].split(); groups = [words[k:k + 3] for k in range(0, len(words), 3)]
        step = (dur - 0.25) / max(1, len(groups))
        for g_i, g in enumerate(groups):
            txt = " ".join(g).upper()
            txt = re.sub(r"(\d[\d,\.]*\S*)", r"{\\c&H00D7FF&}\1{\\c&HFFFFFF&}", txt)  # numbers in yellow
            subs.append((t + g_i * step, t + (g_i + 1) * step, txt))
        segs.append(mp4); t += dur
    open("out/list.txt", "w").write("".join(f"file '{os.path.basename(s)}'\n" for s in segs))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "out/list.txt", "-c", "copy", "out/raw.mp4"], check=True)
    ass = ("[Script Info]\nPlayResX: 1920\nPlayResY: 1080\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BorderStyle, Outline, Shadow, Alignment, MarginV\n"
           "Style: D,Anton,96,&H00FFFFFF,&H00000000,1,6,2,2,120\n\n[Events]\nFormat: Layer, Start, End, Style, Text\n")
    ass += "".join(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},D,{x}\n" for a, b, x in subs)
    open("out/caps.ass", "w").write(ass)
    final = "out/final.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "out/raw.mp4",
        "-vf", "ass=out/caps.ass:fontsdir=fonts", "-af", "loudnorm=I=-14:TP=-1.5",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", final], check=True)
    # thumbnail: first non-title image + big title
    first = next((f"out/{i:03d}.png" for i, s in enumerate(script["scenes"]) if s.get("kind") != "title"), "out/000.png")
    im = Image.open(first).convert("RGB").resize((1280, 720)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 110); words = title.upper().split()
    line = " ".join(words[:4]) if len(words) > 4 else title.upper()
    d.text((50, 520), line, font=f, fill=(255, 215, 0), stroke_width=8, stroke_fill="black")
    im.save("out/thumb.jpg", quality=92)
    return final, "out/thumb.jpg"
