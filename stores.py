import json, os, re, sys, time, urllib.request
from html.parser import HTMLParser

BASE = "https://pyony.com/lotto/win-stores/?page=%d"
OUT = "stores.json"
PREF = [("충청북", "충북"), ("충청남", "충남"), ("전라북", "전북"), ("전북", "전북"), ("전라남", "전남"),
        ("경상북", "경북"), ("경상남", "경남"), ("서울", "서울"), ("부산", "부산"), ("대구", "대구"),
        ("인천", "인천"), ("광주", "광주"), ("대전", "대전"), ("울산", "울산"), ("세종", "세종"),
        ("경기", "경기"), ("강원", "강원"), ("충북", "충북"), ("충남", "충남"), ("전남", "전남"),
        ("경북", "경북"), ("경남", "경남"), ("제주", "제주")]

def sido(addr):
    parts = addr.strip().split()
    if not parts:
        return None
    for k, v in PREF:
        if parts[0].startswith(k):
            return v
    return None

class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.cur, self.cell, self.text = [], None, None, []
    def handle_starttag(self, t, a):
        if t == "tr":
            self.cur = []
        elif t in ("td", "th") and self.cur is not None:
            self.cell = []
    def handle_endtag(self, t):
        if t in ("td", "th") and self.cur is not None and self.cell is not None:
            self.cur.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif t == "tr" and self.cur is not None:
            self.rows.append(self.cur)
            self.cur = None
    def handle_data(self, d):
        self.text.append(d)
        if self.cell is not None:
            self.cell.append(d)

def parse(html):
    p = Rows()
    p.feed(html)
    out = []
    for c in p.rows:
        if len(c) >= 4 and re.fullmatch(r"\d{1,4}", c[0]):
            s = sido(c[-1])
            out.append((int(c[0]), s))
    m = re.search(r"(\d+)\s*/\s*(\d+)\s*페이지", " ".join(p.text))
    return out, (int(m.group(2)) if m else None)

def get(url):
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (lotto-app hobby updater)"})
            return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(5 * (i + 1))
    raise last

def load():
    if os.path.exists(OUT):
        try:
            return {int(k): v for k, v in json.load(open(OUT, encoding="utf-8")).items()}
        except Exception:
            pass
    return {}

def main(fetch=get, delay=0.7, path=OUT):
    old = load() if path == OUT else {}
    full = len(old) < 1000
    agg, order, total, page = {}, [], None, 1
    limit = 10 ** 6 if full else 8
    while page <= limit:
        rows, tp = parse(fetch(BASE % page))
        if tp:
            total = tp
        if not rows:
            print("빈 페이지:", page)
            break
        for r, s in rows:
            if r not in agg:
                agg[r] = {}
                order.append(r)
            if s:
                agg[r][s] = agg[r].get(s, 0) + 1
        if page % 20 == 0:
            print("페이지", page, "/", total)
        if total and page >= total:
            break
        page += 1
        time.sleep(delay)
    if not full and order:
        agg.pop(order[-1], None)  # 마지막 회차는 페이지 경계에서 잘렸을 수 있어 제외
    if not agg:
        print("가져온 데이터가 없어요. 저장하지 않아요.")
        sys.exit(1)
    if full and total and page < total:
        print("끝까지 가져오지 못했어요. 저장하지 않아요.")
        sys.exit(1)
    old.update(agg)
    json.dump({str(k): old[k] for k in sorted(old)}, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("판매점 데이터 저장:", len(old), "회차 (이번에 갱신 %d회차)" % len(agg), "모드:", "전체" if full else "증분")

if __name__ == "__main__":
    main()
