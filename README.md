# Klang Valley Rail Watch: what a new line did to the old ones, and what the next 14 days look like

A daily data pipeline on Microsoft Fabric and a six-page Power BI report over real open data: every trip between two stations of Kuala Lumpur's
LRT, MRT and Monorail since January 2023. It checks each file against the publisher's own totals, compares the older stations before and after the
Shah Alam Line opened, forecasts entries per station for 14 days, and flags the days that were far from the forecast.

**[Open the report](https://app.powerbi.com/view?r=eyJrIjoiM2MxYzNmYTEtZDdkNi00NjMzLTljNzAtZGRjYmI1NjUyZTQ0IiwidCI6IjQ5MDk0YTAyLTRjNzktNGEyYy1iZDdmLThlZTBmMjgzN2Y0MSJ9)**, no sign-in needed.

**Data to 25 December 2026.** The report here is a dated snapshot and does not update. The daily load runs in a private Fabric workspace.

**Rebuild guide:** https://biventure2025.github.io/klang-valley-rail-watch/docs/guide.html

![Network today page](docs/img/network_today.jpg)

![Shah Alam Line page](docs/img/shah_alam_line.jpg)

## What the data shows

- **677,558 trips a day** in the latest 28 days, 12.7% above a year earlier. Without the new Shah Alam Line the growth is 7.7%.
- The Shah Alam Line carried 63,751 trips a day while it was free, and **33,373 a day** from the first paid day to 30 November: half of the 67,000
  first-year estimate.
- The two stations linked to it gained 8,855 entries a working day. The 18 nearby stations are 4,230 below what they would otherwise expect, which equals 48% of
  that gain. This is a comparison, not proof of cause.
- The forecast misses by 6.3% per station and day. Repeating last week's same weekday misses by 8.9%; on public holidays it is 13.6% against 29.9%.

## Two ways to run it

**Without Fabric.** Python 3.10 or later, then Power BI Desktop:

```bash
pip install -r requirements.txt
python offline.py
```

It fetches the open data, checks it, and writes a Power BI project to the new folder `work/report`, with the data packed inside. No sign-in and no path to set.
The counted tables match the Fabric version exactly. The forecast can differ by one or two percent with another version of scikit-learn.

**With Fabric.** A workspace on a Fabric capacity, a lakehouse, a notebook, a daily pipeline and a Direct Lake model. The [rebuild guide](https://biventure2025.github.io/klang-valley-rail-watch/docs/guide.html) has every step.

## What is in here

| Folder | What is in it |
|---|---|
| `offline.py` | The whole report without Fabric |
| `engine/` | `rail.py`: checks, station groups, the line comparison, the forecast and its tests. Public holidays and known events as CSV |
| `notebook/` | The Fabric notebook that fetches, checks, builds and writes the tables |
| `fabric/` | Scripts that create the lakehouse, upload the engine, run the notebook, schedule the pipeline and deploy the report |
| `model/` | `build_bi.py`: writes the semantic model (70 measures, 9 DAX functions) and the report's six pages |
| `report/` | The Direct Lake model and report that script writes, with placeholders where your ids go |
| `checks/` | 25 figures counted a second time in SQL from the raw files, and the tool that compares them with the model |
| `kit/` | The report theme and the helpers that write visuals |
| `docs/` | Rebuild guide and build record |

## How it was checked

- 796,772,779 trips in four yearly files. Every station pair adds up to the publisher's own totals.
- An extra trip, a missing day and a repeated row were planted on purpose. The load blocked all three and left the tables as they were.
- 25 of 25 figures in the model equal a separate count in SQL from the raw files.
- The public snapshot holds the same rows as the Fabric model, table by table.

## Known limits

A traveller who changes between the Shah Alam Line and another line passes two sets of gates and is counted on each side. Events are typed in by hand from news reports. Dates of Islamic holidays in 2027 are estimates. The low-to-high range was built to hold 80% of days and held
74% in tests. The comparison before and after the Shah Alam Line stops moving after December 2026. The full list is in [docs/BUILD_RECORD.md](docs/BUILD_RECORD.md).

## Source and licence

Data: [data.gov.my](https://data.gov.my/) (Prasarana), CC BY 4.0, changed by the calculations above. The data files are not in this repository; the code fetches them.
Code: MIT. This is an independent analysis. It has no link with Prasarana, Rapid KL or the Government of Malaysia.

Built by Yeong Wai Son, Kuala Lumpur · [Portfolio](https://biventure2025.github.io)
