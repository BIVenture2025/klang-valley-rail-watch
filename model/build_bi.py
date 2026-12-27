#!/usr/bin/env python3
"""build_bi.py - Klang Valley Rail Watch: Direct Lake semantic model (TMDL) and PBIR report, generated together.

    python build_bi.py <theme.json> <pbir_kit dir> <out dir> <workspace id> <lakehouse id>
    ... --snapshot <parquet dir>    the public copy: same measures and pages, data packed inside the model (import), dated, never refreshed
Writes <out>/RailWatch.SemanticModel, <out>/RailWatch.Report and RailWatch.pbip. CRLF on every .tmdl.
"""
import json
import os
import shutil
import sys
import uuid

theme_path, kit_dir, out_root, WS, LH = sys.argv[1:6]
SNAP = sys.argv[7] if len(sys.argv) > 7 and sys.argv[6] == "--snapshot" else None     # folder of parquet copies of the gold tables: the public copy
sys.path.insert(0, kit_dir)
import pbir_kit as K  # noqa: E402
from pbir_kit import (measure, column, by_measure, by_column, pos, textbox, kpi_card, table_ex, chart, slicer, matrix, xmatrix,  # noqa: E402
                      takeaway, mtext, rule, cat_filter, topn_filter, write_json, b, s, num, lng, color, SCHEMA)

NAME = "Klang Valley Rail Watch" if SNAP else "RailWatch"
THEME_FILE = os.path.basename(theme_path)
E = "_measures"
NS = uuid.UUID("46464646-4646-4646-8646-46464646464%s" % ("7" if SNAP else "6"))
lt = lambda *k: str(uuid.uuid5(NS, "|".join(k)))  # noqa: E731
INK, SEC, TER = "#16181D", "#4B5260", "#5F6672"
BLUE, ORANGE, GOLD, GREY = "#1F6FB5", "#D9480F", "#A87900", "#838993"
LINE_COLOURS = {"Ampang and Sri Petaling Lines": "#C2620A", "Kelana Jaya Line": "#C8102E", "Shah Alam Line": "#1F6FB5", "Kajang Line": "#047940",
                "Putrajaya Line": "#A87900", "KL Monorail": "#5E8C00"}
K.configure(INK=INK, SEC=SEC, TER=TER, CARD_BG="#FFFFFF", BORDER="#D9DCE1", PAGE_BG="#F4F5F7", HEAT_MAX=ORANGE,
            D1=BLUE, D2=GOLD, D3=INK, D4=GREY, D5=ORANGE, MILLIONS=set())

# ------------------------------------------------------------------------------------------------------------------------ model
D, I, F, S_ = "dateTime", "int64", "double", "string"
STATION = [("StationCode", S_, 0, None, "Station code used at the gates, for example KJ15."), ("StationName", S_, 0, None, "Station name."),
           ("Station", S_, 0, None, "Station name with its code. Interchanges have one entry per line."), ("LineCode", S_, 1, None, None),
           ("Line", S_, 0, None, "Line the station's gates belong to."), ("Latitude", F, 1, None, None), ("Longitude", F, 1, None, None),
           ("KmToShahAlamLine", F, 0, "0.0", "Straight-line distance to the nearest Shah Alam Line station, km."),
           ("NearestShahAlam", S_, 0, None, "Nearest Shah Alam Line station."),
           ("StationGroup", S_, 0, None, "Shah Alam Line, Interchange (within 0.5 km of it), Nearby (within 5 km) or Rest of network."), ("GroupOrder", I, 1, None, None)]
COLS = {   # table -> [(column, type, hidden, format, description)]
    "dim_station": STATION,
    "dim_destination": [("Destination" if c == "Station" else c, *r) for c, *r in STATION],
    "dim_line": [("LineCode", S_, 1, None, None), ("Line", S_, 0, None, "Rail line. The publisher counts the Ampang and Sri Petaling lines together."),
                 ("Mode", S_, 0, None, "LRT, MRT or Monorail."), ("LineColour", S_, 1, None, None), ("LineOrder", I, 1, None, None)],
    "dim_date": [("Date", D, 0, "d mmm yyyy", "Day."), ("Year", I, 0, "0", None), ("MonthNo", I, 1, None, None), ("MonthStart", D, 0, "mmm yyyy", "First day of the month."),
                 ("Weekday", S_, 0, None, "Mon to Sun."), ("WeekdayNo", I, 1, None, None), ("Holiday", S_, 0, None, "Public holiday in Kuala Lumpur or Selangor."),
                 ("Event", S_, 0, None, "Known event, entered by hand from news reports."), ("Note", S_, 0, None, "Event or public holiday on the day."),
                 ("DayType", S_, 0, None, "Working day, Saturday, Sunday or Public holiday."), ("DayTypeOrder", I, 1, None, None),
                 ("IsWorkingDay", I, 1, None, None), ("IsLatestDay", I, 1, None, None)],
    "fact_station_day": [("Date", D, 1, None, None), ("StationCode", S_, 1, None, None), ("Entries", I, 1, None, None), ("Exits", I, 1, None, None)],
    "fact_route_month": [("MonthStart", D, 1, None, None), ("FromCode", S_, 1, None, None), ("ToCode", S_, 1, None, None), ("Trips", I, 1, None, None)],
    "fact_line_day": [("Date", D, 1, None, None), ("LineCode", S_, 1, None, None), ("Trips", I, 1, None, None)],
    "fact_sa_flow": [("Date", D, 1, None, None), ("TripKind", S_, 0, None, "Where a Shah Alam Line trip starts or ends."), ("Trips", I, 1, None, None)],
    "fact_effect": [("StationCode", S_, 1, None, None), ("BeforeLY", F, 1, None, None), ("Before", F, 1, None, None), ("AfterLY", F, 1, None, None), ("After", F, 1, None, None),
                    ("Expected", F, 1, None, None), ("Extra", F, 1, None, None), ("PeriodStart", D, 1, None, None), ("PeriodEnd", D, 1, None, None)],
    "fact_forecast": [("Date", D, 1, None, None), ("StationCode", S_, 1, None, None), ("Forecast", F, 1, None, None), ("Low", F, 1, None, None), ("High", F, 1, None, None)],
    "fact_forecast_network": [("Date", D, 1, None, None), ("Forecast", F, 1, None, None), ("Low", F, 1, None, None), ("High", F, 1, None, None)],
    "fact_watch": [("Date", D, 1, None, None), ("StationCode", S_, 1, None, None), ("Actual", F, 1, None, None), ("Expected", F, 1, None, None), ("Gap", F, 1, None, None),
                   ("Score", F, 1, None, None), ("IsUnusual", I, 1, None, None), ("Direction", S_, 0, None, "Above expected, Below expected or As expected.")],
    "fact_backtest": [("Origin", D, 1, None, None), ("Date", D, 1, None, None), ("DayType", S_, 1, None, None), ("Actual", F, 1, None, None),
                      ("ModelError", F, 1, None, None), ("FloorError", F, 1, None, None)],
    "gold_load": [("FileName", S_, 0, None, "File from data.gov.my."), ("DataTo", S_, 0, None, "Last day in the file."), ("RowsRead", I, 0, "#,0", "Rows in the file."),
                  ("Trips", I, 0, "#,0", "Trips added up from every pair of stations."), ("PublisherTrips", I, 0, "#,0", "The publisher's own total in the same file."),
                  ("MissingDays", I, 0, "0", "Days with no data."), ("Duplicates", I, 0, "0", "Repeated rows."), ("Result", S_, 0, None, "Passed or Failed."),
                  ("LoadedAt", S_, 0, None, "Load time, Malaysia time."), ("Changed", I, 1, None, None)],
}
ENTITY = {"dim_destination": "dim_station"}      # one gold table, two roles
SOURCE = {("dim_destination", "Destination"): "Station"}
SETTINGS = [("AsOf", D), ("LineDataTo", D), ("OpenedOn", D), ("FaresFrom", D), ("DailyTarget", I), ("NearbyKm", F), ("HorizonDays", I), ("EffectFrom", D), ("EffectTo", D),
            ("UnusualPct", F), ("UnusualGap", I), ("BacktestWeeks", I), ("LastFullMonth", D), ("RangeCoverage", F), ("WindowDays", I), ("YearBackDays", I)]
