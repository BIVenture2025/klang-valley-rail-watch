"""offline.py - the whole report without Fabric: fetch the open data, check it, build the tables, and write a Power BI project with the data packed inside.

    pip install -r requirements.txt
    python offline.py                 about 5 to 15 minutes, most of it the forecast tests
    python offline.py --keep          use files already in work/raw, download nothing
Then open work/report/Klang Valley Rail Watch.pbip in Power BI Desktop and press Refresh.
Source: data.gov.my, CC BY 4.0.
"""
import datetime as dt, os, subprocess, sys
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "engine"))
import rail as R
RAW, PQ, OUT = (os.path.join(H, "work", x) for x in ("raw", "parquet", "report"))
for d in (RAW, PQ, OUT):
    os.makedirs(d, exist_ok=True)
now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)          # Malaysia time
S = "https://storage.data.gov.my/transportation/"
want = {"od_%d.parquet" % y: S + "rail/rapidrail_%d_daily.parquet" % y for y in range(2023, now.year + 1)}
want.update({"headline.parquet": S + "ridership_headline.parquet", "gtfs.zip": "https://api.data.gov.my/gtfs-static/prasarana?category=rapid-rail-kl"})
if "--keep" not in sys.argv:
    import requests
    for f, u in want.items():
        r = requests.get(u, timeout=300)
        if r.status_code == 404 and f == "od_%d.parquet" % now.year and now.month == 1:
            continue                                                     # the new year's file appears a day or two into January
        r.raise_for_status()
        open(os.path.join(RAW, f), "wb").write(r.content)
        print("fetched", f, len(r.content), "bytes")
sds, rms, sas, names, load = [], [], [], {}, []
for f in sorted(x for x in os.listdir(RAW) if x.startswith("od_")):
    a, b, c, k, n = R.read_od(os.path.join(RAW, f))
    ok = not (k["duplicates"] or k["negatives"] or k["nulls"] or k["missing_days"] or k["gap_out"] or k["gap_in"]) and k["station_total"] == k["publisher_total"]
    print(f, "%d rows, %d trips, to %s," % (k["rows"], k["station_total"], k["last"]), "passed" if ok else "FAILED %s" % k)
    sds.append(a); rms.append(b); sas.append(c); names.update(n)
    load.append(dict(FileName="Station to station " + f[3:7], DataTo=k["last"], RowsRead=k["rows"], Trips=k["station_total"], PublisherTrips=k["publisher_total"], MissingDays=k["missing_days"],
                     Duplicates=k["duplicates"], Result="Passed" if ok else "Failed", LoadedAt=now.strftime("%d %b %Y %H:%M"), Changed=1))
assert load and all(x["Result"] == "Passed" for x in load), "a data check failed: nothing was built"
E = os.path.join(H, "engine")
gold, met, _ = R.build_gold(pd.concat(sds), pd.concat(rms), pd.concat(sas), names, pd.read_parquet(os.path.join(RAW, "headline.parquet")), os.path.join(RAW, "gtfs.zip"),
                            os.path.join(E, "holidays_kl_selangor.csv"), os.path.join(E, "events.csv"))
gold["gold_load"] = pd.DataFrame(load)
for n, d in gold.items():
    d.to_parquet(os.path.join(PQ, n + ".parquet"), index=False, coerce_timestamps="us", allow_truncated_timestamps=True)
print("forecast error %.1f%%, last week's same weekday %.1f%%" % (100 * met["model"], 100 * met["floor"]))
subprocess.run([sys.executable, os.path.join(H, "model", "build_bi.py"), os.path.join(H, "kit", "theme.json"), os.path.join(H, "kit"), OUT, "-", "-", "--snapshot", PQ], check=True)
