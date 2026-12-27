"""facts_build.py - recounts the headline numbers straight from the data.gov.my files with DuckDB SQL (not with rail.py), writes facts.json.
    python checks/facts_build.py work/raw engine/holidays_kl_selangor.csv checks/facts.json"""
import duckdb, json, sys
raw, hol, out = sys.argv[1:4]
c = duckdb.connect()
c.execute(f"""create table od as select date::date d, split_part(origin,':',1) o, split_part(destination,':',1) t, ridership r from read_parquet('{raw}/od_*.parquet')
 where origin not like 'A0%' and destination not like 'A0%'""")
c.execute(f"create table hl as select * from read_parquet('{raw}/headline.parquet')"); c.execute(f"create table hol as select Date::date d from read_csv('{hol}')")
c.execute("create table cal as select d, (isodow(d)<6 and d not in (select d from hol)) wk from (select distinct d from od)")
q = lambda s: c.execute(s).fetchone()[0]
A = "(select max(d) from od)"
F = []
def f(i, dax, v, tol, src): F.append(dict(id=i, dax=dax, value=float(v) if not isinstance(v, int) else v, tol=tol, source=src))
f("all_trips", "[Trips]", int(q("select sum(r) from od")), 0, "sum of station pairs, all years")
f("latest_day", "[Trips Latest Day]", int(q(f"select sum(r) from od where d={A}")), 0, "sum on the last day")
f("avg28", "[Daily Average]", q(f"select sum(r)/28.0 from od where d>{A}-28"), 0.01, "last 28 days / 28")
f("avg28_ly", "[Daily Average Last Year]", q(f"select sum(r)/28.0 from od where d>{A}-392 and d<={A}-364"), 0.01, "same 28 weekdays, 364 days earlier")
f("older_change", "[Change on Last Year, Older Lines %]", q(f"select sum(r) filter (where d>{A}-28)*1.0/sum(r) filter (where d>{A}-392 and d<={A}-364)-1 from od where o not like 'SA%'"), 0.0001, "28 days against the same weekdays, Shah Alam Line stations left out")
f("weekday_fri", 'CALCULATE ( [Weekday Average], dim_date[Weekday] = "Fri" )', q(f"select sum(r)/4.0 from od where d>{A}-28 and isodow(d)=5"), 0.01, "average of the four Fridays")
f("weekday_sun", 'CALCULATE ( [Weekday Average], dim_date[Weekday] = "Sun" )', q(f"select sum(r)/4.0 from od where d>{A}-28 and isodow(d)=7"), 0.01, "average of the four Sundays")
f("concert_flagged", 'CALCULATE ( [Unusual Station Days], dim_station[StationCode] = "SP17", dim_date[Date] >= DATE ( 2026, 12, 12 ), dim_date[Date] <= DATE ( 2026, 12, 13 ) )', 2, 0, "Bukit Jalil on both BTS concert days must be flagged (known event, The Star 8 Dec 2026)")
f("stations", "COUNTROWS ( dim_station )", int(q("select count(distinct o) from od")), 0, "distinct origins")
f("klcc_avg28", 'CALCULATE ( [Daily Average], dim_station[StationCode] = "KJ10" )', q(f"select sum(r)/28.0 from od where o='KJ10' and d>{A}-28"), 0.01, "KLCC entries, last 28 days")
f("bukitjalil_1212", 'CALCULATE ( [Trips], dim_station[StationCode] = "SP17", dim_date[Date] = DATE ( 2026, 12, 12 ) )', int(q("select sum(r) from od where o='SP17' and d='2026-12-12'")), 0, "Bukit Jalil, 12 Dec 2026")
f("workday_nov", "CALCULATE ( [Trips per Working Day], dim_date[MonthStart] = DATE ( 2026, 11, 1 ) )", q("select sum(r)/count(distinct d) from od join cal using(d) where wk and d between '2026-11-01' and '2026-11-30'"), 0.01, "Nov 2026 working days")
P = "date::date>='2026-08-01' and rail_lrt_shah_alam>0"
f("sa_avg", "[Shah Alam Line Daily Average]", q(f"select avg(rail_lrt_shah_alam) from hl where {P}"), 0.01, "headline file from 1 Aug 2026")
f("sa_free", "[Shah Alam Line Free Period Average]", q("select avg(rail_lrt_shah_alam) from hl where date::date between '2026-06-29' and '2026-07-31'"), 0.01, "headline file 29 Jun to 31 Jul 2026")
f("sa_share", "[Share of Estimate]", q(f"select avg(rail_lrt_shah_alam)/67000 from hl where {P}"), 0.0001, "average / 67,000")
f("kj_month", 'CALCULATE ( [Line Trips Latest Month], dim_line[LineCode] = "KJ" )', q("select avg(rail_lrt_kj) from hl join cal on d=date::date where wk and d between '2026-11-01' and '2026-11-30'"), 0.01, "headline, Nov 2026 working days")
f("kj_month_ly", 'CALCULATE ( [Line Trips a Year Earlier], dim_line[LineCode] = "KJ" )', q("select avg(rail_lrt_kj) from hl join cal on d=date::date where wk and d between '2025-11-01' and '2025-11-30'"), 0.01, "headline, Nov 2025 working days")
f("ic_share", "[Interchange Share]", q("select sum(r) filter (where o in ('SA01','SA07') or t in ('SA01','SA07'))*1.0/sum(r) from od where o like 'SA%' and t like 'SA%'"), 0.0001, "trips with an end at Bandar Utama or Glenmarie 2")
# line effect, from scratch
c.execute("""create table w as select o, sum(r) filter (where d between '2025-01-01' and '2025-06-28')/(select count(*) from cal where wk and d between '2025-01-01' and '2025-06-28') b0,
 sum(r) filter (where d between '2026-01-01' and '2026-06-28')/(select count(*) from cal where wk and d between '2026-01-01' and '2026-06-28') b1,
 sum(r) filter (where d between '2025-08-01' and '2025-11-30')/(select count(*) from cal where wk and d between '2025-08-01' and '2025-11-30') a0,
 sum(r) filter (where d between '2026-08-01' and '2026-11-30')/(select count(*) from cal where wk and d between '2026-08-01' and '2026-11-30') a1
 from od join cal using(d) where wk and o not like 'SA%' group by o""")
