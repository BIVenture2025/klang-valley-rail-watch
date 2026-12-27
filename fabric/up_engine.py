"""up_engine.py - upload engine/ (rail.py, holidays, events) with a SHA1 manifest to Files/engine; each file is read back."""
import hashlib, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fab
E = os.path.join(H, "..", "engine"); fs = ["rail.py", "holidays_kl_selangor.csv", "events.csv"]
man = {"sha1": {f: hashlib.sha1(open(os.path.join(E, f), "rb").read()).hexdigest() for f in fs}}
r = [fab.put_file(os.path.join(E, f), "Files/engine/" + f) for f in fs] + [fab.put_file(json.dumps(man, indent=1).encode(), "Files/engine/MANIFEST.json")]
print(json.dumps(r)); ok = all(x["ok"] for x in r); print("VERDICT", "OK" if ok else "FAIL"); sys.exit(0 if ok else 3)
