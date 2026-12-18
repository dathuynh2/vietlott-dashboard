#!/usr/bin/env python3
"""Build Vietlott 90-day dashboard: fetch data, compute stats + predictions, write out/index.html.
Usage: python3 -I build.py  (writes /mnt/project-files/vietlott/out/index.html)
Data source: github.com/vietvudanh/vietlott-data (mirror of vietlott.vn results, updated daily)."""
import json, random, urllib.request, datetime, itertools, collections, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "https://raw.githubusercontent.com/vietvudanh/vietlott-data/main/data/{}.jsonl"
DAYS = 90
GAMES = [
    # key, file, name, pool, main count, extra kind, extra max, prediction size (main numbers)
    dict(key="lotto-535", file="power535", name="Lotto 5/35", n=35, k=5, extra="special", xmax=12, pk=5),
    dict(key="mega-645", file="power645", name="Mega 6/45", n=45, k=6, extra=None, xmax=0, pk=6),
    dict(key="power-655", file="power655", name="Power 6/55", n=55, k=6, extra="bonus", xmax=55, pk=6),
]


def fetch(f):
    with urllib.request.urlopen(SRC.format(f), timeout=60) as r:
        return [json.loads(l) for l in r.read().decode().splitlines() if l.strip()]


def rank(counter):
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def wsample(rng, items, weights, m):
    items, weights, out = list(items), list(weights), []
    for _ in range(m):
        t = rng.random() * sum(weights); acc = 0
        for i, w in enumerate(weights):
            acc += w
            if acc >= t:
                out.append(items.pop(i)); weights.pop(i); break
    return sorted(out)


def build(g, today):
    rows = fetch(g["file"])
    last = max(r["date"] for r in rows)
    start = (datetime.date.fromisoformat(last) - datetime.timedelta(days=DAYS - 1)).isoformat()
    rows = [r for r in rows if r["date"] >= start]
    rows.sort(key=lambda r: r["id"], reverse=True)
    k = g["k"]
    draws = []
    for r in rows:
        res = r["result"]
        draws.append(dict(id=r["id"], date=r["date"], main=sorted(res[:k]), x=res[k] if len(res) > k else None))
    freq = collections.Counter(n for d in draws for n in d["main"])
    for n in range(1, g["n"] + 1):
        freq.setdefault(n, 0)
    xfreq = collections.Counter(d["x"] for d in draws if d["x"] is not None) if g["extra"] else None
    pairs = collections.Counter(p for d in draws for p in itertools.combinations(d["main"], 2))
    triples = collections.Counter(t for d in draws for t in itertools.combinations(d["main"], 3))
    fr = rank(freq)
    pk = g["pk"]
    seed = f"{today}-{g['key']}"
    xr = rank(xfreq) if xfreq else []

    def pick_x(i, main, rng=None):
        # bonus ball is drawn from the same pool, so it cannot repeat a main number
        cand = [(a, c) for a, c in xr if not (g["extra"] == "bonus" and a in main)]
        if not cand:
            return None
        if rng is None:
            return cand[i % len(cand)][0]
        return wsample(rng, [a for a, _ in cand], [c for _, c in cand], 1)[0]

    # 3 sets by single-number frequency
    pf = [dict(main=sorted(n for n, _ in fr[:pk]), x=pick_x(0, [n for n, _ in fr[:pk]]), note="Top %d số về nhiều nhất" % pk)]
    pool = fr[: pk * 2 + 2]
    for i in (1, 2):
        rng = random.Random(f"{seed}-f{i}")
        for _ in range(50):
            s = wsample(rng, [n for n, _ in pool], [c for _, c in pool], pk)
            if all(s != p["main"] for p in pf):
                break
        pf.append(dict(main=s, x=pick_x(i, s, rng), note="Chọn ngẫu nhiên có trọng số trong top %d số nóng" % len(pool)))

    # 3 sets by pair/triple co-occurrence
    tr = rank(triples)
    pc = []
    ti = 0
    for i in range(3):
      while True:
        seedt = tr[ti][0] if ti < len(tr) else (fr[ti % len(fr)][0],)
        ti += 1
        cur = list(seedt)
        while len(cur) < pk:
            cand = [n for n in range(1, g["n"] + 1) if n not in cur]
            best = max(cand, key=lambda c: (sum(pairs[tuple(sorted((c, m)))] for m in cur), freq[c], -c))
            cur.append(best)
        cur = sorted(cur)
        if all(cur != p["main"] for p in pc) or ti > 50:
            break
      x = None
      if xr:
          score = collections.Counter()
          for d in draws:
              score[d["x"]] += len(set(d["main"]) & set(cur))
          rs = [a for a, _ in rank(score) if not (g["extra"] == "bonus" and a in cur)]
          x = rs[i % len(rs)] if rs else None
      pc.append(dict(main=cur, x=x, note="Bộ 3 hay về cùng nhau #%d (%s) + các số hay đi cặp với nó" % (ti, "-".join("%02d" % v for v in seedt))))

    return dict(key=g["key"], name=g["name"], n=g["n"], k=k, extra=g["extra"], pk=pk,
                start=start, last=last, draws=draws,
                freq=fr, xfreq=xr,
                pairs=[[list(p), c] for p, c in rank(pairs)[:10]],
                triples=[[list(t), c] for t, c in rank(triples)[:10]],
                predFreq=pf, predCombo=pc)


def main():
    vn = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=7)
    today = vn.date().isoformat()
    data = dict(updated=vn.strftime("%H:%M %d/%m/%Y"), today=today, games=[build(g, today) for g in GAMES])
    import base64
    data["logos"] = {}
    for g in GAMES:
        lp = os.path.join(HERE, "logos", g["key"] + ".png")
        if os.path.exists(lp):
            data["logos"][g["key"]] = "data:image/png;base64," + base64.b64encode(open(lp, "rb").read()).decode()
    tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    out = os.path.join(HERE, "out", "index.html")
    open(out, "w", encoding="utf-8").write(tpl.replace("/*__DATA__*/null", js))
    slim = {k: v for k, v in data.items() if k != "logos"}
    open(os.path.join(HERE, "out", "data.json"), "w", encoding="utf-8").write(json.dumps(slim, ensure_ascii=False, separators=(",", ":")))
    for gm in data["games"]:
        print(gm["name"], len(gm["draws"]), "kỳ", gm["start"], "→", gm["last"])
    print("wrote", out)


if __name__ == "__main__":
    main()
