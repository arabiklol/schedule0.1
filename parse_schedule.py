import json, os, re, sys, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser

GROUP = "161"
URL = f"https://trit.biz/rr/group/{GROUP}"
OUT = "docs/schedule.json"

class TextCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks, self.skip = [], 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style"): self.skip -= 1
    def handle_data(self, data):
        t = " ".join(data.split())
        if t and not self.skip:
            self.chunks.append(t)

DATE_RE = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4}),\s*(\S+)$")
ROOM_RE = re.compile(r"^(\d{1,3}[а-яa-z]?|СЗ|сз)$", re.I)

def parse(html):
    p = TextCollector(); p.feed(html)
    chunks = p.chunks
    start = next((i for i, c in enumerate(chunks) if c.startswith("Расписание группы")), 0)
    chunks = chunks[start:]
    days, i = [], 0
    while i < len(chunks):
        m = DATE_RE.match(chunks[i])
        if not m:
            i += 1; continue
        d, mo, y, wd = m.groups()
        day = {"date": f"{y}-{mo}-{d}", "weekday": wd, "lessons": []}
        i += 1
        expected, cur = 1, None
        while i < len(chunks) and not DATE_RE.match(chunks[i]) and not chunks[i].startswith("©"):
            c = chunks[i]
            if c == str(expected) and expected <= 8:
                if cur: day["lessons"].append(cur)
                cur = {"n": expected, "subjects": [], "rooms": []}
                expected += 1
            elif cur is not None:
                (cur["rooms"] if ROOM_RE.match(c) else cur["subjects"]).append(c)
            i += 1
        if cur: day["lessons"].append(cur)
        day["lessons"] = [l for l in day["lessons"] if l["subjects"]]
        days.append(day)
    return days
def make_k(days):
    k = {}
    for d in days:
        item, lines = {"day": d["weekday"]}, []
        for p in range(1, 7):
            l = next((x for x in d["lessons"] if x["n"] == p), None)
            txt = "—"
            if l:
                txt = " / ".join(l["subjects"])
                if l["rooms"]:
                    txt += " • " + ", ".join(l["rooms"])
            item[f"p{p}"] = txt
            lines.append(f"{p}. {txt}")
        while lines and lines[-1].endswith("—"):
            lines.pop()
        item["text"] = "\n".join(lines)
        k["d" + d["date"].replace("-", "")] = item
    return k
def main():
    html = urllib.request.urlopen(URL, timeout=30).read().decode("utf-8")
    days = parse(html)
    if not days:
        sys.exit("Расписание не найдено")
    bells = json.load(open("bells.json", encoding="utf-8"))
    data = {"group": GROUP, "updated": datetime.now(timezone.utc).isoformat(),
            "bells": bells, "k": make_k(days), "days": days}
    os.makedirs("docs", exist_ok=True)
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"OK: {len(days)} дней")

main()
