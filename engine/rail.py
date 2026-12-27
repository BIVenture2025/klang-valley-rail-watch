"""rail.py - Klang Valley Rail Watch engine. Pure pandas; the same file runs offline and in the Fabric notebook.

read_od        one yearly parquet from data.gov.my to station-day, route-month and Shah Alam flow tables, with its checks
build_dims     stations (codes, names, line, position, group), lines, calendar with public holidays
effect         Shah Alam Line effect on the older stations: working-day averages, a year apart, before and after opening
forecast       14-day entries per station: gradient boosting on the ratio to the station's usual same-weekday level
"""
import re
import zipfile

import numpy as np
import pandas as pd

ALL = "A0"
OPENED = pd.Timestamp("2026-06-29")      # first day of service
FARES = pd.Timestamp("2026-08-01")       # first paid day; also the first day in the station-to-station file
INTERCHANGE_KM, NEAR_KM = 0.5, 5.0
HORIZON = 14
LINES = [("AG", "Ampang and Sri Petaling Lines", "LRT", "rail_lrt_ampang", "#C2620A", 1), ("KJ", "Kelana Jaya Line", "LRT", "rail_lrt_kj", "#C8102E", 2),
         ("SA", "Shah Alam Line", "LRT", "rail_lrt_shah_alam", "#1F6FB5", 3), ("KG", "Kajang Line", "MRT", "rail_mrt_kajang", "#047940", 4),
         ("PYL", "Putrajaya Line", "MRT", "rail_mrt_pjy", "#A87900", 5), ("MR", "KL Monorail", "Monorail", "rail_monorail", "#5E8C00", 6)]
FIX = {"Cgc Glenmarie": "Glenmarie", "Bandar Tun Hussien Onn": "Bandar Tun Hussein Onn", "Bank Rakyat Bangsar": "Bangsar"}   # publisher spellings and sponsor names


def line_of(code):
    p = re.match(r"[A-Z]+", code)[0]
    return "AG" if p == "SP" else p


# ------------------------------------------------------------------------------------------------ station-to-station files
def read_od(path):
    d = pd.read_parquet(path)
    d["date"] = pd.to_datetime(d["date"])
    for c in ("origin", "destination"):
        d[c] = d[c].astype("category")
    dup = int(d.duplicated(["date", "origin", "destination"]).sum())
    neg, nulls = int((d.ridership < 0).sum()), int(d.isna().sum().sum())
    ao, ad = d.origin.astype(str).str.startswith(ALL), d.destination.astype(str).str.startswith(ALL)
    n = d[~ao & ~ad & (d.ridership > 0)].copy()
    n["o"], n["dd"] = n.origin.astype(str).str.split(":").str[0], n.destination.astype(str).str.split(":").str[0]
    ent = n.groupby(["date", "o"], observed=True).ridership.sum().rename("Entries")
    ext = n.groupby(["date", "dd"], observed=True).ridership.sum().rename("Exits")
    # the publisher's own "All Stations" rows must equal the sum of the station pairs
    pub_in = d[ao & ~ad].assign(c=lambda x: x.destination.astype(str).str.split(":").str[0]).groupby(["date", "c"]).ridership.sum()
    pub_out = d[~ao & ad].assign(c=lambda x: x.origin.astype(str).str.split(":").str[0]).groupby(["date", "c"]).ridership.sum()
    gap_out = int((pub_out.reindex(ent.index.rename(["date", "c"]), fill_value=0).values != ent.values).sum())
    gap_in = int((pub_in.reindex(ext.index.rename(["date", "c"]), fill_value=0).values != ext.values).sum())
    ent.index.names = ext.index.names = ["Date", "StationCode"]
    sd = pd.concat([ent, ext], axis=1).fillna(0).astype("int64").reset_index()
    n["MonthStart"] = n.date.values.astype("datetime64[M]")
    rm = n.groupby(["MonthStart", "o", "dd"], observed=True).ridership.sum().reset_index()
    rm.columns = ["MonthStart", "FromCode", "ToCode", "Trips"]
    sa = n[n.o.str.startswith("SA") | n.dd.str.startswith("SA")].groupby(["date", "o", "dd"], observed=True).ridership.sum().reset_index()
    sa.columns = ["Date", "FromCode", "ToCode", "Trips"]
    days = d.date.nunique()
    span = (d.date.max() - d.date.min()).days + 1
    chk = dict(rows=len(d), days=int(days), missing_days=int(span - days), first=str(d.date.min())[:10], last=str(d.date.max())[:10], duplicates=dup, negatives=neg,
               nulls=nulls, station_total=int(n.ridership.sum()), publisher_total=int(d[ao & ~ad].ridership.sum()), gap_out=gap_out, gap_in=gap_in)
    names = {str(x).split(":")[0]: str(x).split(":", 1)[1].strip() for x in d.origin.cat.categories if not str(x).startswith(ALL)}
    return sd, rm, sa, chk, names