NEAR = "('KJ26','KJ25','KJ28','KG10','KG08','KJ24','KG07','KJ29','KJ23','KG12','KJ30','KJ22','KG06','KJ21','KJ31','KJ20','KG13','KJ32')"
IC = "('KG09','KJ27')"
e = lambda w_: c.execute(f"select sum(a0*b1/b0), sum(a1) from w where {w_}").fetchone()
xi, xn, xr = e(f"o in {IC}"), e(f"o in {NEAR}"), e(f"o not in {IC} and o not in {NEAR}")
dr = xr[1] / xr[0] - 1
gi, gn = xi[1] - xi[0] - xi[0] * dr, xn[1] - xn[0] - xn[0] * dr
f("ic_gain", "[Interchange Gain]", gi, 0.01, "Glenmarie and Bandar Utama against expected, less the change elsewhere"); f("near_change", "[Nearby Change]", gn, 0.01, "18 stations within 5 km, the same way")
f("moved_share", "[Moved Share]", -gn / gi, 0.0001, "nearby fall / interchange gain"); f("rest_gap", 'CALCULATE ( [Entries Gap %], dim_station[StationGroup] = "Rest of network" )', dr, 0.0001, "126 other stations")
f("route_top", 'CALCULATE ( [Route Trips per Day], dim_station[StationCode] = "KG20", dim_destination[StationCode] = "KG18" )', q("select sum(r)/30.0 from od where o='KG20' and t='KG18' and d between '2026-11-01' and '2026-11-30'"), 0.01, "TRX to Bukit Bintang, Nov 2026")
f("route_share_kgkg", 'CALCULATE ( [Share of Trips], dim_station[LineCode] = "KG", dim_destination[LineCode] = "KG" )', q("select sum(r) filter (where o like 'KG%' and t like 'KG%')*1.0/sum(r) from od where d between '2026-11-01' and '2026-11-30'"), 0.0001, "Kajang to Kajang share, Nov 2026")
f("routes_800", "COUNTROWS ( FILTER ( SUMMARIZE ( fact_route_month, dim_station[Station], dim_destination[Destination] ), [Route Trips per Day] >= 800 ) )", int(q("select count(*) from (select o,t,sum(r) s from od where d between '2026-11-01' and '2026-11-30' group by all having s/30.0>=800)")), 0, "routes listed on the Routes page")
json.dump({"about": "Facts recounted from the data.gov.my files with DuckDB SQL, independent of rail.py.", "anchor": str(q(f"select {A}")), "facts": F}, open(out, "w"), indent=1)
for x in F: print(x["id"], x["value"])