TDESC = {"dim_station": "One row per station gate code (166), where a trip starts.", "dim_destination": "The same stations, where a trip ends.",
         "dim_line": "Six rail lines.", "dim_date": "Calendar 2023 to 2027 with public holidays of Kuala Lumpur and Selangor.",
         "fact_station_day": "Entries and exits per station and day, added up from the station-to-station file.", "fact_route_month": "Trips per pair of stations and month.",
         "fact_line_day": "The publisher's audited daily trips per line, released monthly.", "fact_sa_flow": "Shah Alam Line trips per day by where they start or end.",
         "fact_effect": "Working-day entries per station before and after the Shah Alam Line opened, with last year's level.",
         "fact_forecast": "Entries expected per station for the next 14 days, with a range.", "fact_forecast_network": "Trips expected across the network, with a range.",
         "fact_watch": "Last 28 days: actual entries against the forecast made up to a week earlier.", "fact_backtest": "Forecast test: 12 weekly starts, model against last week's same weekday.",
         "gold_load": "Data checks on each file at the last load."}
HIDDEN_TABLES = {"fact_backtest", "fact_forecast_network"}
RELS = [("dim_station", "LineCode", "dim_line", "LineCode"),
        ("fact_station_day", "Date", "dim_date", "Date"), ("fact_station_day", "StationCode", "dim_station", "StationCode"),
        ("fact_route_month", "MonthStart", "dim_date", "Date"), ("fact_route_month", "FromCode", "dim_station", "StationCode"),
        ("fact_route_month", "ToCode", "dim_destination", "StationCode"),
        ("fact_line_day", "Date", "dim_date", "Date"), ("fact_line_day", "LineCode", "dim_line", "LineCode"), ("fact_sa_flow", "Date", "dim_date", "Date"),
        ("fact_effect", "StationCode", "dim_station", "StationCode"),
        ("fact_forecast", "Date", "dim_date", "Date"), ("fact_forecast", "StationCode", "dim_station", "StationCode"), ("fact_forecast_network", "Date", "dim_date", "Date"),
        ("fact_watch", "Date", "dim_date", "Date"), ("fact_watch", "StationCode", "dim_station", "StationCode"), ("fact_backtest", "Date", "dim_date", "Date")]
REGIONS = []
SORTBY = {("dim_station", "StationGroup"): "GroupOrder", ("dim_destination", "StationGroup"): "GroupOrder", ("dim_line", "Line"): "LineOrder",
          ("dim_date", "Weekday"): "WeekdayNo", ("dim_date", "DayType"): "DayTypeOrder"}