# ------------------------------------------------------------------------------------------------ dimensions
def _km(a, b, c, d):
    r = np.pi / 180
    x = np.sin((c - a) * r / 2) ** 2 + np.cos(a * r) * np.cos(c * r) * np.sin((d - b) * r / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(x))


def build_stations(names, gtfs_zip):
    s = pd.read_csv(zipfile.ZipFile(gtfs_zip).open("stops.txt"))
    s["StationCode"] = [re.sub(r"(\D+)0*(\d+)\D*$", lambda m: m[1].replace("PY", "PYL") + m[2].zfill(2), x) for x in s.stop_id]
    s = s.drop_duplicates("StationCode").set_index("StationCode")
    t = pd.DataFrame({"StationCode": sorted(names)})
    t["StationName"] = [FIX.get(names[c], names[c]) for c in t.StationCode]
    t["Station"] = t.StationName + " (" + t.StationCode + ")"
    t["LineCode"] = t.StationCode.map(line_of)
    t["Line"] = t.LineCode.map({x[0]: x[1] for x in LINES})
    t["Latitude"], t["Longitude"] = t.StationCode.map(s.stop_lat), t.StationCode.map(s.stop_lon)
    assert t.Latitude.notna().all(), "no position for %s" % list(t[t.Latitude.isna()].StationCode)
    sa = t[t.LineCode == "SA"]
    km = np.array([_km(a, b, sa.Latitude.values, sa.Longitude.values) for a, b in zip(t.Latitude, t.Longitude)])
    t["KmToShahAlamLine"] = km.min(1).round(2)
    t["NearestShahAlam"] = sa.StationName.values[km.argmin(1)]
    t["StationGroup"] = np.where(t.LineCode == "SA", "Shah Alam Line", np.where(t.KmToShahAlamLine <= INTERCHANGE_KM, "Interchange",
                                 np.where(t.KmToShahAlamLine <= NEAR_KM, "Nearby", "Rest of network")))
    t["GroupOrder"] = t.StationGroup.map({"Shah Alam Line": 1, "Interchange": 2, "Nearby": 3, "Rest of network": 4})
    return t


def build_calendar(hol_csv, first, last, events_csv=None):
    h = pd.read_csv(hol_csv, parse_dates=["Date"]).set_index("Date")
    c = pd.DataFrame({"Date": pd.date_range(first, last)})
    c["Year"], c["MonthNo"] = c.Date.dt.year, c.Date.dt.month
    c["MonthStart"] = c.Date.values.astype("datetime64[M]")
    c["Weekday"], c["WeekdayNo"] = c.Date.dt.strftime("%a"), c.Date.dt.dayofweek + 1
    c["Holiday"] = c.Date.map(h.Holiday)
    c["Event"] = c.Date.map(pd.read_csv(events_csv, parse_dates=["Date"]).set_index("Date").Event) if events_csv else None
    c["Note"] = c.Event.fillna(c.Holiday) if events_csv else c.Holiday
    c["DayType"] = np.where(c.Holiday.notna(), "Public holiday", np.where(c.WeekdayNo == 6, "Saturday", np.where(c.WeekdayNo == 7, "Sunday", "Working day")))
    c["DayTypeOrder"] = c.DayType.map({"Working day": 1, "Saturday": 2, "Sunday": 3, "Public holiday": 4})
    c["IsWorkingDay"] = (c.DayType == "Working day").astype(int)
    return c


