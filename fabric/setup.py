"""setup.py - find or create the lakehouse LH_KVRail in your workspace and write ids.json.

    python setup.py <your-workspace-id>        the part after /groups/ in the workspace address
"""
import sys, time
import fab
fab.IDS["workspace"] = ws = sys.argv[1]
lh = fab.item("LH_KVRail", "Lakehouse")
if not lh:
    st, b = fab.lro(*fab.call("POST", fab.FAB + "workspaces/%s/lakehouses" % ws, {"displayName": "LH_KVRail", "description": "Rail files, tables and forecast. Source: data.gov.my, CC BY 4.0."}))
    print("create", st, "" if st in (200, 201) else b); time.sleep(5); lh = fab.item("LH_KVRail", "Lakehouse")
assert lh, "no lakehouse"
fab.IDS["lakehouse"] = lh; fab.save_ids(); print("ids.json written")
