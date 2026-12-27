"""compare.py - compares the figures in the model with figures counted from the raw files (facts.json, written by facts_build.py).

    python compare.py query facts.json                      prints one DAX query that asks the model for every figure
    python compare.py facts facts.json facts_result.json    compares the answer; exit code 1 on a difference or a missing value
"""
import json, sys
F = json.load(open(sys.argv[2], encoding="utf-8"))["facts"]
if sys.argv[1] == "query":
    print("EVALUATE\nROW (\n    " + ",\n    ".join('"%s", %s' % (x["id"], x["dax"]) for x in F) + "\n)")
    sys.exit(0)
row = json.load(open(sys.argv[3], encoding="utf-8"))["results"][0]["tables"][0]["rows"][0]
row, bad = {k.strip("[]"): v for k, v in row.items()}, 0
for x in F:
    v = row.get(x["id"]); ok = v is not None and abs(float(v) - x["value"]) <= x["tol"]; bad += not ok
    print("%-4s %-18s model %s, raw count %s  (%s)" % ("ok" if ok else "DIFF", x["id"], v, x["value"], x["source"]))
print("%d figures compared, %d different or missing" % (len(F), bad))
sys.exit(1 if bad or not F else 0)
