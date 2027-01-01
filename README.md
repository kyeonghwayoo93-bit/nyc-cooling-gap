# Not Where, but When: New York's Cooling Gap Before 2030

English | [한국어](README.ko.md)

**New York City's main cooling aid program closes before most of the harm from heat arrives.** Over the last five summers, 66% of heat-related emergency visits came after it had closed. From June 2030, landlords must provide cooling to tenants who ask. This project works out how to spend cooling aid in the three summers before that.

*This project builds on my master's final project (Hult International Business School, 2025, team of five). The question, data pipeline, analysis and recommendations in this repository are my own independent extension.*

![Daily heat-related emergency visits from 2022 to 2026, split by whether cooling aid was open or closed](figures/two_calendars.png)

## Recommendation

**Find older people without cooling through existing benefit records, have units running by June 1, and put the money into 2027 and 2028.**

- The full plan costs $56 million and avoids about 8 deaths in the central case, against 2 deaths for $25 million at the 2026 level.
- With no new money, the same approach at the 2026 budget would still avoid about 3.5 deaths, 83% more than today's approach through 2029 (46% more over five summers of use per unit).
- Counting protection through 2029, it gives the most per dollar in the cautious, central and favorable scenarios, though only narrowly in the cautious one. Counting five summers of use per unit, it still leads in the central and favorable scenarios, but the 2026 approach leads in the cautious one.
- Moving the 2029 units to 2028 brings protection forward to the summers before the law. It does not add protection over a unit's life.

**Short on time? Read the [two-page brief (PDF)](brief/executive_brief.pdf).**

## What I found

1. **Aid ends too early.** In 2025 the program closed on the second day of a four-day heat wave that brought 31% of that summer's visits. In 2026 it closed on June 5, and 87% of visits came later.
2. **Staying open longer is not enough.** A decision can take 30 business days, so a unit requested in a heat wave arrives after it. The first five days at 90 °F or above also bring 1.6 times the visits of later days at the same temperature.
3. **A risk map misses half the homes.** 52% of homes without air conditioning are outside the city's two highest-risk levels.
4. **The 2030 law will not close the gap by itself.** The city expects about 123,000 of 257,000 renter households without cooling to ask for it. About 135,000 would remain without.

## Options compared

| Option, summers 2027 to 2029 | Units | Cost | Deaths avoided | Cost per death avoided |
|---|---:|---:|---:|---:|
| A. Stay at the 2026 level | 31,560 | $25.2M | 1.9 | $13.1M |
| B. Fund 2024 demand, open to August 31 | 63,675 | $50.9M | 3.0 | $17.0M |
| C. Same units as B, found from records, in place by June 1 | 63,675 | $56.2M | 6.7 | $8.4M |
| **D. Same as C, with 2029 units moved up to 2028** | **63,675** | **$56.2M** | **7.9** | **$7.1M** |
| E. Same as D, plus a $300 summer bill credit | 63,675 | $100.7M | 9.1 | $11.0M |

Central case, New York City, counting protection through 2029. US agencies treat up to $14.2M per death avoided as worth spending on safety.

**The ranking is firmer than the dollar values.** Option D ranges from $0.4M to $241M per death avoided, and in the cautious case no option meets the benchmark. The [business case](docs/business_case.md) shows which assumptions decide this.

## Why I changed the question

The team project predicted which streets were hottest from satellite images. Our notebook reported R² 0.954, but the file we submitted scored 0.185. My audit found two faults:

- **The test was too easy.** Test points sat a median of 8.6 m from training points. Copying the nearest reading, with no model at all, scored 0.96.
- **A "distance" feature was really a row number.** It worked in our own test and failed on new data.

With the second fault fixed, the score on the submission points rises to 0.91. About 400 m from any reading it is only 0.18, too weak to choose neighborhoods for funding. So I stopped asking where it is hottest and asked when protection runs out, and for whom. [Read the audit](docs/model_audit.md).

## Explore the work

| To see | Open |
|---|---|
| The decision on two pages | [Executive brief](brief/executive_brief.pdf) |
| The whole project in one document | [Full report, 54 pages (PDF)](report/full_project_report.pdf) |
| Options, break-even points and next steps | [Business case](docs/business_case.md) and [Excel model](model/bridge_business_case.xlsx) with live formulas |
| Where each assumption comes from | [Assumptions and evidence](docs/assumptions.md) |
| Evidence, and what would prove each finding wrong | [Findings](docs/findings.md) |
| Stakeholders, measures and evaluation design | [Stakeholders and measures](docs/kpis.md) |
| SQL: staging, analysis tables, quality checks | [`sql/`](sql/) |
| Step-by-step analysis | [Model audit](notebooks/01_model_audit.ipynb), [when and who](notebooks/02_when_and_who.ipynb), [options and cost](notebooks/03_options_and_cost.ipynb) |
| Sources, definitions and open points | [Sources](docs/sources.md) |
| Ideas that did not hold up | [Dropped hypotheses](docs/dropped_hypotheses.md) |

Built with Python, SQL (DuckDB) and Excel.

## Limits

- The visit data shows a mismatch in timing. It does not show that closing aid caused illness or deaths.
- Emergency visits are suspected cases and include people who fell ill outdoors.
- No public count exists for five model inputs, such as the share of units going to homes with none. I estimated them from close equivalents, mainly the city's 2020 air conditioner program and a randomized trial of outreach. [Assumptions and evidence](docs/assumptions.md) shows each source and its weak point.
- The full plan covers about 23% of homes without air conditioning and needs about $31 million more than the 2026 level. That money has not been identified.

## What I would do differently

- **Start with the decision.** In the team project we worked on raising a prediction score and never asked what decision it would support. This time I began with who has to decide what, and by when.
- **Get the real records.** Some key numbers are not public. For the share of units going to homes that had none, I used a survey of a similar city program from 2020 (57%). For the cost of finding people, I used a food aid trial in Pennsylvania. Next time I would ask the city and state for their own records first.
- **Test whether it can be done.** The plan needs a data agreement in February 2027 and 21,225 units running by June 1, about 1.6 times the households approved in 2024. I would start with a small pilot.
- **Narrow the range.** The cost per death avoided runs from $0.4M to $241M depending on the assumptions. I trust the ranking more than the dollar values, and I show where the ranking changes.
- **Talk to people earlier.** I did not interview program staff or residents. I would do that before the analysis, not after it.

## Run it

```
conda env create -f environment.yml
conda activate nyc-cooling-gap
python -m nyc_cooling all
pytest
```

This downloads the public data, then rebuilds the database, tables, charts, Excel model and brief. Open the Excel model once so that it calculates its values.

The model audit needs files from the original student challenge, which I cannot share. Without them that step is skipped, and its published results in `results/audit` stay in place.
