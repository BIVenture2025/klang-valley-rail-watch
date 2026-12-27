"""pipeline.py - PL_Rail_Nightly: runs NB_Rail_Daily (the notebook raises when a check fails, so the pipeline fails too) and its daily schedule, 05:20 Malaysia time."""
import base64, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fab
WS = fab.IDS["workspace"]; nb = fab.item("NB_Rail_Daily", "Notebook")
pl = {"properties": {"activities": [{"name": "Load_check_build", "type": "TridentNotebook", "dependsOn": [], "policy": {"timeout": "0.01:30:00", "retry": 2, "retryIntervalInSeconds": 600, "secureOutput": False, "secureInput": False},
      "typeProperties": {"notebookId": nb, "workspaceId": WS}}]}}
pid, how, st, b, n = fab.upsert("PL_Rail_Nightly", "DataPipeline", parts=[{"path": "pipeline-content.json", "payload": base64.b64encode(json.dumps(pl).encode()).decode(), "payloadType": "InlineBase64"}], desc="Nightly: fetch, check, build, forecast")
fab.IDS["pipeline"] = pid; fab.save_ids(); print("pipeline", pid, how, st)
base = fab.FAB + "workspaces/%s/items/%s/jobs/Pipeline/schedules" % (WS, pid)
body = {"enabled": True, "configuration": {"startDateTime": "2026-12-27T00:00:00", "endDateTime": "2027-12-31T23:59:00", "localTimeZoneId": "Singapore Standard Time", "type": "Daily", "times": ["05:20"]}}
s0, h, _ = fab.call("GET", base); have = h.get("value", []) if isinstance(h, dict) else []
s1, r, _ = fab.call("PATCH", base + "/" + have[0]["id"], body) if have else fab.call("POST", base, body)
s2, back, _ = fab.call("GET", base); print(s1, json.dumps(back)[:900])
ok = bool(pid) and st in (200, 201) and s1 in (200, 201) and len(back.get("value", [])) == 1; print("VERDICT", "OK" if ok else "FAIL"); sys.exit(0 if ok else 3)