FUNCTIONS = [  # (name, parameters, body, description); written to definition/functions.tmdl
    ("Local.StationsShown", "allText : STRING VAL",
     "VAR OneStation = SELECTEDVALUE ( dim_station[Station] )\nVAR OneLine = SELECTEDVALUE ( dim_line[Line] )\nVAR WholeLine = NOT ISFILTERED ( dim_station ) && NOT ISBLANK ( OneLine )\nVAR Result =\n"
     "    SWITCH (\n        TRUE (),\n        NOT ISCROSSFILTERED ( dim_station ), allText,\n        NOT ISBLANK ( OneStation ), OneStation,\n        WholeLine, OneLine,\n        COUNTROWS ( dim_station ) & \" stations\"\n    )\nRETURN Result",
     "Name of what the filters show: one station, one line, a number of stations, or the given text. @param allText text when nothing is chosen."),
    ("Local.Setting", "settingColumn : COLUMNREF", "MAXX ( ALL ( _measures ), settingColumn )", "One value from the settings row. @param settingColumn column of the settings table."),
    ("Local.OnLatestDay", "valueExpr : SCALAR EXPR",
     "VAR AsOfDate = Local.Setting ( _measures[AsOf] )\nVAR Result = CALCULATE ( valueExpr, REMOVEFILTERS ( dim_date ), dim_date[Date] = AsOfDate )\nRETURN Result",
     "A value on the last day in the data. @param valueExpr the value to read."),
    ("Local.DailyAverage", "daysBack : INT64",
     "VAR LastDay = Local.Setting ( _measures[AsOf] ) - daysBack\nVAR WindowDays = Local.Setting ( _measures[WindowDays] )\n"
     "VAR WindowTrips =\n    CALCULATE (\n        SUM ( fact_station_day[Entries] ),\n        REMOVEFILTERS ( dim_date ),\n        dim_date[Date] > LastDay - WindowDays,\n        dim_date[Date] <= LastDay\n    )\n"
     "VAR Result = DIVIDE ( WindowTrips, WindowDays )\nRETURN Result",
     "Trips a day over the 28 days that end daysBack days before the last day in the data. @param daysBack 0 for the latest 28 days, 364 for the same weekdays a year earlier."),
    ("Local.WeekAverage", "daysBack : INT64",
     "VAR DayShown = MAX ( dim_date[Date] )\nVAR AsOfDate = Local.Setting ( _measures[AsOf] )\nVAR FirstDay = AsOfDate - Local.Setting ( _measures[YearBackDays] )\n"
     "VAR WeekTrips =\n    CALCULATE (\n        SUM ( fact_station_day[Entries] ),\n        REMOVEFILTERS ( dim_date ),\n        dim_date[Date] > DayShown - daysBack - 7,  -- allowed: seven days, in the name\n        dim_date[Date] <= DayShown - daysBack\n    )\n"
     "VAR Result = IF ( DayShown > FirstDay && DayShown <= AsOfDate, DIVIDE ( WeekTrips, 7 ) )  -- allowed: seven days, in the name\nRETURN Result",
     "Average trips a day over the seven days up to the day shown, for the last 52 weeks. @param daysBack 0 for the day itself, 364 for the same week a year earlier."),
    ("Local.LineMonth", "monthsBack : INT64",
     "VAR LatestMonth = EOMONTH ( Local.Setting ( _measures[LineDataTo] ), -1 ) + 1\nVAR MonthShown = EDATE ( LatestMonth, -monthsBack )\n"
     "VAR Result = CALCULATE ( [Line Trips per Working Day], REMOVEFILTERS ( dim_date ), dim_date[MonthStart] = MonthShown )\nRETURN Result",
     "Audited line trips a working day in the latest month of line data. @param monthsBack 0 for that month, 12 for the same month a year earlier."),
    ("Local.RouteMonth", "monthsBack : INT64",
     "VAR MonthShown = EDATE ( Local.Setting ( _measures[LastFullMonth] ), -monthsBack )\n"
     "VAR MonthTrips = CALCULATE ( SUM ( fact_route_month[Trips] ), REMOVEFILTERS ( dim_date ), dim_date[Date] = MonthShown )\n"
     "VAR Result = DIVIDE ( MonthTrips, DAY ( EOMONTH ( MonthShown, 0 ) ) )\nRETURN Result",
     "Trips a day between stations in the last full month. @param monthsBack 0 for that month, 12 for the same month a year earlier."),
    ("Local.InGroup", "valueExpr : SCALAR EXPR, groupName : STRING",
     "CALCULATE ( valueExpr, REMOVEFILTERS ( dim_station ), dim_station[StationGroup] = groupName )",
     "A value for one group of stations. @param valueExpr the value to read. @param groupName Interchange, Nearby or Rest of network."),
    ("Local.ForecastPick", "stationColumn : COLUMNREF, networkColumn : COLUMNREF",
     "IF ( ISCROSSFILTERED ( dim_station ), SUMX ( fact_forecast, stationColumn ), SUMX ( fact_forecast_network, networkColumn ) )",
     "The station forecast when a station or line is chosen, the network forecast otherwise. @param stationColumn column of fact_forecast. @param networkColumn column of fact_forecast_network."),
]
MEASURES = [  # (name, dax, format, folder, description)
    ("As Of", "Local.Setting ( _measures[AsOf] )", "d mmm yyyy", "Core", "Last day in the station-to-station data."),
    ("Trips", "SUM ( fact_station_day[Entries] )", "#,0", "Core", "Trips between stations, counted at the station where they start. A traveller who changes to or from the Shah Alam Line passes the gates again and counts twice."),
    ("Trips Latest Day", "Local.OnLatestDay ( [Trips] )", "#,0", "Core", "Trips on the last day in the data."),
    ("Expected Latest Day", "Local.OnLatestDay ( SUM ( fact_watch[Expected] ) )", "#,0", "Core", "Trips the forecast expected for the last day, made up to a week earlier."),
    ("Against Forecast %", "DIVIDE ( [Trips Latest Day] - [Expected Latest Day], [Expected Latest Day] )", "+0.0%;-0.0%;0.0%", "Core", "Last day's trips against the forecast."),
    ("Daily Average", "Local.DailyAverage ( 0 )", "#,0", "Core", "Trips a day over the latest 28 days."),
    ("Daily Average Last Year", "VAR DaysBack = Local.Setting ( _measures[YearBackDays] )\nVAR Result = Local.DailyAverage ( DaysBack )\nRETURN Result", "#,0", "Core", "Trips a day over the same 28 weekdays a year earlier."),
    ("Change on Last Year %", "VAR LastYearAverage = [Daily Average Last Year]\nVAR Result = IF ( NOT ISBLANK ( LastYearAverage ), DIVIDE ( [Daily Average] - LastYearAverage, LastYearAverage ) )\nRETURN Result", "+0.0%;-0.0%;0.0%", "Core",
     "Daily average against the same 28 weekdays a year earlier; blank for stations that were not open."),
    ("Change on Last Year, Older Lines %", 'CALCULATE ( [Change on Last Year %], dim_station[StationGroup] <> "Shah Alam Line" )', "+0.0%;-0.0%;0.0%", "Core",
     "The same change for the five lines that ran in both years. The fairer growth figure: the new line's trips are left out."),
    ("7-Day Average", "Local.WeekAverage ( 0 )", "#,0", "Core", "Trips a day over the seven days up to the day shown, last 52 weeks."),
    ("7-Day Average a Year Earlier", "VAR DaysBack = Local.Setting ( _measures[YearBackDays] )\nVAR Result = Local.WeekAverage ( DaysBack )\nRETURN Result", "#,0", "Core", "The same week a year earlier."),
    ("Trips per Working Day", "VAR WorkingDays =\n    CALCULATE (\n        DISTINCTCOUNT ( fact_station_day[Date] ),\n        REMOVEFILTERS ( dim_station ),\n        dim_date[IsWorkingDay] = 1\n    )\nVAR Result = DIVIDE ( CALCULATE ( [Trips], dim_date[IsWorkingDay] = 1 ), WorkingDays )\nRETURN Result",
     "#,0", "Core", "Average trips on a working day in the period shown."),
    ("Weekday Average", "VAR LastDay = Local.Setting ( _measures[AsOf] )\nVAR WindowDays = Local.Setting ( _measures[WindowDays] )\nVAR Result =\n    CALCULATE (\n        DIVIDE ( [Trips], CALCULATE ( DISTINCTCOUNT ( fact_station_day[Date] ), REMOVEFILTERS ( dim_station ) ) ),\n        VALUES ( dim_date[Weekday] ),  -- a filter on the date key clears the calendar, so the weekday is put back\n        dim_date[Date] > LastDay - WindowDays,\n        dim_date[Date] <= LastDay\n    )\nRETURN Result",
     "#,0", "Core", "Average trips by day of the week over the latest 28 days."),
    ("Longitude", "AVERAGE ( dim_station[Longitude] )", "0.000", "Map", "Station longitude, for the map."),
    ("Latitude", "AVERAGE ( dim_station[Latitude] )", "0.000", "Map", "Station latitude, for the map."),
    ("Line Trips", "SUM ( fact_line_day[Trips] )", "#,0", "Lines", "The publisher's audited trips by line. A trip over two lines counts on both."),
    ("Line Trips per Working Day", "DIVIDE (\n    CALCULATE ( [Line Trips], dim_date[IsWorkingDay] = 1 ),\n    CALCULATE ( DISTINCTCOUNT ( fact_line_day[Date] ), dim_date[IsWorkingDay] = 1 )\n)", "#,0", "Lines", "Average audited trips on a working day."),
    ("Line Trips Latest Month", "Local.LineMonth ( 0 )", "#,0", "Lines", "Audited trips a working day in the latest month of line data."),
    ("Line Trips a Year Earlier", "Local.LineMonth ( 12 )  -- allowed: twelve months, in the name", "#,0", "Lines", "Audited trips a working day in the same month a year earlier."),
    ("Shah Alam Line Trips", 'CALCULATE ( [Line Trips], dim_line[LineCode] = "SA" )', "#,0", "Shah Alam Line", "Audited Shah Alam Line trips."),
    ("First-Year Estimate", "IF ( NOT ISBLANK ( [Shah Alam Line Trips] ), Local.Setting ( _measures[DailyTarget] ) )", "#,0", "Shah Alam Line", "Prasarana's estimate of daily riders in the first year, as reported at the opening."),
    ("Shah Alam Line Daily Average", 'VAR FirstPaidDay = Local.Setting ( _measures[FaresFrom] )\nVAR Result =\n    CALCULATE (\n        AVERAGE ( fact_line_day[Trips] ),\n        dim_line[LineCode] = "SA",\n        dim_date[Date] >= FirstPaidDay\n    )\nRETURN Result',
     "#,0", "Shah Alam Line", "Audited trips a day since fares began, every day of the week."),
    ("Shah Alam Line Free Period Average", 'VAR FirstDay = Local.Setting ( _measures[OpenedOn] )\nVAR FirstPaidDay = Local.Setting ( _measures[FaresFrom] )\nVAR Result =\n    CALCULATE (\n        AVERAGE ( fact_line_day[Trips] ),\n        dim_line[LineCode] = "SA",\n        dim_date[Date] >= FirstDay,\n        dim_date[Date] < FirstPaidDay\n    )\nRETURN Result',
     "#,0", "Shah Alam Line", "Audited trips a day while travel on the line was free."),
    ("Share of Estimate", "DIVIDE ( [Shah Alam Line Daily Average], Local.Setting ( _measures[DailyTarget] ) )", "0%", "Shah Alam Line", "Daily average since fares began against the first-year estimate."),
    ("Shah Alam Trips by Kind", "SUM ( fact_sa_flow[Trips] )", "#,0", "Shah Alam Line", "Shah Alam Line trips in the station-to-station file, from the first paid day."),
    ("Interchange Share", 'DIVIDE (\n    CALCULATE ( [Shah Alam Trips by Kind], fact_sa_flow[TripKind] = "Uses an interchange" ),\n    CALCULATE ( [Shah Alam Trips by Kind], REMOVEFILTERS ( fact_sa_flow[TripKind] ) )\n)', "0%", "Shah Alam Line", "Share of Shah Alam Line trips that start or end at Bandar Utama or Glenmarie 2."),
    ("Entries Expected", "SUM ( fact_effect[Expected] )", "#,0", "Shah Alam Line", "Working-day entries expected with no new line: last year's level at the growth seen from January to June."),
    ("Entries Now", "CALCULATE ( SUM ( fact_effect[After] ), NOT ISBLANK ( fact_effect[Expected] ) )", "#,0", "Shah Alam Line", "Working-day entries since fares began, up to the last full month."),
    ("Entries Gap", "SUM ( fact_effect[Extra] )", "+#,0;-#,0;0", "Shah Alam Line", "Working-day entries now against expected."),
    ("Entries Gap %", "DIVIDE ( [Entries Gap], [Entries Expected] )", "+0.0%;-0.0%;0.0%", "Shah Alam Line", "Working-day entries now against expected, in percent."),
    ("Line Effect", 'VAR NetworkDrift = Local.InGroup ( [Entries Gap %], "Rest of network" )\nVAR Result = [Entries Gap] - [Entries Expected] * NetworkDrift\nRETURN Result', "+#,0;-#,0;0", "Shah Alam Line",
     "Entries gap after taking out the change seen at stations far from the line. A comparison, not proof of cause."),
    ("Interchange Gain", 'Local.InGroup ( [Line Effect], "Interchange" )', "+#,0;-#,0;0", "Shah Alam Line", "Line effect at the two linked stations on the older lines, Glenmarie and Bandar Utama."),
    ("Nearby Change", 'Local.InGroup ( [Line Effect], "Nearby" )', "+#,0;-#,0;0", "Shah Alam Line", "Line effect at the older stations within 5 km of the new line, interchanges left out."),
    ("Moved Share", "DIVIDE ( -[Nearby Change], [Interchange Gain] )", "0%", "Shah Alam Line", "Fall at nearby stations as a share of the gain at the interchanges."),
    ("Route Trips per Day", "Local.RouteMonth ( 0 )", "#,0", "Routes", "Trips a day between the two stations in the last full month."),
    ("Route Listed", "VAR FromAll = COUNTROWS ( ALLSELECTED ( dim_station[Station] ) ) = COUNTROWS ( ALL ( dim_station[Station] ) )\nVAR ToAll = COUNTROWS ( ALLSELECTED ( dim_destination[Destination] ) ) = COUNTROWS ( ALL ( dim_destination[Destination] ) )\nVAR LeastTrips = IF ( FromAll && ToAll, 800, 0 )\nVAR RouteTrips = [Route Trips per Day]\nVAR Result = IF ( RouteTrips > 0 && RouteTrips >= LeastTrips, 1 )\nRETURN Result", "0", "Routes", "1 when the routes table lists the route: at least 800 trips a day, or any route once a start or end station is chosen."),
    ("Route Trips a Year Earlier", "Local.RouteMonth ( 12 )  -- allowed: twelve months, in the name", "#,0", "Routes", "Trips a day in the same month a year earlier."),
    ("Route Change %", "VAR YearEarlier = [Route Trips a Year Earlier]\nVAR Result = IF ( NOT ISBLANK ( YearEarlier ), DIVIDE ( [Route Trips per Day] - YearEarlier, YearEarlier ) )\nRETURN Result", "+0.0%;-0.0%;0.0%", "Routes", "Trips a day against the same month a year earlier."),
    ("Share of Trips", "DIVIDE (\n    [Route Trips per Day],\n    CALCULATE ( [Route Trips per Day], REMOVEFILTERS ( dim_station ), REMOVEFILTERS ( dim_destination ) )\n)", "0.0%", "Routes", "Share of all trips in the last full month."),
    ("Forecast", "Local.ForecastPick ( fact_forecast[Forecast], fact_forecast_network[Forecast] )", "#,0", "Forecast", "Trips expected for the next 14 days."),
    ("Forecast Low", "IF (\n    HASONEVALUE ( dim_station[StationCode] ) || NOT ISCROSSFILTERED ( dim_station ),\n    Local.ForecastPick ( fact_forecast[Low], fact_forecast_network[Low] )\n)", "#,0", "Forecast", "Low end of the range, for one station or the whole network."),
    ("Forecast High", "IF (\n    HASONEVALUE ( dim_station[StationCode] ) || NOT ISCROSSFILTERED ( dim_station ),\n    Local.ForecastPick ( fact_forecast[High], fact_forecast_network[High] )\n)", "#,0", "Forecast", "High end of the range, for one station or the whole network."),
    ("Actual Last 28 Days", "VAR DayShown = MAX ( dim_date[Date] )\nVAR AsOfDate = Local.Setting ( _measures[AsOf] )\nVAR FirstDay = AsOfDate - Local.Setting ( _measures[WindowDays] )\nVAR Result = IF ( DayShown > FirstDay && DayShown <= AsOfDate, [Trips] )\nRETURN Result", "#,0", "Forecast", "Trips on each of the latest 28 days, shown beside the forecast."),
    ("Forecast Error", "DIVIDE ( SUM ( fact_backtest[ModelError] ), SUM ( fact_backtest[Actual] ) )", "0.0%", "Forecast", "Average miss per station and day in the test, as a share of actual entries."),
    ("Last Week Error", "DIVIDE ( SUM ( fact_backtest[FloorError] ), SUM ( fact_backtest[Actual] ) )", "0.0%", "Forecast", "The same miss when last week's same weekday is used as the forecast."),
    ("Range Held", "Local.Setting ( _measures[RangeCoverage] )", "0%", "Forecast", "Share of station days that fell inside the forecast range in the test."),
    ("Station Entries", "SUM ( fact_watch[Actual] )", "#,0", "Unusual days", "Entries on the day."),
    ("Station Expected", "SUM ( fact_watch[Expected] )", "#,0", "Unusual days", "Entries the forecast expected for the day."),
    ("Station Gap", "SUM ( fact_watch[Gap] )", "+#,0;-#,0;0", "Unusual days", "Entries against the forecast."),
    ("Unusual Station Days", "COALESCE ( SUM ( fact_watch[IsUnusual] ), 0 )", "#,0", "Unusual days", "Station days far from the forecast: at least 4 times the station's usual miss, 20% and 500 entries."),
    ("Unusual Stations Latest Day", "Local.OnLatestDay ( [Unusual Station Days] )", "#,0", "Unusual days", "Stations far from the forecast on the last day in the data."),
]
TEXT = {}


