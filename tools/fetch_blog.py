"""네이버 블로그 최근 글을 홈페이지에 넣는다.
- 블로그 RSS 에서 최근 글(제목, 날짜, 링크, 대표 사진)을 읽어
  홈페이지/blog/posts.json 과 대표 사진(홈페이지/blog/*.jpg)을 만든다.
- 사용: python fetch_blog.py 홈페이지폴더 [개수]
"""
import sys, os, re, json, html, hashlib, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

BLOG_ID = "whrudgy23"
RSS = f"https://rss.blog.naver.com/{BLOG_ID}.xml"
site = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 6
out_dir = os.path.join(site, "blog")
os.makedirs(out_dir, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (homepage blog sync)"}

def get(url, referer=None):
    h = dict(UA)
    if referer: h["Referer"] = referer
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
        return r.read()

root = ET.fromstring(get(RSS))
posts = []
for it in root.iter("item"):
    title = html.unescape((it.findtext("title") or "").strip())
    link = (it.findtext("link") or "").split("?")[0].strip()
    cat = (it.findtext("category") or "").strip()
    desc = it.findtext("description") or ""
    date = parsedate_to_datetime(it.findtext("pubDate")).strftime("%Y-%m-%d")
    m = re.search(r'<img[^>]+src="([^"]+)"', desc)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", desc))).strip()
    text = re.sub(r"^안녕하세요[!,]?[^.!]*?입니다[.!]\s*", "", text)  # 인사말 빼고 본문부터
    posts.append({"title": title, "link": link, "date": date, "cat": cat,
                  "summary": text[:90], "img_src": m.group(1) if m else None})

print("RSS 글 수:", len(posts))
for p in posts[:12]:
    print(p["date"], "|", p["cat"], "|", p["title"][:50], "| 사진" if p["img_src"] else "| 사진 없음")

posts = [p for p in posts if "수리" in p["cat"]]  # 수리 사례 글만 (공지사항 등 제외)
keep = []
for p in posts[:limit]:
    img = None
    if p["img_src"]:
        raw = html.unescape(p["img_src"])
        name = hashlib.md5(p["link"].encode()).hexdigest()[:12] + ".jpg"
        path = os.path.join(out_dir, name)
        if not os.path.exists(path):
            for src in (re.sub(r"type=\w+", "type=w773", raw), raw):  # 큰 사진 먼저, 안 되면 원래 주소
                try:
                    data = get(src, referer="https://blog.naver.com/")
                    if data[:3] == b"\xff\xd8\xff" or data[:4] == b"\x89PNG":
                        open(path, "wb").write(data); break
                except Exception as e:
                    print("사진 받기 실패:", src[:90], e)
        if os.path.exists(path): img = "blog/" + name
    keep.append({k: p[k] for k in ("title", "link", "date", "summary")} | {"img": img})

# 지난 사진 정리
used = {os.path.basename(k["img"]) for k in keep if k["img"]}
for f in os.listdir(out_dir):
    if f.endswith(".jpg") and f not in used: os.remove(os.path.join(out_dir, f))

json.dump({"blog": f"https://blog.naver.com/{BLOG_ID}", "posts": keep},
          open(os.path.join(out_dir, "posts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 홈페이지 index.html 의 <!--BLOG--> ~ <!--/BLOG--> 사이에 카드로 넣기 (검색에도 잡히게 글자로 넣음)
e = lambda s: html.escape(s, quote=True)
cards = "\n".join(
    f'<a class="post" href="{e(k["link"])}" target="_blank" rel="noopener">'
    + (f'<img src="{e(k["img"])}" alt="" loading="lazy" width="365" height="365">' if k["img"] else '<span class="noimg"></span>')
    + f'<span class="pd">{e(k["date"].replace("-", "."))}</span><b>{e(k["title"])}</b><span class="ps">{e(k["summary"][:60])}…</span></a>'
    for k in keep)
idx = os.path.join(site, "index.html")
t = open(idx, encoding="utf-8").read()
t = re.sub(r"<!--BLOG-->.*?<!--/BLOG-->", lambda _: "<!--BLOG-->\n" + cards + "\n<!--/BLOG-->", t, flags=re.S)
open(idx, "w", encoding="utf-8").write(t)
print("홈페이지에 넣은 글:", len(keep), "사진:", len(used))
