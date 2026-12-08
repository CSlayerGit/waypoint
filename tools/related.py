#!/usr/bin/env python3
"""Recommended reads for Waypoint: links between related cards across editions.

Links live in feed/related.json:
  {"v":1, "updated":"YYYY-MM-DD",
   "links":   {"<date>|<card-id>": [{"d":date, "id":card-id, "t":title, "l":label, "c":cat, "s":score, "by":"auto|weekly|manual"}]},
   "rejected": ["<date>|<id> > <date>|<id>", ...]}   # pairs a human or the morning task removed; never re-added
<date> is the edition's "date" key (an Extra edition's overflow key works too). Quiz cards never link or get linked.

Usage (run from anywhere; --site defaults to this repo):
  python3 tools/related.py suggest <date> [-n 6]      show the best candidates for each card of one edition
  python3 tools/related.py auto <date>                 daily: give each new card up to 3 links to older library cards
  python3 tools/related.py weekly                      Sunday pass: prune dead links, refresh titles, fill missing links both ways
  python3 tools/related.py drop "<src>" "<dst>"        remove a weak link and remember not to add it again
  python3 tools/related.py add "<src>" "<dst>"         add a link by hand
  python3 tools/related.py show [<date>]               list links (with scores)
Similarity is TF-IDF cosine over each card's title, dek, label, body, takeaway and image text, plus a small bonus for the
same category (+0.03) and the same label (+0.04). Links need a score of at least 0.10. No dependencies.
"""
import argparse, collections, datetime, json, math, os, re, sys, unicodedata

MAX_LINKS = 3
MIN_SCORE = 0.10
STOP = set("""a about above after again against all also am an and any are aren as at be because been before being below between both but by
can cannot could did do does doing don down during each few for from further had has have having he her here hers herself him himself his how
i if in into is isn it its itself just let me more most my myself no nor not now of off on once only or other ought our ours ourselves out over own
same she should so some such than that the their theirs them themselves then there these they this those through to too under until up very was we
were what when where which while who whom why will with would you your yours yourself yourselves one two three four five six seven eight nine ten
first new get gets got make makes made use used uses using way ways like may might much many per via its it's don't can't won't isn't
here's that's what's there's let's you'll you're we're they're i'm i've year years day days week weeks time times percent take takes try
says said say according still even well back just around than about into onto upon whether yet within without across""".split())

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return re.sub(r"\[([^\]]+)\]\((https://[^)\s]+)\)", r"\1", s).replace("`", "")

def stem(w):
    if len(w) > 4 and w.endswith("ies"): return w[:-3] + "y"
    if len(w) > 4 and w.endswith("s") and not w.endswith("ss"): return w[:-1]
    return w

def tokens(s):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", norm(s)) if len(w) > 2 and w not in STOP and not w.isdigit()]

def image_text(im):
    return " ".join(str(im.get(k, "")) for k in ("alt", "caption")) if isinstance(im, dict) else ""

def card_tokens(c):
    parts = [(c.get("title"), 3), (c.get("dek"), 2), (c.get("label"), 1), (c.get("key"), 1), (image_text(c.get("image")), 1)]
    for b in c.get("body") or []:
        parts.append((b, 1) if isinstance(b, str) else (image_text((b or {}).get("image")), 1))
    out = []
    for text, w in parts:
        out += tokens(text) * w
    return out

class Library:
    def __init__(self, site):
        self.site = site
        self.editions = json.load(open(os.path.join(site, "feed", "editions.json")))
        self.cards = {}      # ref -> card dict (+ "_d")
        self.order = {}      # edition date -> index in editions.json (0 = newest)
        for i, e in enumerate(self.editions):
            self.order[e["date"]] = i
            path = os.path.join(site, e["file"])
            if not os.path.exists(path):
                continue
            for c in json.load(open(path)).get("cards", []):
                if c.get("cat") == "quiz" or c.get("quiz"):
                    continue
                self.cards[f'{e["date"]}|{c["id"]}'] = dict(c, _d=e["date"])
        docs = {r: collections.Counter(card_tokens(c)) for r, c in self.cards.items()}
        df = collections.Counter(t for d in docs.values() for t in d)
        n = len(docs)
        self.vec = {}
        for r, d in docs.items():
            v = {t: (1 + math.log(k)) * (math.log((n + 1) / (df[t] + 1)) + 1) for t, k in d.items()}
            norm_ = math.sqrt(sum(x * x for x in v.values())) or 1
            self.vec[r] = {t: x / norm_ for t, x in v.items()}

    def sim(self, a, b):
        va, vb = self.vec[a], self.vec[b]
        if len(va) > len(vb): va, vb = vb, va
        s = sum(x * vb.get(t, 0) for t, x in va.items())
        ca, cb = self.cards[a], self.cards[b]
        if ca.get("cat") == cb.get("cat"): s += 0.03          # same kind of stop
        if norm(ca.get("label")) == norm(cb.get("label")): s += 0.04   # same topic label, e.g. Spanish
        return s

    def candidates(self, src, older_only=False):
        d = src.split("|")[0]
        out = []
        for r in self.cards:
            rd = r.split("|")[0]
            if rd == d: continue
            if older_only and self.order.get(rd, 0) < self.order.get(d, 0): continue
            out.append((round(self.sim(src, r), 3), r))
        return sorted(out, reverse=True)

    def entry(self, ref, score, by):
        c = self.cards[ref]
        return {"d": c["_d"], "id": c["id"], "t": c.get("title", ""), "l": c.get("label", ""), "c": c.get("cat", ""), "s": score, "by": by}