# ------------------------------------------------------------------------------------------------ Shah Alam Line effect
def effect(sd, st, cal, last):
    """Average working-day entries: Jan to 28 Jun and Aug to the last full month, this year against last year."""
    y = OPENED.year
    end = min((last + pd.Timedelta(days=1)).replace(day=1) - pd.Timedelta(days=1), pd.Timestamp(y, 12, 31))       # last full month
    win = {"BeforeLY": (pd.Timestamp(y - 1, 1, 1), pd.Timestamp(y - 1, 6, 28)), "Before": (pd.Timestamp(y, 1, 1), OPENED - pd.Timedelta(days=1)),
           "AfterLY": (FARES - pd.DateOffset(years=1), end - pd.DateOffset(years=1)), "After": (FARES, end)}
    d = sd.merge(cal[["Date", "IsWorkingDay"]], on="Date")
    d = d[d.IsWorkingDay == 1]
    out = st[["StationCode", "StationGroup"]].set_index("StationCode")
    for k, (a, b) in win.items():
        x = d[(d.Date >= a) & (d.Date <= b)]
        out[k] = x.groupby("StationCode").Entries.sum() / x.Date.nunique()
    out = out.fillna(0.0)
    old = out.StationGroup != "Shah Alam Line"
    out["Expected"] = np.where(old, out.AfterLY * out.Before / out.BeforeLY.replace(0, np.nan), np.nan)   # last year's level at the growth seen before opening
    out["Extra"] = np.where(old, out.After - out.Expected, np.nan)
    out["PeriodStart"], out["PeriodEnd"] = win["After"]
    return out.reset_index()


def sa_flows(sa, st):
    ic = set(st[(st.LineCode == "SA") & (st.StationName.isin(["Bandar Utama", "Glenmarie 2"]))].StationCode)
    a, b = sa.FromCode.isin(ic), sa.ToCode.isin(ic)
    both_sa = sa.FromCode.str.startswith("SA") & sa.ToCode.str.startswith("SA")
    sa = sa.assign(TripKind=np.where(~both_sa, "To or from another line", np.where(a | b, "Uses an interchange", "Within the line")))
    return sa.groupby(["Date", "TripKind"]).Trips.sum().reset_index()


# ------------------------------------------------------------------------------------------------ forecast
FEATS = ["h", "dow", "hol", "eve", "after", "bridge", "month", "dom", "trend", "spread", "ly", "sat", "stn"]


def _panel(sd, cal):
    w = sd.pivot_table(index="Date", columns="StationCode", values="Entries", aggfunc="sum")
    w = w.reindex(pd.date_range(w.index.min(), w.index.max()))
    c = cal.set_index("Date")
    return w, c


def _hol_group(c):
    n = c.Holiday.fillna("")
    g = np.zeros(len(c), int)
    for i, pat in enumerate(["New Year's Day", "Chinese New Year", "Aidilfitri", "Haji|Awal|Maulid|Nuzul", "Deepavali|Thaipusam|Wesak|Christmas", "National|Malaysia Day|Labour|Agong|Federal|Sultan"], 1):
        g[n.str.contains(pat).values & (g == 0)] = i
    return pd.Series(g, c.index)


