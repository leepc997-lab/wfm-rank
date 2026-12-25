import json, os, re, statistics, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Language": "en", "Platform": "pc"}
OUT = "data.json"

def get(url, lang="en"):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**H, "Language": lang}), timeout=25) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 2 * i)
        except Exception:
            time.sleep(2)
    return None

def cat(name, slug, tags):
    low = name.lower()
    if "riven" in low or "riven" in slug: return None
    if low.startswith("arcane ") or "arcane_enhancement" in tags or "arcane" in tags: return "arcane"
    if "mod" in tags: return "mod"
    if re.search(r"\bprime\b", low): return "prime"

def summarize(rows):
    if not rows: return None
    g = {}
    for r in rows: g.setdefault(r.get("mod_rank"), []).append(r)
    rk, rows = max(g.items(), key=lambda kv: sum(x.get("volume", 0) for x in kv[1]))
    vol = sum(r.get("volume", 0) for r in rows)
    if not vol: return None
    meds = [m for r in rows for m in [r.get("median", r.get("avg_price", 0))] * int(r.get("volume", 0))]
    return {"p": statistics.median(meds), "lo": min(r.get("min_price", 0) for r in rows),
            "hi": max(r.get("max_price", 0) for r in rows), "v": vol, "rk": rk}

prev = {}
if os.path.exists(OUT):
    prev = {i["s"]: i for i in json.load(open(OUT, encoding="utf-8")).get("items", [])}
full = os.environ.get("FULL") == "true" or not prev
data = (get("https://api.warframe.market/v2/items") or {}).get("data", [])
zhmap = {i["slug"]: (i.get("i18n", {}).get("zh-hans") or {}).get("name", "") for i in (get("https://api.warframe.market/v2/items", "zh-hans") or {}).get("data", [])}
if not data: sys.exit("拿不到物品列表,保留旧数据")
items, ok = [], 0
for it in data:
    i18n = it.get("i18n", {})
    en = (i18n.get("en") or {}).get("name", it["slug"])
    zh = zhmap.get(it["slug"], "")
    c = cat(en, it["slug"], [t.lower() for t in it.get("tags", [])])
    if not c: continue
    s = it["slug"]
    if not full and not (s in prev and prev[s]["v"] >= 5):
        if s in prev: items.append(prev[s])
        continue
    st = get(f"https://api.warframe.market/v1/items/{s}/statistics")
    time.sleep(0.4)
    if st is None: continue
    sm = summarize(st.get("payload", {}).get("statistics_closed", {}).get("48hours", []))
    if sm:
        ok += 1
        items.append({"s": s, "n": zh, "e": en, "c": c, "set": s.endswith("_set"), **sm})
if not ok: sys.exit("没有拿到成交数据,保留旧数据")
json.dump({"updated": datetime.now(timezone.utc).isoformat(), "items": items},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"已更新 {ok} 个物品,共 {len(items)} 条")