def load_rel(site):
    p = os.path.join(site, "feed", "related.json")
    if os.path.exists(p):
        j = json.load(open(p))
        j.setdefault("links", {}); j.setdefault("rejected", [])
        return j
    return {"v": 1, "links": {}, "rejected": []}

def save_rel(site, rel):
    rel["updated"] = datetime.date.today().isoformat()
    rel["links"] = {k: v for k, v in sorted(rel["links"].items()) if v}
    rel["rejected"] = sorted(set(rel["rejected"]))
    with open(os.path.join(site, "feed", "related.json"), "w") as f:
        json.dump(rel, f, ensure_ascii=False, indent=1)
        f.write("\n")

pair = lambda a, b: f"{a} > {b}"
ref_of = lambda x: f'{x["d"]}|{x["id"]}'

def fill(lib, rel, src, by, older_only):
    have = rel["links"].setdefault(src, [])
    taken = {ref_of(x) for x in have}
    added = []
    for score, r in lib.candidates(src, older_only):
        if len(have) >= MAX_LINKS or score < MIN_SCORE: break
        if r in taken or pair(src, r) in rel["rejected"]: continue
        have.append(lib.entry(r, score, by)); taken.add(r); added.append((src, r, score))
    return added

def prune(lib, rel):
    gone = 0
    for src in list(rel["links"]):
        if src not in lib.cards:
            gone += len(rel["links"].pop(src)); continue
        keep = []
        for x in rel["links"][src]:
            r = ref_of(x)
            if r in lib.cards:
                c = lib.cards[r]
                x.update(t=c.get("title", ""), l=c.get("label", ""), c=c.get("cat", ""))
                keep.append(x)
            else:
                gone += 1
        rel["links"][src] = keep
    return gone

def title(lib, r):
    c = lib.cards.get(r)
    return f'{r}  "{c.get("title", "")}"' if c else r

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["suggest", "auto", "weekly", "drop", "add", "show"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("-n", type=int, default=6)
    ap.add_argument("--site", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    a = ap.parse_args()
    site = os.path.abspath(a.site)
    lib, rel = Library(site), load_rel(site)

    if a.cmd == "suggest":
        d = a.args[0]
        for src in [r for r in lib.cards if r.startswith(d + "|")]:
            print(title(lib, src))
            for score, r in lib.candidates(src)[: a.n]:
                flag = " (rejected)" if pair(src, r) in rel["rejected"] else ""
                print(f"   {score:.3f}  {title(lib, r)}{flag}")
        return

    if a.cmd == "auto":
        d = a.args[0]
        srcs = [r for r in lib.cards if r.startswith(d + "|")]
        if not srcs: sys.exit(f"No cards found for edition {d}. Is it in feed/editions.json?")
        prune(lib, rel)
        added = [x for s in srcs for x in fill(lib, rel, s, "auto", older_only=True)]
        save_rel(site, rel)
        print(f"Added {len(added)} link(s) for {d}:")
        for s, r, sc in added: print(f"  {sc:.3f}  {title(lib, s)}\n         -> {title(lib, r)}")
        print('Review them; remove weak ones with: python3 tools/related.py drop "<src>" "<dst>"')
        return

    if a.cmd == "weekly":
        gone = prune(lib, rel)
        # strongest pairs first, so the best links win the limited slots
        added = []
        for src in sorted(lib.cards, key=lambda r: lib.order.get(r.split("|")[0], 0)):
            added += fill(lib, rel, src, "weekly", older_only=False)
        save_rel(site, rel)
        total = sum(len(v) for v in rel["links"].values())
        print(f"Pruned {gone} dead link(s). Added {len(added)}. {total} links across {len(rel['links'])} cards.")
        for s, r, sc in added: print(f"  {sc:.3f}  {title(lib, s)}\n         -> {title(lib, r)}")
        return

    if a.cmd in ("drop", "add"):
        src, dst = a.args[0], a.args[1]
        for r in (src, dst):
            if r not in lib.cards: sys.exit(f"Unknown card {r}. Use <date>|<card-id> of a non-quiz card.")
        rel["links"][src] = [x for x in rel["links"].get(src, []) if ref_of(x) != dst]
        if a.cmd == "drop":
            rel["rejected"].append(pair(src, dst))
        else:
            rel["rejected"] = [p for p in rel["rejected"] if p != pair(src, dst)]
            rel["links"][src].insert(0, lib.entry(dst, round(lib.sim(src, dst), 3), "manual"))
            rel["links"][src] = rel["links"][src][:MAX_LINKS]
        save_rel(site, rel)
        print(f"{a.cmd}: {title(lib, src)} -> {title(lib, dst)}")
        return

    if a.cmd == "show":
        for src, xs in sorted(rel["links"].items()):
            if a.args and not src.startswith(a.args[0] + "|"): continue
            print(title(lib, src))
            for x in xs: print(f'   {x.get("s", 0):.3f} {x.get("by", "")}  {title(lib, ref_of(x))}')

if __name__ == "__main__":
    main()