def fn_block():
    """definition/functions.tmdl in the shape the modeling MCP writes."""
    out_f = []
    for n_, params, body, desc in FUNCTIONS:
        out_f += ["/// " + desc, "function '%s' =" % n_, "\t\t( %s ) =>" % params] + ["\t\t\t" + ln for ln in body.split("\n")] + ["\tlineageTag: %s" % lt("f", n_), ""]
    return "\n".join(out_f) + "\n"


def q(t):
    return '"' + t.replace('"', '""') + '"'


def tm(name, dax):
    TEXT[name] = dax
    return name


def pct(mname, fmt="0.0%"):
    return 'FORMAT ( [%s], "%s" )' % (mname, fmt)


def n0(mname):
    return 'FORMAT ( [%s], "#,0" )' % mname


ASOF = 'FORMAT ( [As Of], "d mmm yyyy" )'
CREDIT = '"Source: data.gov.my (Prasarana), CC BY 4.0. Independent analysis, not affiliated with Prasarana, Rapid KL or the Government of Malaysia. Trips to " & ' + ASOF + ' & "%s"' % (". This copy is a snapshot and does not update." if SNAP else ".")


def per(mname, word_up="above", word_down="below"):
    """'3.1% above' or '3.1% below' for a signed percentage measure."""
    return 'FORMAT ( ABS ( [%s] ), "0.0%%" ) & IF ( [%s] < 0, " %s", " %s" )' % (mname, mname, word_down, word_up)


# ------------------------------------------------------------------------------------------------------------------------ report
def m(name, display=None):
    return measure(E, name, display)


def P(x, y, w, h, z=0, tab=0):
    return pos(x, y, w, h, z, tab)


Z = iter(range(10, 100000))


def nz():
    n = next(Z)
    return n, n


def bind(v, page, title, subtitle=None):
    vco = v["visual"].setdefault("visualContainerObjects", {})
    for key, txt, tag in (("title", title, "VT"), ("subTitle", subtitle, "VS")):
        if txt is None:
            vco.pop(key, None)
            continue
        text = mtext(E, tm(f"{tag} {page} {v['name']}", txt[1:])) if txt.startswith("=") else s(txt)   # "=" marks DAX; fixed text is typed
        size, colr, bold = (11, INK, True) if key == "title" else (9, SEC, False)
        vco[key] = [{"properties": {"show": b(True), "text": text, "fontSize": num(size), "bold": b(bold),
                                    "fontColor": color(colr), "titleWrap": b(True)}}]
    return v


def card(name, x, y, w, h, measures, alt):
    return kpi_card(name, P(x, y, w, h, *nz()), [(E, mm) for mm in measures], alt, accent=BLUE)


def ch(name, vtype, x, y, w, h, cat, ys, page, title, subtitle, alt, **kw):
    return bind(chart(name, vtype, P(x, y, w, h, *nz()), cat, ys, "t", "s", alt, **kw), page, title, subtitle)


def tbl(name, x, y, w, h, cols, page, title, subtitle, alt, sort=None, filters=None):
    return bind(table_ex(name, P(x, y, w, h, *nz()), cols, "t", "s", alt, sort=sort, filters=filters), page, title, subtitle)


def mx(name, x, y, w, h, rows, values, page, title, subtitle, alt, sort=None, filters=None):
    v = matrix(name, P(x, y, w, h, *nz()), rows, values, "t", "s", alt, sort=sort, filters=filters)
    v["visual"]["visualType"] = "pivotTable"
    for obj in ("columnHeaders", "rowHeaders"):
        v["visual"]["objects"][obj][0]["properties"].pop("outline", None)
    for g in v["visual"]["objects"].get("general", []):         # pivotTable 'general' has no textSize
        g.get("properties", {}).pop("textSize", None)
    for obj in ("columnHeaders", "rowHeaders", "values", "total"):  # same text size as the tables
        v["visual"]["objects"].setdefault(obj, [{"properties": {}}])[0].setdefault("properties", {})["fontSize"] = num(10)
    return bind(v, page, title, subtitle)


def int_filter(fname, entity, prop, value):
    f = cat_filter(fname, entity, prop, [])
    f["filter"]["Where"][0]["Condition"]["In"]["Values"] = [[{"Literal": {"Value": "%dL" % value}}]]
    return f


def drop(name, x, w, entity, prop, label, alt, single=False, y=10):
    v = slicer(name, P(x, y, w, 58, 900, 900), entity, prop, alt)
    v["visual"]["objects"]["header"] = [{"properties": {"show": b(True), "text": s(label), "textSize": num(9), "fontColor": color(SEC)}}]
    v["visual"]["visualContainerObjects"]["visualHeader"] = [{"properties": {"show": b(False)}}]      # its hover buttons cover the page buttons below
    if single:
        v["visual"]["objects"]["selection"] = [{"properties": {"singleSelect": b(True)}}]
    return v


