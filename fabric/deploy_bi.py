"""deploy_bi.py - write the Direct Lake model and the report, put them in the workspace, refresh, and compare the figures with the recount.

    python deploy_bi.py build model refresh report facts
"""
import json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fab
NAME, ROOT = "RailWatch", os.path.dirname(H)
OUT, CHK = os.path.join(ROOT, "report"), os.path.join(ROOT, "checks")
FACTS, RES = os.path.join(CHK, "facts.json"), os.path.join(CHK, "facts_result.json")
py = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, encoding="utf-8")
def build():
    p = py(os.path.join(ROOT, "model", "build_bi.py"), os.path.join(ROOT, "kit", "theme.json"), os.path.join(ROOT, "kit"), OUT, fab.IDS["workspace"], fab.IDS["lakehouse"])
    print(p.stdout[-400:], p.stderr[-800:]); return p.returncode == 0
def model():
    fab.IDS["model"], how, st, b, n = fab.upsert(NAME, "SemanticModel", os.path.join(OUT, NAME + ".SemanticModel"), "TMDL", "Direct Lake model. Source: data.gov.my, CC BY 4.0.")
    fab.save_ids(); print(how, st, "" if st in (200, 201) else str(b)[:1500]); return st in (200, 201)
def refresh():
    r = fab.refresh_model(fab.IDS["model"], 2); print(json.dumps(r)[:800]); return r.get("ok", False)
def report():
    rep = os.path.join(OUT, NAME + ".Report"); p = os.path.join(rep, "definition.pbir"); keep = open(p, encoding="utf-8").read(); j = json.loads(keep)
    j["datasetReference"] = {"byConnection": {"connectionString": "semanticmodelid=" + fab.IDS["model"]}}
    try:
        open(p, "w", encoding="utf-8").write(json.dumps(j, indent=2)); fab.IDS["report"], how, st, b, n = fab.upsert(NAME, "Report", rep, desc="Source: data.gov.my, CC BY 4.0.")
    finally: open(p, "w", encoding="utf-8").write(keep)
    fab.save_ids(); print(how, st, "" if st in (200, 201) else str(b)[:1500]); return st in (200, 201)
def facts():
    q = py(os.path.join(CHK, "compare.py"), "query", FACTS).stdout; st, b = fab.dax(fab.IDS["model"], q[q.find("EVALUATE"):].split("\n\n")[0].strip())
    json.dump(b, open(RES, "w"), indent=1); p = py(os.path.join(CHK, "compare.py"), "facts", FACTS, RES); print(p.stdout[-3000:]); return st == 200 and p.returncode == 0
if __name__ == "__main__":
    for step in sys.argv[1:]:
        ok = globals()[step](); print(step, "OK" if ok else "FAILED")
        if not ok: sys.exit(3)
