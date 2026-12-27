# Klang Valley Rail Watch: build record

Built on 26 December 2026. Real open data: data.gov.my, CC BY 4.0. Figures use trips to 25 December 2026.

## Parts
| Part | What it is | Check |
|---|---|---|
| Notebook | Fetches a file only when it changed, checks it, builds 14 tables and writes them to a lakehouse | Every table read back and counted. About 10 minutes a run |
| Pipeline | Runs the notebook daily at 05:20 Malaysia time, with two retries | First scheduled run on 27 December completed |
| Model | Direct Lake, 15 tables, 16 relationships, 70 measures, 9 DAX functions | 25 of 25 figures equal a separate SQL count |
| Report | 6 pages, 56 visuals | Microsoft's report validator: 0 errors. Every page looked at; every filter clicked in the service and compared with a count from the raw files |
| Public snapshot | The same model with the data packed inside | Same rows as the Fabric model in every table; for the routes table, trips by month, start and end station |

## Data checks
796,772,779 trips in four yearly files. Every station pair adds up to the publisher's own totals, no day is missing and no row is repeated.
As a test, one extra trip, one missing day and one repeated row were planted; each one stopped the load.

## Findings
- Latest 28 days: 677,558 trips a day, 12.7% above a year earlier; 7.7% without the Shah Alam Line.
- Shah Alam Line: 33,373 trips a day from the first paid day to 30 November (audited totals), 50% of the 67,000 first-year estimate; 63,751 a day while free.
- The two linked stations gained 8,855 entries a working day. The 18 nearby stations fell 4,230 below expected, 48% of that gain. A comparison, not proof of cause.
- 76% of trips within the line start or end at one of its two interchange stations.
- Forecast error 6.3% per station and day, against 8.9% for last week's same weekday; public holidays 13.6% against 29.9%.

## Defects found and fixed
1. The weekday chart showed one total for every day. A filter on the relationship's date key clears the whole calendar; the weekday is now put back in the measure.
2. The routes table did not load. Two role-playing tables both had a column named Station; the second is now Destination.
3. The largest concert crowd was not flagged, because the station's own match days made its usual spread very wide. The spread now has a ceiling.
4. The growth figure included the new line. The like-for-like figure now sits beside it.
5. One busiest-route title added two gates of the same station name together. It now uses the name with its code.
6. Labels were cut and tables did not fill their cards.
7. Found by clicking the filters: with one line chosen the headline still said "All stations". It now names the line, the station or the number of stations.
8. Found by clicking: the routes table went empty for a quieter pair of stations, because its limit of 800 trips a day still applied. The limit now applies only while no station is chosen.
9. Found by clicking: the hover buttons of a filter covered the page buttons below it. They are switched off for filters.
10. Found by opening the public link without Windows fonts: headings fell back to a serif font. The theme now lists web fonts as well.

## Known limits
- Events are typed in by hand. Public holidays run to 2027, with estimated dates for Islamic holidays in 2027.
- The comparison before and after the Shah Alam Line stops moving after December 2026.
- The range between low and high was built to hold 80% of station days and held 74% in tests.
- Shah Alam Line trips join the station-to-station file on 1 August 2026, the first paid day.
- The Shah Alam Line has its own gates: a traveller who changes to or from another line is counted once on each side.
- A trip over two lines counts on both in the line totals.