def features(w, c, origin, horizons=range(1, HORIZON + 1)):
    """Rows for every station and horizon, using only data up to `origin`."""
    hist = w.loc[:origin]
    hol = _hol_group(c)
    ordinary = (c.DayType != "Public holiday")
    rows = []
    r28 = hist.iloc[-28:]
    prev = hist.iloc[-56:-28]
    for h in horizons:
        t = origin + pd.Timedelta(days=h)
        same = [t - pd.Timedelta(days=7 * k) for k in range(1, 12)]
        same = [x for x in same if x <= origin and ordinary.get(x, True)][:4]     # last four ordinary days of the same weekday
        base = hist.reindex(same).median()
        ly = t - pd.Timedelta(days=364)
        lyb = [ly - pd.Timedelta(days=7 * k) for k in range(1, 5)]
        lyv = (w.reindex([ly]).iloc[0] / w.reindex(lyb).median()) if ly in w.index and ly <= origin and hol.get(ly, 0) == 0 else pd.Series(np.nan, w.columns)
        f = pd.DataFrame({"StationCode": w.columns, "base": base.values, "h": h, "dow": t.dayofweek, "hol": hol.get(t, 0), "eve": hol.get(t + pd.Timedelta(days=1), 0),
                          "after": hol.get(t - pd.Timedelta(days=1), 0),
                          "bridge": int(t.dayofweek < 5 and hol.get(t, 0) == 0 and ((hol.get(t - pd.Timedelta(days=1), 0) > 0 and t.dayofweek == 4) or (hol.get(t + pd.Timedelta(days=1), 0) > 0 and t.dayofweek == 0))),
                          "month": t.month, "dom": t.day, "trend": (r28.median() / prev.median()).values,      # medians, so one concert night does not lift the next fortnight
                          "spread": ((r28.quantile(0.75) - r28.quantile(0.25)) / r28.median()).values, "ly": lyv.values})
        # the station's own Saturday-to-working-day ratio tells leisure stations from office stations
        s_, wd = r28[r28.index.dayofweek == 5].median(), r28[r28.index.dayofweek < 5].median()
        f["sat"] = (s_ / wd).values
        f["Date"], f["Origin"] = t, origin
        f["floor"] = hist.reindex([t - pd.Timedelta(days=7 * int(np.ceil(h / 7)))]).iloc[0].values       # same weekday, latest week
        rows.append(f)
    x = pd.concat(rows)
    x["stn"] = x.StationCode.astype("category").cat.codes
    return x[(x.base > 0)]


def _fit(tr):
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = HistGradientBoostingRegressor(loss="absolute_error", max_iter=300, learning_rate=0.06, max_leaf_nodes=31, min_samples_leaf=60, l2_regularization=1.0,
                                      categorical_features=[FEATS.index(k) for k in ("dow", "hol", "eve", "after")], random_state=7)
    y = np.log(tr.y.clip(lower=1) / tr.base).clip(-3, 3)
    return m.fit(tr[FEATS], y, sample_weight=np.sqrt(tr.base))


def _attach(x, w):
    lk = w.stack().rename("y")
    return x.join(lk, on=["Date", "StationCode"])


def training_set(w, c, last, step=7, first="2023-06-05"):
    return _attach(pd.concat([features(w, c, o) for o in pd.date_range(first, last - pd.Timedelta(days=1), freq="%dD" % step)]), w).dropna(subset=["y"])


def predict(m, x):
    return x.base * np.exp(m.predict(x[FEATS]))


def wape(a, p):
    return float(np.abs(a - p).sum() / a.sum())


def backtest(w, c, ts, last, n_origins=12):
    """Rolling origins, one a week; the model is refitted for each origin on what was known then."""
    out = []
    origins = [last - pd.Timedelta(days=HORIZON + 7 * k) for k in range(n_origins)][::-1]
    for o in origins:
        tr = ts[ts.Date <= o]
        x = _attach(features(w, c, o), w).dropna(subset=["y"])
        x["pred"] = predict(_fit(tr), x)
        out.append(x[["Origin", "Date", "StationCode", "h", "y", "pred", "floor", "base"]])
    b = pd.concat(out)
    return b.merge(c[["DayType"]], left_on="Date", right_index=True)


