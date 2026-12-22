
#!/usr/bin/env python3
"""
Prepare teacher-created open sets with ru/en translations. LOCAL ONLY: never writes to Firestore.

Usage:
  python3 translations/apply_translations.py --source translations/open_sets_source.json
  python3 translations/apply_translations.py --source fresh_export.json --translations translations/open_sets_translations.json --out translations/out

--source is a JSON export of the open_sets collection: either a list of set documents
(each with "id") or a Firestore REST response ({"documents": [...]}).
Export fresh data right before loading, e.g. with:
  curl -s 'https://firestore.googleapis.com/v1/projects/geo-land-c0400/databases/(default)/documents/open_sets?pageSize=100' > fresh_export.json

Output (in --out):
  updated_open_sets.json   the full set documents with title/description/text/modelAnswer as {kk, ru, en}
  diff.txt                 readable per-field diff (before -> after)
  firestore_writes.json    Firestore REST PATCH requests (documents/open_sets/{id}?updateMask...) for manual review
  report.txt               warnings: missing translations, Kazakh text changed since the draft, unknown ids
"""
import argparse, json, os, sys

LANGS = ("kk", "ru", "en")


def from_fs(o):
    if "stringValue" in o: return o["stringValue"]
    if "integerValue" in o: return int(o["integerValue"])
    if "doubleValue" in o: return o["doubleValue"]
    if "booleanValue" in o: return o["booleanValue"]
    if "mapValue" in o: return {k: from_fs(v) for k, v in o["mapValue"].get("fields", {}).items()}
    if "arrayValue" in o: return [from_fs(v) for v in o["arrayValue"].get("values", [])]
    if "nullValue" in o: return None
    if "timestampValue" in o: return o["timestampValue"]
    return o


def to_fs(v):
    if v is None: return {"nullValue": None}
    if isinstance(v, bool): return {"booleanValue": v}
    if isinstance(v, int): return {"integerValue": str(v)}
    if isinstance(v, float): return {"doubleValue": v}
    if isinstance(v, str): return {"stringValue": v}
    if isinstance(v, list): return {"arrayValue": {"values": [to_fs(x) for x in v]}}
    if isinstance(v, dict): return {"mapValue": {"fields": {k: to_fs(x) for k, x in v.items()}}}
    raise TypeError(type(v))


def load_sets(path):
    d = json.load(open(path, encoding="utf-8"))
    if isinstance(d, dict) and "documents" in d:
        return [{k: from_fs(v) for k, v in x.get("fields", {}).items()} | {"id": x["name"].split("/")[-1]} for x in d["documents"]]
    return d


def kk_of(v):
    if isinstance(v, dict): return (v.get("kk") or "").strip()
    return (v or "").strip() if isinstance(v, str) else ""


def merge(current, tr, where, report):
    """Return {kk, ru, en}: kk always from the CURRENT stored Kazakh text; ru/en from the draft."""
    kk = kk_of(current)
    out = {"kk": kk}
    if not tr:
        if kk: report.append("no translation entry: " + where)
        return current
    if kk_of(tr.get("kk")) != kk:
        report.append("Kazakh text changed since the draft (kept current kk, translations may be stale): " + where)
    for l in ("ru", "en"):
        val = (tr.get(l) or "").strip()
        if val: out[l] = val
        elif kk: report.append("missing %s: %s" % (l, where))
    if isinstance(current, dict):
        # keep any other languages already stored
        for k, v in current.items():
            if k not in out and v: out[k] = v
    if not out.get("ru") and not out.get("en"):
        return kk  # nothing to add, keep legacy string
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.path.join(here, "open_sets_source.json"))
    ap.add_argument("--translations", default=os.path.join(here, "open_sets_translations.json"))
    ap.add_argument("--out", default=os.path.join(here, "out"))
    a = ap.parse_args()

    sets = load_sets(a.source)
    tr = json.load(open(a.translations, encoding="utf-8"))["sets"]
    os.makedirs(a.out, exist_ok=True)
    report, diff, writes, updated = [], [], [], []

    for s in sets:
        t = tr.get(s["id"])
        if not t:
            report.append("set not in translations (left unchanged): %s" % s["id"])
            updated.append(s)
            continue
        n = json.loads(json.dumps(s))
        diff.append("=== %s  %s" % (s["id"], kk_of(s.get("title"))))
        for f in ("title", "description"):
            before = s.get(f, "")
            n[f] = merge(before, t.get(f), "%s.%s" % (s["id"], f), report)
            if n[f] != before:
                diff.append("  %s:\n    kk: %s\n    ru: %s\n    en: %s" % (f, kk_of(n[f]), (n[f] or {}).get("ru", "") if isinstance(n[f], dict) else "", (n[f] or {}).get("en", "") if isinstance(n[f], dict) else ""))
        tq = t.get("questions", {})
        seen = set()
        for i, q in enumerate(n.get("questions", [])):
            seen.add(q["id"])
            e = tq.get(q["id"])
            if not e:
                report.append("question not in translations: %s/%s" % (s["id"], q["id"]))
                continue
            for f in ("text", "modelAnswer"):
                if f == "modelAnswer" and not kk_of(q.get(f)):
                    continue
                before = q.get(f, "")
                q[f] = merge(before, e.get(f), "%s/%s.%s" % (s["id"], q["id"], f), report)
                if f == "text":
                    after = q[f] if isinstance(q[f], dict) else {"kk": q[f]}
                    diff.append("  #%d %s\n    kk: %s\n    ru: %s\n    en: %s" % (i + 1, q["id"], after.get("kk", "").replace("\n", "\n        "), after.get("ru", "").replace("\n", "\n        "), after.get("en", "").replace("\n", "\n        ")))
        for qid in tq:
            if qid not in seen:
                report.append("translated question no longer in set: %s/%s" % (s["id"], qid))
        updated.append(n)
        fields = {k: to_fs(n[k]) for k in ("title", "description", "questions") if k in n}
        mask = "&".join("updateMask.fieldPaths=" + k for k in fields)
        writes.append({
            "method": "PATCH",
            "url": "https://firestore.googleapis.com/v1/projects/geo-land-c0400/databases/(default)/documents/open_sets/%s?%s" % (s["id"], mask),
            "body": {"fields": fields},
            "if_unchanged_since_updatedAt": s.get("updatedAt"),
        })

    for sid in tr:
        if sid not in {s["id"] for s in sets}:
            report.append("translated set not found in source: " + sid)

    json.dump(updated, open(os.path.join(a.out, "updated_open_sets.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(a.out, "diff.txt"), "w", encoding="utf-8").write("\n".join(diff) + "\n")
    json.dump(writes, open(os.path.join(a.out, "firestore_writes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(a.out, "report.txt"), "w", encoding="utf-8").write(("\n".join(report) or "no warnings") + "\n")
    print("sets: %d, prepared writes: %d, warnings: %d -> %s" % (len(sets), len(writes), len(report), a.out))
    print("Dry run only. Nothing was written to Firestore.")


if __name__ == "__main__":
    main()

