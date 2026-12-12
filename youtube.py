import os, json, requests
def token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    r.raise_for_status(); return r.json()["access_token"]
def H(): return {"Authorization": "Bearer " + token()}

def upload(path, title, desc):
    meta = {"snippet": {"title": title[:100], "description": desc, "categoryId": "24"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    h = H()
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      headers={**h, "Content-Type": "application/json", "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(meta))
    r.raise_for_status()
    with open(path, "rb") as f:
        r2 = requests.put(r.headers["Location"], headers={**h, "Content-Type": "video/mp4"}, data=f)
    r2.raise_for_status(); return r2.json()["id"]

def set_thumbnail(vid, path):
    try:
        requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                      headers={**H(), "Content-Type": "image/jpeg"}, data=open(path, "rb"))
    except Exception: pass  # needs phone-verified channel

def make_public(vid):
    requests.put("https://www.googleapis.com/youtube/v3/videos?part=status", headers=H(),
                 json={"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}).raise_for_status()

def delete(vid):
    requests.delete(f"https://www.googleapis.com/youtube/v3/videos?id={vid}", headers=H())