def header(page, title_dax, sub, slicers=(), w=1232):
    """Page headline and subtitle. '=' marks a DAX subtitle; other text is typed in the visual."""
    v = [takeaway("page_title", P(24, 8, w, 34, 1, 1), E, tm(f"PT {page}", title_dax) if title_dax else None, size=15, colr=INK, bold=True, alt="Page headline, computed from the data."),
         takeaway("page_subtitle", P(24, 40, w, 28, 2, 2), E, tm(f"PS {page}", sub[1:]) if sub.startswith("=") else None, size=10, colr=SEC, alt="What the page covers."),
         rule("divider_top", P(24, 74, 1232, 2, 3, 999)), K.nav("pill_nav", P(24, 80, 1232, 30, *nz()))]
    if not sub.startswith("="):
        v[1]["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"] = s(sub)
    return v + list(slicers)


def footer():
    return [takeaway("disclaimer", P(24, 688, 1232, 28, 1010, 998), E, "Text Source", size=8, colr=TER, alt="Data source, licence and disclaimer.")]


tm("Text Source", CREDIT)
PAGES = [("P1", "Network today"), ("P2", "Shah Alam Line"), ("P3", "Stations"), ("P4", "Routes"), ("P5", "Forecast"), ("P6", "Guide")]
Y0 = 118


def lines(v, spec, smooth=False):
    """spec: [(measure name, colour, width, style)] for a multi-measure line chart."""
    v["visual"]["objects"]["dataPoint"] = [{"properties": {"fill": color(c)}, "selector": {"metadata": f"{E}.{n}"}} for n, c, _, _ in spec]
    v["visual"]["objects"]["lineStyles"] = [{"properties": {"strokeWidth": lng(2), "lineChartType": s("smooth" if smooth else "linear")}}] + [
        {"properties": {"strokeWidth": lng(w), "lineStyle": s(st)}, "selector": {"metadata": f"{E}.{n}"}} for n, _, w, st in spec]
    return v


def fill(v, weights):
    """Fixed column widths so a table fills its card. weights: one per column, in order."""
    cols = v["visual"]["query"]["queryState"]["Values"]["projections"]
    room = v["position"]["width"] - 34
    v["visual"]["objects"]["columnHeaders"][0]["properties"]["autoSizeColumnWidth"] = b(False)
    v["visual"]["objects"]["columnWidth"] = [{"properties": {"value": num(round(room * w / sum(weights), 1))}, "selector": {"metadata": c["queryRef"]}} for c, w in zip(cols, weights, strict=True)]
    return v


