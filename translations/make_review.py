
import json, html
tr = json.load(open("open_sets_translations.json", encoding="utf-8"))["sets"]
src = json.load(open("open_sets_source.json", encoding="utf-8"))

def cell(s):
    return html.escape(s or "").replace("\n", "<br>").replace("\t", "&nbsp;&nbsp;")

def md(s):
    return (s or "").replace("|", "\\|").replace("\n", "<br>").replace("\t", " ")

css = """body{font-family:system-ui,sans-serif;margin:24px;color:#1d2a33}h1{margin-bottom:4px}h2{margin-top:36px;border-bottom:2px solid #cfe0ea;padding-bottom:4px}
table{border-collapse:collapse;width:100%;margin:12px 0 24px;table-layout:fixed}th,td{border:1px solid #cfd8de;padding:8px;vertical-align:top;font-size:14px;line-height:1.4}
th{background:#eef5f8;text-align:left}td.k{width:15%;background:#f7fafb;font-weight:600}.muted{color:#667}"""
H = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Geo-Land open sets: draft translations</title><style>%s</style></head><body>" % css]
H.append("<h1>Geo-Land: draft Russian and English translations of teacher-created open sets</h1>")
H.append("<p class='muted'>Draft for review. Nothing has been loaded into the site. Kazakh is the current stored text. Please check terminology, numbering (а, ә, б, в), points and units.</p>")
M = ["# Geo-Land: draft Russian and English translations of teacher-created open sets", "", "Draft for review. Nothing has been loaded into the site. Kazakh is the current stored text.", ""]
H.append("<ul>")
for s in src:
    H.append("<li><a href='#%s'>%s</a> (%d questions)</li>" % (s["id"], html.escape(s["title"]), len(s["questions"])))
H.append("</ul>")

for s in src:
    t = tr[s["id"]]
    H.append("<h2 id='%s'>%s</h2><p class='muted'>Set id: %s</p>" % (s["id"], html.escape(s["title"]), s["id"]))
    M += ["## %s" % s["title"], "", "Set id: %s" % s["id"], ""]
    rows = [("Title", t["title"])]
    if (s.get("description") or "").strip(): rows.append(("Description", t["description"]))
    H.append("<table><tr><th></th><th>Қазақша</th><th>Русский</th><th>English</th></tr>")
    M += ["| | Қазақша | Русский | English |", "|---|---|---|---|"]
    for name, v in rows:
        H.append("<tr><td class='k'>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (name, cell(v["kk"]), cell(v["ru"]), cell(v["en"])))
        M.append("| %s | %s | %s | %s |" % (name, md(v["kk"]), md(v["ru"]), md(v["en"])))
    H.append("</table>")
    M.append("")
    H.append("<table><tr><th></th><th>Қазақша</th><th>Русский</th><th>English</th></tr>")
    M += ["| # | Қазақша | Русский | English |", "|---|---|---|---|"]
    for i, q in enumerate(s["questions"]):
        e = t["questions"][q["id"]]
        label = "#%d<br>%s pts" % (i + 1, q.get("points"))
        H.append("<tr><td class='k'>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (label, cell(e["text"]["kk"]), cell(e["text"]["ru"]), cell(e["text"]["en"])))
        M.append("| #%d (%s pts) | %s | %s | %s |" % (i + 1, q.get("points"), md(e["text"]["kk"]), md(e["text"]["ru"]), md(e["text"]["en"])))
        if "modelAnswer" in e:
            m = e["modelAnswer"]
            H.append("<tr><td class='k'>#%d model answer</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (i + 1, cell(m["kk"]), cell(m["ru"]), cell(m["en"])))
            M.append("| #%d model answer | %s | %s | %s |" % (i + 1, md(m["kk"]), md(m["ru"]), md(m["en"])))
    H.append("</table>")
    M.append("")
H.append("</body></html>")
open("review_translations.html", "w", encoding="utf-8").write("\n".join(H))
open("review_translations.md", "w", encoding="utf-8").write("\n".join(M))
print("ok")