# ------------------------------------------------------------------------------------------------ ranges, unusual days, gold tables
def _scale(b):
    """Usual size of the log error per station, working days and other days apart (median absolute deviation)."""
    x = b.assign(e=np.log(b.y.clip(lower=1) / b.pred), wk=(b.DayType == "Working day").astype(int))
    g = x.groupby(["StationCode", "wk"]).e
    s = pd.DataFrame({"mid": g.median(), "mad": g.apply(lambda v: 1.4826 * (v - v.median()).abs().median())}).reset_index()
    s["mad"] = s["mad"].clip(lower=0.03, upper=0.35)      # the ceiling keeps a stadium station's match days from hiding a concert
    return s


def bands(b, lo=0.1, hi=0.9):
    """80% range of actual / forecast from the backtest, unusual days left out: per station, and for the whole network."""
    x = b.assign(q=b.y / b.pred, wk=(b.DayType == "Working day").astype(int)).merge(_scale(b), on=["StationCode", "wk"])
    x = x[((np.log(x.q.clip(lower=1e-6)) - x.mid) / x["mad"]).abs() < Z]            # one-off events do not widen the range
    g = x.groupby(["StationCode", "wk"]).q
    st = pd.DataFrame({"lo": g.quantile(lo), "hi": g.quantile(hi)}).reset_index()
    n = x.groupby(["Origin", "Date", "wk"])[["y", "pred"]].sum().reset_index()
    n["q"] = n.y / n.pred
    net = n.groupby("wk").q.quantile([lo, hi]).unstack()
    net.columns = ["lo", "hi"]
    return st, net


def band_coverage(b, cut=8):
    """Share of held-out station days inside the 80% range, with the range set on the first `cut` origins only."""
    o = sorted(b.Origin.unique())
    sb, _ = bands(b[b.Origin.isin(o[:cut])])
    t = b[b.Origin.isin(o[cut:])].assign(wk=lambda x: (x.DayType == "Working day").astype(int)).merge(sb, on=["StationCode", "wk"])
    return float(((t.y >= t.pred * np.minimum(t.lo, 1)) & (t.y <= t.pred * np.maximum(t.hi, 1))).mean())


Z, MIN_PCT, MIN_GAP = 4.0, 0.20, 500        # an unusual day: 4 times the station's usual error, 20% and 500 entries away


def watch(b, last, days=28):
    """Actual against the forecast made at most a week earlier; flags the unusual station days."""
    x = b[(b.h <= 7) & (b.Date > last - pd.Timedelta(days=days))].copy()
    x["wk"] = (x.DayType == "Working day").astype(int)
    x = x.merge(_scale(b), on=["StationCode", "wk"])
    x["Gap"] = x.y - x.pred
    x["Score"] = (np.log(x.y.clip(lower=1) / x.pred) - x.mid) / x["mad"]
    x["IsUnusual"] = ((x.Score.abs() >= Z) & (x.Gap.abs() >= MIN_GAP) & ((x.Gap / x.pred).abs() >= MIN_PCT)).astype(int)
    x["Direction"] = np.where(x.IsUnusual == 0, "As expected", np.where(x.Gap > 0, "Above expected", "Below expected"))
    return x


