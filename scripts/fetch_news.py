#!/usr/bin/env python3
"""全球新闻站数据同步：抓权威媒体官方 RSS，生成 data/news.json。
仅 Python 标准库。抓取失败保留旧数据，绝不清空。
"""
import json, re, sys, html
import urllib.request, urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "news.json"
INFO_GAP = ROOT / "data" / "info-gap.json"

# name, url, tier, default_category, default_region
FEEDS = [
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "权威媒体", "世界与经济", "全球"),
    ("BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml", "权威媒体", "世界与经济", "全球"),
    ("BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml", "权威媒体", "科技与科学", "全球"),
    ("BBC News", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "权威媒体", "科技与科学", "全球"),
    ("BBC News", "https://feeds.bbci.co.uk/news/health/rss.xml", "权威媒体", "社会与生活", "全球"),
    ("BBC News", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml", "权威媒体", "社会与生活", "全球"),
    ("BBC 中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml", "权威媒体", "世界与经济", "全球"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "权威媒体", "世界与经济", "全球"),
    ("DW 德国之声", "https://rss.dw.com/rdf/rss-en-all", "权威媒体", "世界与经济", "欧洲"),
    ("DW 德国之声中文", "https://rss.dw.com/rdf/rss-chi-all", "权威媒体", "世界与经济", "全球"),
    ("NPR", "https://feeds.npr.org/1001/rss.xml", "主流媒体", "社会与生活", "美洲"),
    ("The Guardian", "https://www.theguardian.com/world/rss", "主流媒体", "世界与经济", "全球"),
    ("The Guardian", "https://www.theguardian.com/technology/rss", "主流媒体", "科技与科学", "全球"),
    ("The Guardian", "https://www.theguardian.com/science/rss", "主流媒体", "科技与科学", "全球"),
    ("The Guardian", "https://www.theguardian.com/culture/rss", "主流媒体", "社会与生活", "全球"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "主流媒体", "科技与科学", "美洲"),
    ("The Verge", "https://www.theverge.com/rss/index.xml", "主流媒体", "科技与科学", "美洲"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "主流媒体", "世界与经济", "全球"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml", "主流媒体", "科技与科学", "美洲"),
    ("South China Morning Post", "https://www.scmp.com/rss/91/feed", "主流媒体", "中国与亚太", "亚洲"),
]

CATEGORIES = ["信息差", "科技与科学", "世界与经济", "社会与生活", "中国与亚太"]
PER_CATEGORY = 40
RETENTION_DAYS = 30  # 每条新闻保留一个月，超期清理（信息差同样）

CAT_KEYWORDS = [
    ("中国与亚太", ["china", "chinese", "beijing", "shanghai", "hong kong", "taiwan", "japan", "japanese",
                    "korea", "india", "asia", "中国", "北京", "上海", "香港", "台湾", "日本", "韩国", "印度", "亚洲", "亚太"]),
    ("科技与科学", ["ai ", "artificial intelligence", "chip", "semiconductor", "robot", "space", "nasa",
                    "climate", "science", "research", "quantum", "software", "tech", "科技", "芯片", "人工智能",
                    "机器人", "航天", "气候", "科学", "研究", "量子", "半导体"]),
    ("社会与生活", ["health", "hospital", "school", "education", "film", "music", "sport", "football",
                    "olympic", "culture", "food", "travel", "健康", "医院", "教育", "电影", "音乐", "体育",
                    "奥运", "文化", "美食", "旅游", "民生"]),
    ("世界与经济", ["war", "election", "president", "market", "economy", "trade", "oil", "bank", "inflation",
                    "战争", "选举", "总统", "市场", "经济", "贸易", "石油", "银行", "通胀", "外交"]),
]

REGION_KEYWORDS = [
    ("亚洲", ["china", "japan", "korea", "india", "asia", "beijing", "tokyo", "中国", "日本", "韩国", "印度", "亚洲", "北京", "东京"]),
    ("欧洲", ["europe", "uk", "britain", "france", "germany", "ukraine", "russia", "london", "paris", "欧洲", "英国", "法国", "德国", "乌克兰", "俄罗斯", "伦敦"]),
    ("美洲", ["us ", "u.s.", "america", "trump", "washington", "canada", "mexico", "brazil", "美国", "美洲", "华盛顿", "加拿大", "巴西"]),
    ("非洲", ["africa", "nigeria", "kenya", "egypt", "sudan", "非洲", "尼日利亚", "肯尼亚", "埃及"]),
    ("中东", ["israel", "gaza", "iran", "saudi", "middle east", "以色列", "加沙", "伊朗", "沙特", "中东"]),
    ("大洋洲", ["australia", "new zealand", "澳大利亚", "新西兰", "大洋洲"]),
]

NS = {"atom": "http://www.w3.org/2005/Atom", "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
      "rss1": "http://purl.org/rss/1.0/", "dc": "http://purl.org/dc/elements/1.1/"}

def clean(text, limit=280):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("…" if len(text) > limit else "")

def parse_date(s):
    if not s:
        return None
    s = s.strip()
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None

def find_text(elem, names):
    for n in names:
        # plain tag
        child = elem.find(n)
        if child is not None and child.text:
            return child.text
        # namespaced variants
        for prefix, uri in NS.items():
            child = elem.find(f"{{{uri}}}{n}")
            if child is not None and child.text:
                return child.text
    return ""

def parse_feed(data):
    root = ET.fromstring(data)
    items = []
    # RSS 2.0 / RDF
    entries = root.findall(".//item")
    if not entries:
        entries = root.findall(f".//{{{NS['rss1']}}}item")
    if not entries:
        entries = root.findall(f".//{{{NS['atom']}}}entry")
    for e in entries:
        title = clean(find_text(e, ["title"]), 200)
        link = find_text(e, ["link"]).strip()
        if not link:  # atom link href
            for prefix, uri in NS.items():
                le = e.find(f"{{{uri}}}link")
                if le is not None and le.get("href"):
                    link = le.get("href"); break
        summary = clean(find_text(e, ["description", "summary", "content"]))
        date_s = find_text(e, ["pubDate", "published", "updated", "date"])
        if title and link.startswith("http"):
            items.append({"title": title, "url": link, "summary": summary,
                          "published_at": parse_date(date_s)})
    return items

def classify(title, summary, default_cat, default_region):
    text = (title + " " + summary).lower()
    cat = default_cat
    # 中国与亚太优先识别，其余仅在默认非科技/社会时覆盖，避免科技源被误分
    for name, kws in CAT_KEYWORDS:
        if any(k in text for k in kws):
            if name == "中国与亚太" or default_cat == "世界与经济":
                cat = name
            break
    region = default_region
    for name, kws in REGION_KEYWORDS:
        if any(k in text for k in kws):
            region = name; break
    return cat, region

def main():
    all_items, report = [], []
    for name, url, tier, dcat, dregion in FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "GlobalNewsStation/1.0 (+github pages news aggregator)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read(3_000_000)
            parsed = parse_feed(data)
            for it in parsed[:25]:
                cat, region = classify(it["title"], it["summary"], dcat, dregion)
                all_items.append({
                    "title": it["title"], "summary": it["summary"], "url": it["url"],
                    "source": name, "source_tier": tier, "category": cat, "region": region,
                    "published_at": it["published_at"].isoformat() if it["published_at"] else None,
                    "why_it_matters": None, "opportunity": None,
                })
            report.append((name, url, len(parsed)))
            print(f"OK   {name:26s} {len(parsed):3d} 条  {url}")
        except Exception as e:
            report.append((name, url, 0))
            print(f"FAIL {name:26s} {e!r:.100}  {url}")

    if not all_items:
        print("全部抓取失败，保留旧数据不清空。")
        return 1

    # 去重：URL 相同或标题高度相似
    seen_urls, kept = set(), []
    for it in sorted(all_items, key=lambda x: x["published_at"] or "", reverse=True):
        if it["url"] in seen_urls:
            continue
        if any(SequenceMatcher(None, it["title"].lower(), k["title"].lower()).ratio() > 0.88 for k in kept):
            continue
        seen_urls.add(it["url"]); kept.append(it)

    # 保留期：合并旧数据（一个月存档），记录首次抓取时间
    now = datetime.now(timezone.utc)
    old_by_url = {}
    if OUT.exists():
        try:
            for it in json.loads(OUT.read_text(encoding="utf-8")).get("items", []):
                if it.get("url"):
                    old_by_url[it["url"]] = it
        except Exception:
            pass
    for it in kept:
        prev = old_by_url.get(it["url"], {})
        it["first_seen"] = prev.get("first_seen") or now.isoformat()
    for url, it in old_by_url.items():
        if url not in seen_urls and it.get("category") != "信息差":
            it.setdefault("first_seen", it.get("published_at") or now.isoformat())
            kept.append(it); seen_urls.add(url)

    # 信息差合并
    info_gap = []
    if INFO_GAP.exists():
        try:
            raw = json.loads(INFO_GAP.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for it in raw:
                    if it.get("title") and it.get("url"):
                        it.setdefault("category", "信息差")
                        it.setdefault("source_tier", "信息差专栏")
                        it.setdefault("region", "全球")
                        prev = old_by_url.get(it["url"], {})
                        it["first_seen"] = it.get("first_seen") or prev.get("first_seen") or now.isoformat()
                        info_gap.append(it)
        except Exception as e:
            print(f"info-gap.json 读取失败，跳过：{e}")

    # 每板块限量，权威优先+时间新优先
    tier_rank = {"权威媒体": 0, "主流媒体": 1}
    final = list(info_gap[:PER_CATEGORY])
    for cat in CATEGORIES[1:]:
        pool = [i for i in kept if i["category"] == cat]
        pool.sort(key=lambda x: (tier_rank.get(x["source_tier"], 2),), )
        pool.sort(key=lambda x: x["published_at"] or "", reverse=True)
        # 稳定排序下先时间后等级的近似：取前2倍再按等级微调
        final.extend(pool[:PER_CATEGORY])

    # 30 天保留期清理：有发布时间按发布时间，无则按首次抓取时间；信息差同样
    from datetime import timedelta
    cutoff = now - timedelta(days=RETENTION_DAYS)
    def alive(it):
        eff = parse_date(it.get("published_at") or "") or parse_date(it.get("first_seen") or "") or now
        return eff >= cutoff
    before = len(final)
    final = [it for it in final if alive(it)]
    print(f"保留期清理：{before} -> {len(final)} 条（>{RETENTION_DAYS}天删除）")
    final.sort(key=lambda x: x.get("published_at") or x.get("first_seen") or "", reverse=True)


    # 热度分：多家媒体同题报道(关键词重叠)+来源等级+新鲜度，供30秒速览取全球Top5
    import re as _re
    def _tokens(t):
        return set(w for w in _re.findall(r"[a-z]{4,}|[\u4e00-\u9fff]{2,4}", (t or "").lower()))
    _all_tokens=[_tokens(i.get("title")) for i in all_items]
    for it in final:
        tk=_tokens(it.get("title"))
        same=sum(1 for ot in _all_tokens if len(tk & ot)>=3)
        tier_bonus={"权威媒体":6,"主流媒体":3}.get(it.get("source_tier"),0)
        eff=parse_date(it.get("published_at") or "") or parse_date(it.get("first_seen") or "") or now
        age_h=max(0.0,(now-eff).total_seconds()/3600)
        it["heat"]=round(same*4+tier_bonus+max(0,24-age_h),2)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "categories": CATEGORIES,
        "count": len(final),
        "items": final,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print("生成", OUT, "共", len(final), "条", dict(Counter(i["category"] for i in final)))
    return 0

if __name__ == "__main__":
    sys.exit(main())
