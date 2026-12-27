# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "__LH__",
# META       "default_lakehouse_name": "LH_KVRail",
# META       "default_lakehouse_workspace_id": "__WS__",
# META       "known_lakehouses": [
# META         {
# META           "id": "__LH__"
# META         }
# META       ]
# META     }
# META   }
# META }

# MARKDOWN ********************

# NB_Rail_Daily (Klang Valley Rail Watch)
#
# 1 Fetch: the yearly station-to-station files, the audited line totals and the station positions from data.gov.my. A file is downloaded only when
#   its ETag changed, so a corrected old year is picked up too.
# 2 Check: every file must have no missing day, no duplicate, no negative, and its station pairs must add up to the publisher's own totals.
#   A failed check stops the run before any gold table is touched.
# 3 Build: Files/engine/rail.py (checked against MANIFEST.json) makes the gold tables, the Shah Alam Line comparison and the 14-day forecast.
# 4 Write: each table is read back and counted. The verdict goes to Files/runs/daily_latest.json; a failed run raises.
# Source: data.gov.my, CC BY 4.0.

# CELL ********************

# no parameters

# CELL ********************

import datetime as dt, hashlib, json, os, sys, time, traceback
import pandas as pd, requests
from pyspark.sql import functions as SF

F = "/lakehouse/default/Files"
ENG, BRZ, RUNS, TMP = F + "/engine", F + "/bronze", F + "/runs", F + "/tmp"
for d in (BRZ, RUNS, TMP):
    os.makedirs(d, exist_ok=True)
man = json.load(open(ENG + "/MANIFEST.json"))
bad = [f for f, h in man["sha1"].items() if hashlib.sha1(open(os.path.join(ENG, f), "rb").read()).hexdigest() != h]
assert not bad, "engine files differ from MANIFEST.json: %s" % bad
sys.path.insert(0, ENG)
sys.modules.pop("rail", None)
import rail as R

t0 = time.time()
now = lambda: (dt.datetime.utcnow() + dt.timedelta(hours=8)).replace(microsecond=0)      # Malaysia time
res = {"started_myt": now().isoformat(), "files": {}, "tables": {}, "steps": {}}
S = "https://storage.data.gov.my/transportation/"
tick = lambda k: res["steps"].__setitem__(k, round(time.time() - t0))


def finish(verdict, err=None):
    res.update(verdict=verdict, seconds=round(time.time() - t0), ended_myt=now().isoformat())
    if err:
        res["error"] = err
    for n in ("daily_latest.json", "daily_%s.json" % now().strftime("%Y%m%d_%H%M%S")):
        json.dump(res, open(RUNS + "/" + n, "w"), indent=1, default=str)


def fetch(url, name, optional=False):
    tags = json.load(open(BRZ + "/etags.json")) if os.path.exists(BRZ + "/etags.json") else {}
    p, last = BRZ + "/" + name, None
    for k in range(4):
        try:
            h = {"User-Agent": "KVRailWatch/1.0"}
            if os.path.exists(p) and tags.get(name):
                h["If-None-Match"] = tags[name]
            r = requests.get(url, timeout=300, headers=h)
            if r.status_code == 404 and optional:
                return None
            if r.status_code == 304:
                return {"changed": 0, "last_modified": tags.get(name + "#lm")}
            r.raise_for_status()
            tag = r.headers.get("ETag")
            same = bool(tag) and tag == tags.get(name) and os.path.exists(p)
            open(p + ".part", "wb").write(r.content)
            os.replace(p + ".part", p)
            tags[name], tags[name + "#lm"] = tag, r.headers.get("Last-Modified")
            json.dump(tags, open(BRZ + "/etags.json", "w"), indent=1)
            return {"changed": 0 if same else 1, "last_modified": r.headers.get("Last-Modified")}
        except Exception as e:
            last = e
            time.sleep(20 * (k + 1))
    raise RuntimeError("%s: %s" % (name, last))