def by_line_colour(v, entity):
    v["visual"]["objects"]["dataPoint"] = [
        {"properties": {"fill": color(c)}, "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
         "Left": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": "Line"}}, "Right": {"Literal": {"Value": "'%s'" % l}}}}}]}} for l, c in LINE_COLOURS.items()]
    return v


def value_filter(fname, mname, kind, value):
    """Keep rows where a measure compares with a value (kind 1 greater than, 2 at least)."""
    e = {"Measure": {"Expression": {"SourceRef": {"Entity": E}}, "Property": mname}}
    w = {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": mname}}
    return {"name": fname, "field": e, "type": "Advanced", "filter": {"Version": 2, "From": [{"Name": "m", "Entity": E, "Type": 0}],
            "Where": [{"Condition": {"Comparison": {"ComparisonKind": kind, "Left": w, "Right": {"Literal": {"Value": value}}}}}]}}


def p1():
    pg = "P1"
    note = 'VAR DayNote = Local.OnLatestDay ( SELECTEDVALUE ( dim_date[Note] ) )\nVAR DayText = FORMAT ( [As Of], "dddd d mmmm" ) & IF ( NOT ISBLANK ( DayNote ), " (" & DayNote & ")" )\n'
    v = header(pg, note + 'VAR Result = DayText & ": " & ' + n0("Trips Latest Day") + ' & " trips, " & ' + per("Against Forecast %") + ' & " forecast"\nRETURN Result',
               '="The latest 28 days averaged " & ' + n0("Daily Average") + ' & " trips a day, " & ' + per("Change on Last Year %") + ' & " the same weekdays a year earlier; " & ' + per("Change on Last Year, Older Lines %") + ' & " without the new Shah Alam Line."')
    v.append(card("kpi_p1", 24, Y0, 1232, 92, ["Trips Latest Day", "Against Forecast %", "Daily Average", "Change on Last Year, Older Lines %", "Unusual Stations Latest Day"],
                  "Trips on the last day, against the forecast, average of the latest 28 days, change on last year, and stations far from the forecast."))
    v.append(lines(ch("trend", "lineChart", 24, Y0 + 104, 760, 232, column("dim_date", "Date"), [m("7-Day Average", "Latest 52 weeks"), m("7-Day Average a Year Earlier", "A year earlier")], pg,
                      "Trips a day, 7-day average", "Station-to-station trips. Shah Alam Line trips join on 1 August 2026, the first paid day.", "Line chart of the seven-day average of trips for the latest year and the year before.",
                      labels=False, value_axis=True, legend=True, sort=by_column("dim_date", "Date")),
                   [("7-Day Average", BLUE, 2, "solid"), ("7-Day Average a Year Earlier", GREY, 2, "solid")]))
    v.append(ch("by_line", "clusteredBarChart", 796, Y0 + 104, 460, 458, column("dim_line", "Line"), [m("Line Trips Latest Month", "Latest month"), m("Line Trips a Year Earlier", "A year earlier")], pg,
                '="Trips a working day by line, " & FORMAT ( Local.Setting ( _measures[LineDataTo] ), "mmmm yyyy" )', "Audited line totals, released monthly. A trip over two lines counts on both.",
                "Bar chart of audited trips a working day by line, latest month and a year earlier.", colors=[BLUE, "#B9BEC6"], legend=True, margin=45, sort=by_measure(E, "Line Trips Latest Month")))
    v.append(fill(tbl("top", 24, Y0 + 348, 760, 214, [column("dim_station", "Station"), column("dim_station", "Line"), m("Daily Average", "Entries a day"), m("Change on Last Year %", "On last year"), m("Trips Latest Day", "Last day")], pg,
                 "Busiest stations", "Latest 28 days", "Table of the busiest stations with entries a day, change on last year and entries on the last day.",
                 sort=by_measure(E, "Daily Average"), filters=[topn_filter("fTopStations", "dim_station", "Station", E, "Daily Average", 5)]), [30, 28, 14, 14, 14]))
    return v + footer()


def p2():
    pg = "P2"
    v = header(pg, '"The Shah Alam Line carries " & ' + n0("Shah Alam Line Daily Average") + ' & " trips a day, " & FORMAT ( [Share of Estimate], "0%" ) & " of the first-year estimate"',
               '="The two linked stations gained " & FORMAT ( [Interchange Gain], "#,0" ) & " entries a working day. Nearby stations fell " & FORMAT ( -[Nearby Change], "#,0" ) & " below expected, " & FORMAT ( [Moved Share], "0%" ) & " of that gain. A comparison, not proof of cause."')
    v.append(lines(ch("sa_trend", "lineChart", 24, Y0, 760, 250, column("dim_date", "Date"), [m("Shah Alam Line Trips", "Trips"), m("First-Year Estimate", "First-year estimate")], pg,
                      "Trips a day since opening on 29 June 2026", '="Free until 31 July: " & ' + n0("Shah Alam Line Free Period Average") + ' & " a day. Since fares began: " & ' + n0("Shah Alam Line Daily Average") + ' & ". Audited data to " & FORMAT ( Local.Setting ( _measures[LineDataTo] ), "d mmm yyyy" ) & "."',
                      "Line chart of daily Shah Alam Line trips since opening with the first-year estimate.", labels=False, value_axis=True, legend=True, sort=by_column("dim_date", "Date"),
                      filters=[value_filter("fSaDays", "Shah Alam Line Trips", 1, "0D")]),
                   [("Shah Alam Line Trips", BLUE, 2, "solid"), ("First-Year Estimate", ORANGE, 2, "dashed")]))
    v.append(ch("groups", "clusteredBarChart", 796, Y0, 460, 250, column("dim_station", "StationGroup", "Station group"), [m("Entries Gap %", "Against expected")], pg,
                "Older stations: working-day entries against expected", '="Fares period to " & FORMAT ( Local.Setting ( _measures[EffectTo] ), "d mmm yyyy" ) & ". Expected = last year at the growth seen from January to June."',
                "Bar chart of working-day entries against expected for interchanges, nearby stations and the rest of the network.", colors=[BLUE], sort=by_column("dim_station", "StationGroup"),
                filters=[cat_filter("fOldGroups", "dim_station", "StationGroup", ["Interchange", "Nearby", "Rest of network"])]))
    v.append(fill(tbl("near", 24, Y0 + 262, 760, 300, [column("dim_station", "Station"), column("dim_station", "KmToShahAlamLine", "Km away"), m("Entries Expected", "Expected"), m("Entries Now", "Now"),
                                                  m("Entries Gap %", "Gap"), m("Line Effect", "Linked to the line")], pg,
                 "Stations within 5 km, entries a working day", "Linked to the line = the gap after taking out the change at stations further away", "Table of stations near the Shah Alam Line with expected and actual entries.",
                 sort=by_measure(E, "Line Effect", desc=False), filters=[cat_filter("fNear", "dim_station", "StationGroup", ["Interchange", "Nearby"])]), [32, 11, 13, 13, 13, 18]))
    v.append(ch("kinds", "clusteredBarChart", 796, Y0 + 262, 460, 140, column("fact_sa_flow", "TripKind", "Trip"), [m("Shah Alam Trips by Kind", "Trips")], pg,
                '=FORMAT ( [Interchange Share], "0%" ) & " of Shah Alam Line trips use an interchange station"', "Trips that start or end at Bandar Utama or Glenmarie 2, since 1 August 2026", "Bar chart of Shah Alam Line trips by where they start or end.",
                colors=[GOLD], margin=45, sort=by_measure(E, "Shah Alam Trips by Kind"), filters=[cat_filter("fKinds", "fact_sa_flow", "TripKind", ["Uses an interchange", "Within the line"])]))
    v.append(textbox("why", P(796, Y0 + 414, 460, 148, *nz()), [
        ("Read this before adding up trips", 11, INK, True, False),
        ("The new line has its own gates. The file holds almost no trip between it and another line, so a traveller who changes at Glenmarie or Bandar Utama is counted twice: once on each side.", 10, SEC, False, False),
        ("The comparison shows where entries rose and fell after opening. Other changes in the same months can play a part.", 10, SEC, False, False)], panel=True, accent="#D9DCE1"))
    return v + footer()


def p3():
    pg = "P3"
    v = header(pg, 'VAR Result = Local.StationsShown ( "All stations" ) & ": " & ' + n0("Daily Average") + ' & " entries a day" & IF ( NOT ISBLANK ( [Change on Last Year %] ), ", " & ' + per("Change on Last Year %") + ' & " a year earlier" )\nRETURN Result',
               '="Latest 28 days. " & IF ( NOT ISCROSSFILTERED ( dim_station ), "Without the new Shah Alam Line: " & FORMAT ( [Change on Last Year, Older Lines %], "+0.0%;-0.0%" ) & ". " ) & "Pick a line or a station, or click a dot on the map."',
               [drop("slicer_line", 820, 200, "dim_line", "Line", "Line", "Line shown on the page. Empty means every line."),
                drop("slicer_station", 1030, 226, "dim_station", "Station", "Station", "Station shown on the page. Empty means every station.")], w=780)
    mp = bind(chart("map", "scatterChart", P(24, Y0, 700, 562, *nz()), column("dim_station", "Station"), [m("Latitude")], "t", "s",
                    "Map of the rail network drawn from station positions, coloured by line, with dots sized by entries a day.", series=column("dim_line", "Line"), legend=True, labels=False), pg,
              "The network, drawn from station positions", "Dot size = entries a day, latest 28 days")
    q = mp["visual"]["query"]["queryState"]
    q["X"] = {"projections": [m("Longitude")]}
    q["Size"] = {"projections": [m("Daily Average", "Entries a day")]}
    q["Tooltips"] = {"projections": [m("Change on Last Year %", "On last year")]}
    mp["visual"]["query"].pop("sortDefinition", None)
    o = mp["visual"]["objects"]
    o.pop("labels", None)
    o["categoryAxis"] = [{"properties": {"show": b(False), "gridlineShow": b(False), "showAxisTitle": b(False), "start": num(101.36), "end": num(101.84)}}]
    o["valueAxis"] = [{"properties": {"show": b(False), "gridlineShow": b(False), "showAxisTitle": b(False), "start": num(2.90), "end": num(3.26)}}]
    o["bubbles"] = [{"properties": {"bubbleSize": lng(-18), "markerRangeType": s("auto")}}]
    o["categoryLabels"] = [{"properties": {"show": b(False)}}]
    v.append(by_line_colour(mp, "dim_line"))
    v.append(ch("months", "lineChart", 736, Y0, 520, 186, column("dim_date", "MonthStart", "Month"), [m("Trips per Working Day", "Entries")], pg,
                "Entries a working day, by month", "Public holidays left out", "Line chart of entries a working day by month.", labels=False, value_axis=True, colors=[BLUE], sort=by_column("dim_date", "MonthStart")))
    v.append(ch("weekdays", "columnChart", 736, Y0 + 198, 520, 150, column("dim_date", "Weekday"), [m("Weekday Average", "Entries")], pg,
                "Entries by day of the week", "Latest 28 days", "Column chart of average entries by weekday.", colors=[BLUE], sort=by_column("dim_date", "Weekday")))
    v.append(fill(tbl("movers", 736, Y0 + 360, 520, 202, [column("dim_station", "Station"), m("Daily Average", "Entries a day"), m("Daily Average Last Year", "A year earlier"), m("Change on Last Year %", "Change")], pg,
                 "Biggest rises on last year", "Latest 28 days, stations open in both years", "Table of the stations with the largest rise on last year.", sort=by_measure(E, "Change on Last Year %"),
                 filters=[topn_filter("fRises", "dim_station", "Station", E, "Change on Last Year %", 5)]), [38, 20, 22, 20]))
    return v + footer()


def p4():
    pg = "P4"
    top = 'VAR TopRoute = TOPN ( 1, SUMMARIZE ( fact_route_month, dim_station[Station], dim_destination[Destination] ), [Route Trips per Day] )\n'
    v = header(pg, top + 'VAR Result = "Busiest route: " & MAXX ( TopRoute, dim_station[Station] ) & " to " & MAXX ( TopRoute, dim_destination[Destination] ) & ", " & FORMAT ( MAXX ( TopRoute, [Route Trips per Day] ), "#,0" ) & " trips a day"\nRETURN Result',
               '="Trips a day between stations in " & FORMAT ( Local.Setting ( _measures[LastFullMonth] ), "mmmm yyyy" ) & ", the last full month."',
               [drop("slicer_from", 820, 213, "dim_station", "Station", "From", "Station where trips start. Empty means every station."),
                drop("slicer_to", 1043, 213, "dim_destination", "Destination", "To", "Station where trips end. Empty means every station.")], w=780)
    v.append(fill(tbl("routes", 24, Y0, 640, 562, [column("dim_station", "Station", "From"), column("dim_destination", "Destination", "To"), m("Route Trips per Day", "Trips a day"), m("Route Trips a Year Earlier", "A year earlier"), m("Route Change %", "Change")], pg,
                 "Busiest routes", "One direction each", "Table of the busiest routes with trips a day, a year earlier and the change.", sort=by_measure(E, "Route Trips per Day"),
                 filters=[value_filter("fRoutes", "Route Listed", 1, "0L")]), [30, 30, 13, 15, 12]))
    v.append(ch("dest", "clusteredBarChart", 676, Y0, 580, 286, column("dim_destination", "Destination", "To"), [m("Route Trips per Day", "Trips a day")], pg,
                "Where trips end", "Ten busiest destinations for the stations chosen", "Bar chart of the ten busiest destinations.", colors=[BLUE], margin=45, sort=by_measure(E, "Route Trips per Day"),
                filters=[topn_filter("fDest", "dim_destination", "Destination", E, "Route Trips per Day", 10)]))
    lm = xmatrix("lines", P(676, Y0 + 298, 580, 264, *nz()), [column("dim_line", "Line", "From line")], [column("dim_destination", "LineCode", "To")], [m("Share of Trips", "Share")], "t", "s", "Matrix of the share of trips from each line to each line.")
    for obj in ("columnHeaders", "rowHeaders", "values", "total"):
        lm["visual"]["objects"].setdefault(obj, [{"properties": {}}])[0].setdefault("properties", {})["fontSize"] = num(9)
    lm["visual"]["objects"]["values"].append({"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": {"Measure": {"Expression": {"SourceRef": {"Entity": E}}, "Property": "Share of Trips"}},
        "FillRule": {"linearGradient2": {"min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}}, "max": {"color": {"Literal": {"Value": "'#A9CBEA'"}}}}}}}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{E}.Share of Trips"}})
    v.append(bind(lm, pg, "Share of trips, from line to line", "AG Ampang and Sri Petaling, KG Kajang, KJ Kelana Jaya, MR Monorail, PYL Putrajaya, SA Shah Alam"))
    return v + footer()


def p5():
    pg = "P5"
    peak = 'VAR PeakDay = TOPN ( 1, FILTER ( VALUES ( dim_date[Date] ), NOT ISBLANK ( [Forecast] ) ), [Forecast] )\nVAR PeakDate = MAXX ( PeakDay, dim_date[Date] )\nVAR PeakTrips = MAXX ( PeakDay, [Forecast] )\n'
    v = header(pg, peak + 'VAR Result = "Busiest day ahead: " & FORMAT ( PeakDate, "dddd d mmmm" ) & ", about " & FORMAT ( MROUND ( PeakTrips, 10 ^ MAX ( 0, INT ( LOG10 ( PeakTrips ) ) - 2 ) ), "#,0" ) & " trips"\nRETURN Result',
               '="In tests the forecast missed by " & ' + pct("Forecast Error") + ' & " per station and day; last week\'s same weekday missed by " & ' + pct("Last Week Error") + ' & "."',
               [drop("slicer_station5", 1030, 226, "dim_station", "Station", "Station", "Station shown on the page. Empty means the whole network.")], w=990)
    v.append(lines(ch("fc", "lineChart", 24, Y0, 800, 270, column("dim_date", "Date"), [m("Actual Last 28 Days", "Actual"), m("Forecast"), m("Forecast Low", "Low"), m("Forecast High", "High")], pg,
                      '=Local.StationsShown ( "Whole network" ) & ": trips a day, latest 28 days and next " & Local.Setting ( _measures[HorizonDays] )', '="In tests " & FORMAT ( [Range Held], "0%" ) & " of station days fell between low and high"',
                      "Line chart of actual trips for the latest 28 days and the forecast with its low and high range.", labels=False, value_axis=True, legend=True, sort=by_column("dim_date", "Date")),
                   [("Actual Last 28 Days", BLUE, 2, "solid"), ("Forecast", ORANGE, 3, "solid"), ("Forecast Low", "#838993", 1, "dashed"), ("Forecast High", "#838993", 1, "dashed")]))
    v.append(ch("err", "clusteredBarChart", 836, Y0, 420, 270, column("dim_date", "DayType", "Day type"), [m("Forecast Error", "Forecast"), m("Last Week Error", "Last week's same weekday")], pg,
                "Average miss by type of day", '=Local.Setting ( _measures[BacktestWeeks] ) & " weekly tests, 14 days ahead. Lower is better."', "Bar chart of the forecast error by type of day beside last week's same weekday.",
                colors=[ORANGE, "#B9BEC6"], legend=True, sort=by_column("dim_date", "DayType")))
    v.append(fill(tbl("unusual", 24, Y0 + 282, 1232, 280, [column("dim_date", "Date"), column("dim_station", "Station"), column("dim_station", "Line"), m("Station Entries", "Entries"), m("Station Expected", "Expected"), m("Station Gap", "Gap"),
                                                      column("fact_watch", "Direction", "Reading"), column("dim_date", "Note", "On that day")], pg,
                 '="Unusual days: " & [Unusual Station Days] & IF ( [Unusual Station Days] = 1, " station day in the latest 28 days was far", " station days in the latest 28 were far" ) & " from the forecast"', "At least 4 times the station's usual miss, 20% and 500 entries. Known events are added by hand and may not be the cause.",
                 "Table of station days far from the forecast with entries, expected entries and any known event or holiday.", sort=by_measure(E, "Station Gap"),
                 filters=[value_filter("fUnusual", "Unusual Station Days", 1, "0L")]), [10, 20, 22, 9, 9, 9, 13, 20]))
    return v + footer()


GUIDE = [("How each number is made", 12, INK, True, False),
         ("Trips: from the station-to-station file, counted at the station where they start. The file is published daily, about a day behind, and counts trips, not people. "
          "The Shah Alam Line joins this file on 1 August 2026, the first paid day.", 10, SEC, False, False),
         ("Line totals: from the publisher's audited daily figures, released monthly. They are never added up from the station file, as the publisher advises. A trip over two lines counts on both.", 10, SEC, False, False),
         ("Shah Alam Line comparison: working-day entries from August against last year's level, moved by the growth each station showed from January to June. "
          "Linked to the line = the gap left after taking out the change at stations more than 5 km away. Interchanges are the older stations within 0.5 km: Glenmarie and Bandar Utama.", 10, SEC, False, False),
         ("Forecast: entries per station for 14 days, from the station's usual level for the weekday, public holidays, recent trend and last year. %s tested on 12 past fortnights." % ("The working version refits it each day; it was" if SNAP else "It is refitted each day and"), 10, SEC, False, False),
         ("Unusual day: entries at least 4 times the station's usual miss, 20% and 500 entries away from a forecast made up to a week earlier.", 10, SEC, False, False),
         ("What the data cannot say: why entries changed, how many people travelled, or where a traveller went after changing to the Shah Alam Line.", 10, SEC, False, False),
         ("First-year estimate: 67,000 riders a day, as Prasarana gave it at the opening in June 2026. Public holidays: Kuala Lumpur and Selangor.", 10, SEC, False, False)]


def p6():
    v = header("P6", None, "Where the data comes from, how each number is made, and whether the last load passed its checks")
    v[0]["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"] = s("Guide and data checks")
    v.append(textbox("guide_text", P(24, Y0, 1232, 340, *nz()), GUIDE, panel=True, accent="#D9DCE1"))
    v.append(fill(tbl("checks", 24, Y0 + 352, 1232, 210, [column("gold_load", "FileName", "File"), column("gold_load", "DataTo", "Data to"), column("gold_load", "RowsRead", "Rows"), column("gold_load", "Trips"),
                                                     column("gold_load", "PublisherTrips", "Publisher's total"), column("gold_load", "MissingDays", "Missing days"), column("gold_load", "Duplicates", "Repeated rows"),
                                                     column("gold_load", "Result", "Check"), column("gold_load", "LoadedAt", "Loaded")], "P6",
                 "Checks at the last load", "This copy was made after every file passed" if SNAP else "The report updates only when every file passes", "Table of data checks for each source file.", sort=by_column("gold_load", "FileName")), [18, 10, 11, 13, 15, 11, 12, 9, 14]))
    return v + footer()


BUILDERS = {"P1": p1, "P2": p2, "P3": p3, "P4": p4, "P5": p5, "P6": p6}


# ------------------------------------------------------------------------------------------------------------------------ writers
def crlf(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\r\n", "\n").replace("\n", "\r\n"))


def tq(name):
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def dax_block(dax, indent):
    lines = dax.split("\n")
    if len(lines) == 1:
        return " " + dax
    return "\n" + "\n".join(indent + ln for ln in lines)




MT = {"dateTime": "type date", "int64": "Int64.Type", "double": "type number", "string": "type text"}


def packed(entity, cols):
    """An import partition that carries its rows: the gold table's parquet copy as CSV, gzip, base64. cols: [(source column, type)]."""
    import base64
    import gzip
    import pandas as pd
    df = pd.read_parquet(os.path.join(SNAP, entity + ".parquet"))[[c for c, _ in cols]].copy()
    for c, t in cols:
        if t == D:
            df[c] = pd.to_datetime(df[c]).dt.strftime("%Y-%m-%d")
    raw = df.to_csv(index=False, lineterminator="\n").encode("utf-8")          # floats in full precision
    z = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()
    texts = ", ".join('"%s"' % c for c, t in cols if t == S_)
    lines = ["\tpartition %s = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet", "\t\t\t\t    Packed = Text.Combine({",
             ",\n".join('\t\t\t\t        "%s"' % z[i:i + 30000] for i in range(0, len(z), 30000)) + "}),",
             "\t\t\t\t    Source = Csv.Document(Binary.Decompress(Binary.FromText(Packed, BinaryEncoding.Base64), Compression.GZip), [Delimiter=\",\", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),",
             "\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
             "\t\t\t\t    Blanks = Table.ReplaceValue(Promoted, \"\", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),",
             "\t\t\t\t    Typed = Table.TransformColumnTypes(Blanks, {%s}, \"en-US\")" % ", ".join('{"%s", %s}' % (c, MT[t]) for c, t in cols),
             "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return lines, len(df)


def partition(table, entity, cols):
    if not SNAP:
        return ["\tpartition %s = entity" % tq(table), "\t\tmode: directLake", "\t\tsource", "\t\t\tentityName: %s" % entity, "\t\t\texpressionSource: 'DirectLake - LH_KVRail'", ""]
    lines, n = packed(entity, cols)
    print("[pack] %s: %d rows" % (table, n))
    return [lines[0] % tq(table)] + lines[1:]


def write_model(out):
    sm = os.path.join(out, NAME + ".SemanticModel")
    if os.path.isdir(sm):
        pass  # regenerate in place: nothing is deleted; every file below is rewritten
    d = os.path.join(sm, "definition")
    write_json(os.path.join(sm, ".platform"), {"$schema": SCHEMA["platform"], "metadata": {"type": "SemanticModel", "displayName": NAME},
               "config": {"version": "2.0", "logicalId": lt("model")}})
    write_json(os.path.join(sm, "definition.pbism"), {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                                       "version": "4.2", "settings": {"qnaEnabled": False}})
    crlf(os.path.join(d, "database.tmdl"), "database\n\tcompatibilityLevel: 1702\n\n")
    crlf(os.path.join(d, "cultures", "en-MY.tmdl"), "cultureInfo en-MY\n\n")
    if not SNAP:
        crlf(os.path.join(d, "expressions.tmdl"),
         "/// Direct Lake binding to LH_KVRail via OneLake (Lakehouse without schemas).\n"
         "expression 'DirectLake - LH_KVRail' =\n\t\tlet\n\t\t    Source = AzureStorage.DataLake(\"https://onelake.dfs.fabric.microsoft.com/%s/%s\", [HierarchicalNavigation=true])\n"
         "\t\tin\n\t\t    Source\n\n" % (WS, LH))
    crlf(os.path.join(d, "functions.tmdl"), fn_block())
    tables = list(COLS) + ["_measures"]
    for t, cols in COLS.items():
        out_t = ["/// %s" % TDESC[t], "table %s" % tq(t)]
        if t in HIDDEN_TABLES:
            out_t.append("\tisHidden")
        out_t += ["\tlineageTag: %s" % lt("t", t), ""]
        for cname, typ, hidden, fmt, desc in cols:
            if desc:
                out_t.append("\t/// %s" % desc)
            out_t.append("\tcolumn %s" % tq(cname))
            out_t.append("\t\tdataType: %s" % typ)
            if fmt:
                out_t.append("\t\tformatString: %s" % fmt)
            if hidden:
                out_t.append("\t\tisHidden")
            out_t += ["\t\tlineageTag: %s" % lt("c", t, cname), "\t\tsummarizeBy: none", "\t\tsourceColumn: %s" % SOURCE.get((t, cname), cname)]
            if (t, cname) in SORTBY:
                out_t.append("\t\tsortByColumn: %s" % tq(SORTBY[(t, cname)]))
            out_t.append("")
            if typ == D:
                out_t += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
            out_t += ["\t\tannotation SummarizationSetBy = Automatic", ""]
        out_t += partition(t, ENTITY.get(t, t), [(SOURCE.get((t, c[0]), c[0]), c[1]) for c in cols])
        crlf(os.path.join(d, "tables", t + ".tmdl"), "\n".join(out_t) + "\n")
    # measures table, hosted on the one-row gold_measures table
    ml = ["/// Home table for every measure.", "table _measures", "\tlineageTag: %s" % lt("t", "_measures"), ""]
    allm = [(n_, dx, f_, fo, de) for n_, dx, f_, fo, de in MEASURES] + [(k, v, None, "Report text", None) for k, v in sorted(TEXT.items())]
    for n_, dx, f_, fo, de in allm:
        if de:
            ml.append("\t/// %s" % de)
        ml.append("\tmeasure %s =%s" % (tq(n_), dax_block(dx, "\t\t\t")))
        if f_:
            ml.append("\t\tformatString: %s" % f_)
        if fo == "Report text":
            ml.append("\t\tisHidden")
        ml += ["\t\tdisplayFolder: %s" % fo, "\t\tlineageTag: %s" % lt("m", n_), ""]
    for cname, typ in SETTINGS:
        ml += ["\tcolumn %s" % cname, "\t\tdataType: %s" % typ, "\t\tisHidden", "\t\tlineageTag: %s" % lt("c", "_measures", cname), "\t\tsummarizeBy: none", "\t\tsourceColumn: %s" % cname, ""]
        if typ == D:
            ml += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
        ml += ["\t\tannotation SummarizationSetBy = Automatic", ""]
    ml += partition("_measures", "gold_settings", SETTINGS)
    crlf(os.path.join(d, "tables", "_measures.tmdl"), "\n".join(ml) + "\n")
    rl = []
    for ft, fc, tt, tc in RELS:
        rl += ["relationship r_%s_%s" % (ft, fc.lower()), "\tfromColumn: %s.%s" % (tq(ft), tq(fc)), "\ttoColumn: %s.%s" % (tq(tt), tq(tc)), ""]
    crlf(os.path.join(d, "relationships.tmdl"), "\n".join(rl) + "\n")
    roles = []
    mdl = ["model Model", "\tculture: en-MY", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-MY",
           "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "",
           'annotation PBI_ProTooling = ["DevMode"]', ""]
    mdl += ["ref table %s" % tq(t) for t in tables] + ["", "ref cultureInfo en-MY", ""] + ["ref role '%s'" % r for r in roles] + [""]
    crlf(os.path.join(d, "model.tmdl"), "\n".join(mdl) + "\n")
    return len(allm), len(RELS), len(tables)


def write_report(out, pages):
    rep = os.path.join(out, NAME + ".Report")
    if os.path.isdir(rep):
        pass  # regenerate in place (see write_model)
    write_json(os.path.join(out, NAME + ".pbip"), {"$schema": SCHEMA["pbip"], "version": "1.0", "artifacts": [{"report": {"path": NAME + ".Report"}}], "settings": {}})
    write_json(os.path.join(rep, ".platform"), {"$schema": SCHEMA["platform"], "metadata": {"type": "Report", "displayName": NAME},
               "config": {"version": "2.0", "logicalId": lt("report")}})
    write_json(os.path.join(rep, "definition.pbir"), {"$schema": SCHEMA["pbir"], "version": "4.0", "datasetReference": {"byPath": {"path": "../%s.SemanticModel" % NAME}}})
    write_json(os.path.join(rep, "definition", "version.json"), {"$schema": SCHEMA["version"], "version": "2.0.0"})
    write_json(os.path.join(rep, "definition", "report.json"), {
        "$schema": SCHEMA["report"],
        "themeCollection": {"customTheme": {"name": THEME_FILE, "reportVersionAtImport": {"visual": "2.11.0", "report": "3.3.0", "page": "2.1.0"},
                                            "type": "RegisteredResources"}},
        "objects": {"outspacePane": [{"properties": dict({"expanded": b(False)}, **({"visible": b(False)} if SNAP else {}))}]},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
    os.makedirs(os.path.join(rep, "StaticResources", "RegisteredResources"), exist_ok=True)
    th = open(theme_path, encoding="utf-8").read()             # full font lists, as Desktop writes them: a phone or a Mac has no Segoe UI and falls back to a serif font
    for face, web in (("Segoe UI Semibold", "wf_segoe-ui_semibold"), ("Segoe UI Bold", "wf_segoe-ui_bold"), ("Segoe UI", "wf_segoe-ui_normal")):
        th = th.replace('"%s"' % face, '"\'%s\', %s, helvetica, arial, sans-serif"' % (face, web))
    json.loads(th)
    open(os.path.join(rep, "StaticResources", "RegisteredResources", THEME_FILE), "w", encoding="utf-8").write(th)
    order, nvis = [], 0
    for pid, display, visuals in pages:
        order.append(pid)
        pdir = os.path.join(rep, "definition", "pages", pid)
        write_json(os.path.join(pdir, "page.json"), {"$schema": SCHEMA["page"], "name": pid, "displayName": display, "displayOption": "FitToPage",
                                                     "height": 720, "width": 1280,
                                                     "objects": {"background": [{"properties": {"color": color("#F4F5F7"), "transparency": num(0)}}]}})
        names = set()
        for vis in visuals:
            assert vis["name"] not in names, (pid, vis["name"])
            names.add(vis["name"])
            write_json(os.path.join(pdir, "visuals", vis["name"], "visual.json"), vis)
            nvis += 1
    write_json(os.path.join(rep, "definition", "pages", "pages.json"), {"$schema": SCHEMA["pages"], "pageOrder": order, "activePageName": order[0]})
    return len(order), nvis


if __name__ == "__main__":
    pages = [(pid, disp, BUILDERS[pid]()) for pid, disp in PAGES]
    nm, nr, nt = write_model(out_root)
    np_, nv = write_report(out_root, pages)
    print("[scan] model: %d tables, %d relationships, %d measures (%d text), %d functions; report: %d pages, %d visuals" % (nt, nr, nm, len(TEXT), len(FUNCTIONS), np_, nv))
    print("VERDICT BUILD_BI_OK")