def build_gold(sd, rm, sa, names, headline, gtfs_zip, hol_csv, events_csv=None, n_origins=12):
    st = build_stations(names, gtfs_zip)
    last = sd.Date.max()
    cal = build_calendar(hol_csv, "2023-01-01", "2027-12-31", events_csv)
    cal["IsLatestDay"] = (cal.Date == last).astype(int)
    lines = pd.DataFrame([(a, b, c, e, f) for a, b, c, _, e, f in LINES], columns=["LineCode", "Line", "Mode", "LineColour", "LineOrder"])
    h = headline.copy()
    h["Date"] = pd.to_datetime(h["date"])
    ld = pd.concat([pd.DataFrame({"Date": h.Date, "LineCode": a, "Trips": h[col]}) for a, _, _, col, _, _ in LINES])
    ld = ld[(ld.Trips > 0) & (ld.Date >= "2023-01-01")].astype({"Trips": "int64"})
    w, c = _panel(sd, cal)
    ts = training_set(w, c, last)
    b = backtest(w, c, ts, last, n_origins)
    o7 = last - pd.Timedelta(days=7)                                                   # latest week, so the watch list reaches the last day
    x = _attach(features(w, c, o7, range(1, 8)), w).dropna(subset=["y"])
    x["pred"] = predict(_fit(ts[ts.Date <= o7]), x)
    x = x[["Origin", "Date", "StationCode", "h", "y", "pred", "floor", "base"]].merge(c[["DayType"]], left_on="Date", right_index=True)
    wt = watch(pd.concat([b, x]).drop_duplicates(["Date", "StationCode", "h"]).sort_values("h"), last)
    wt = wt.drop_duplicates(["Date", "StationCode"])
    f = features(w, c, last)
    f["Forecast"] = predict(_fit(ts), f)
    f["wk"] = f.Date.map(c.IsWorkingDay)
    sb, nb = bands(b)
    f = f.merge(sb, on=["StationCode", "wk"], how="left").fillna({"lo": 0.8, "hi": 1.2})
    f["Low"], f["High"] = f.Forecast * np.minimum(f.lo, 1), f.Forecast * np.maximum(f.hi, 1)
    net = f.groupby(["Date", "wk"]).Forecast.sum().reset_index()
    net["Low"], net["High"] = net.Forecast * net.wk.map(nb.lo), net.Forecast * net.wk.map(nb.hi)
    bt = b.assign(em=(b.y - b.pred).abs(), ef=(b.y - b.floor).abs()).groupby(["Origin", "Date", "DayType"]).agg(
        Actual=("y", "sum"), ModelError=("em", "sum"), FloorError=("ef", "sum")).reset_index()
    ef = effect(sd, st, cal, last)
    full = (last + pd.Timedelta(days=1)).replace(day=1) - pd.DateOffset(months=1)      # first day of the last full month
    cover = band_coverage(b)
    gold = {
        "dim_station": st, "dim_line": lines, "dim_date": cal, "fact_station_day": sd, "fact_route_month": rm, "fact_line_day": ld, "fact_sa_flow": sa_flows(sa, st),
        "fact_effect": ef.drop(columns=["StationGroup"]), "fact_forecast": f[["Date", "StationCode", "Forecast", "Low", "High"]],
        "fact_forecast_network": net[["Date", "Forecast", "Low", "High"]],
        "fact_watch": wt.rename(columns={"y": "Actual", "pred": "Expected"})[["Date", "StationCode", "Actual", "Expected", "Gap", "Score", "IsUnusual", "Direction"]],
        "fact_backtest": bt,
        "gold_settings": pd.DataFrame([dict(AsOf=last, LineDataTo=ld.Date.max(), OpenedOn=OPENED, FaresFrom=FARES, DailyTarget=67000, NearbyKm=NEAR_KM, HorizonDays=HORIZON,
                                            EffectFrom=ef.PeriodStart.iloc[0], EffectTo=ef.PeriodEnd.iloc[0], UnusualPct=MIN_PCT, UnusualGap=MIN_GAP, BacktestWeeks=n_origins,
                                            LastFullMonth=full, RangeCoverage=cover, WindowDays=28, YearBackDays=364)])}
    met = dict(model=wape(b.y, b.pred), floor=wape(b.y, b.floor), rows=len(b), origins=int(b.Origin.nunique()), coverage=cover)
    return gold, met, b
