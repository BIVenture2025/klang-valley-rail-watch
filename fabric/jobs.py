"""jobs.py - short steps; nothing here waits for a job.
    python jobs.py deploy <notebook>          create or update ../notebook/<notebook>.Notebook
    python jobs.py submit <item> <jobtype> [k=v ...]   start a job; the location goes to job_<item>.json
    python jobs.py poll <item>                one status read
    python jobs.py get <remote> <local>       read a OneLake file
    python jobs.py put <local> <remote>
"""
import base64, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fab
TYPES = {"NB": "Notebook", "PL": "DataPipeline"}
a = sys.argv[1:]
WS, LH = fab.IDS.get("workspace"), fab.IDS.get("lakehouse")
ok, out = False, {}
if a[0] == "deploy":
    src = open(os.path.join(HERE, "..", "notebook", a[1] + ".Notebook", "notebook-content.py"), encoding="utf-8").read().replace("__WS__", WS).replace("__LH__", LH)
    iid, how, st, b, n = fab.upsert(a[1], "Notebook", parts=[{"path": "notebook-content.py", "payload": base64.b64encode(src.encode()).decode(), "payloadType": "InlineBase64"}],
                                    fmt="fabricGitSource", desc="Klang Valley Rail Watch")
    out = {"id": iid, "how": how, "http": st, "error": None if st in (200, 201) else str(b)[:800]}; ok = bool(iid) and st in (200, 201)
elif a[0] == "submit":
    iid = fab.item(a[1], TYPES[a[1][:2]])
    kv = dict(x.split("=", 1) for x in a[3:])
    body = {"executionData": {"parameters": ({k: {"value": v, "type": "string"} for k, v in kv.items()} if a[2] == "RunNotebook" else kv)}} if kv else {}
    st, b, h = fab.call("POST", fab.FAB + "workspaces/%s/items/%s/jobs/instances?jobType=%s" % (WS, iid, a[2]), body)
    loc = h.get("Location") or h.get("location"); out = {"http": st, "location": loc, "body": str(b)[:500]}; ok = st == 202 and bool(loc)
    json.dump(out, open(os.path.join(HERE, "job_%s.json" % a[1]), "w"))
elif a[0] == "poll":
    loc = json.load(open(os.path.join(HERE, "job_%s.json" % a[1])))["location"]
    st, b, _ = fab.call("GET", loc); out = {"http": st, "status": b.get("status") if isinstance(b, dict) else b, "failureReason": b.get("failureReason") if isinstance(b, dict) else None}; ok = st == 200
elif a[0] == "get":
    s, raw = fab.get_file(a[1]); out = {"http": s, "bytes": len(raw) if s == 200 else 0}; ok = s == 200
    if ok: open(os.path.join(HERE, a[2]), "wb").write(raw)
elif a[0] == "put":
    out = fab.put_file(os.path.join(HERE, a[1]), a[2]); ok = out["ok"]
print(json.dumps(out)); print("VERDICT", "OK" if ok else "FAIL"); sys.exit(0 if ok else 3)