DATES = {"Date", "MonthStart", "Origin", "PeriodStart", "PeriodEnd", "AsOf", "LineDataTo", "OpenedOn", "FaresFrom", "EffectFrom", "EffectTo", "LastFullMonth"}


def write(name, df):
    p = TMP + "/" + name + ".parquet"
    df.to_parquet(p, index=False, coerce_timestamps="us", allow_truncated_timestamps=True)
    s = spark.read.parquet("Files/tmp/" + name + ".parquet")
    for c, t in s.dtypes:
        if c in DATES:
            s = s.withColumn(c, SF.col(c).cast("date"))
        elif t in ("int", "smallint", "tinyint", "boolean"):
            s = s.withColumn(c, SF.col(c).cast("bigint"))
    s.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable(name)
    n = spark.read.table(name).count()
    res["tables"][name] = {"rows": len(df), "read_back": n}
    assert n == len(df), "%s wrote %d rows, read back %d" % (name, len(df), n)

# CELL ********************

try:
    years = list(range(2023, now().year + 1))
    for y in years:
        f = fetch(S + "rail/rapidrail_%d_daily.parquet" % y, "rapidrail_%d_daily.parquet" % y, optional=(y == now().year and now().month == 1))
        if f is None:
            years = [k for k in years if k != y]          # the new year's file appears a day or two into January
        else:
            res["files"]["rapidrail_%d_daily" % y] = f
    res["files"]["ridership_headline"] = fetch(S + "ridership_headline.parquet", "ridership_headline.parquet")
    res["files"]["gtfs_rapid_rail_kl"] = fetch("https://api.data.gov.my/gtfs-static/prasarana?category=rapid-rail-kl", "gtfs_rapid_rail_kl.zip")
    tick("fetch")
    sds, rms, sas, names, load = [], [], [], {}, []
    for y in years:
        a, b_, c_, k, n = R.read_od(BRZ + "/rapidrail_%d_daily.parquet" % y)
        sds.append(a); rms.append(b_); sas.append(c_); names.update(n)
        ok = not (k["duplicates"] or k["negatives"] or k["nulls"] or k["missing_days"] or k["gap_out"] or k["gap_in"]) and k["station_total"] == k["publisher_total"]
        f = res["files"]["rapidrail_%d_daily" % y]
        f.update(k, ok=ok)
        load.append(dict(FileName="Station to station %d" % y, DataTo=k["last"], RowsRead=k["rows"], Trips=k["station_total"], PublisherTrips=k["publisher_total"],
                         MissingDays=k["missing_days"], Duplicates=k["duplicates"], Result="Passed" if ok else "Failed", LoadedAt=now().strftime("%d %b %Y %H:%M"), Changed=f["changed"]))
    failed = [x["FileName"] for x in load if x["Result"] != "Passed"]
    assert not failed, "data check failed, gold left as it was: %s" % failed
    tick("check")
    gold, met, bt = R.build_gold(pd.concat(sds), pd.concat(rms), pd.concat(sas), names, pd.read_parquet(BRZ + "/ridership_headline.parquet"),
                                 BRZ + "/gtfs_rapid_rail_kl.zip", ENG + "/holidays_kl_selangor.csv", ENG + "/events.csv")
    gold["gold_load"] = pd.DataFrame(load)
    res["metrics"] = met
    res["as_of"] = str(gold["gold_settings"].AsOf.iloc[0])[:10]
    tick("build")
    for name, df in gold.items():
        write(name, df)
    tick("write")
    assert met["model"] < met["floor"], "the forecast is no better than last week's same weekday: %s" % met
    finish("RAIL_OK")
except Exception as e:
    finish("RAIL_BLOCKED", str(e)[:1500] + "\n" + traceback.format_exc()[-1500:])
    raise
print(json.dumps({k: res[k] for k in ("verdict", "as_of", "metrics", "steps")}, indent=1))
