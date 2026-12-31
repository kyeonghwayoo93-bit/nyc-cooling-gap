# Sources, definitions and open points

## Data

| Table | Source | Used for | Watch out |
|---|---|---|---|
| Daily heat-related emergency visits, May to September, 2017 to 2026 | NYC Health, [EHDP data](https://github.com/nychealth/EHDP-data), pinned to one version | Timing of harm | Suspected cases from chief complaints, outdoor cases included. Ten days are missing, two of them hot (August 15 and 18, 2025), so 2025 is slightly low |
| Heat Vulnerability Index by neighborhood | Same | "High-risk areas first" rule | Built from five area averages, not from people |
| Homes without air conditioning by census tract, 2023 | Census Bureau, [LACE](https://www.census.gov/data/experimental-data-products/lace.html) | Who is missed | Experimental estimates with wide margins for single tracts |
| Owners, renters and householders aged 60+ by tract | Census Bureau, American Community Survey 2019 to 2023, table B25007 | Who is missed | Counts all homes, not only those without cooling |
| Program opening and closing dates | [`program_windows.csv`](../data/reference/program_windows.csv) | When protection ends | See below |
| Costs, applications and expected uptake | [`official_figures.csv`](../data/reference/official_figures.csv) | Business case | Each row carries a source and a confidence level |

## Key measure: protection gap

Share of a summer's heat-related emergency visits that fall on days when **the main cooling aid program (HEAP) has closed and the day is below 95 °F**, the level near which the city issues heat alerts.

| Summer | HEAP closed | Visits after closing | Protection gap | Gap if the small asthma program counts as full protection |
|---|---|---|---|---|
| 2022 | July 8 | 66% | 35% | 35% |
| 2023 | July 14 | 62% | 34% | 34% |
| 2024 | July 19 | 22% | 16% | 16% |
| 2025 | June 23 | 79% | 39% | 0% |
| 2026 | June 5 | 87% | 36% | 21% |
| **All five** | | **66%** | **33%** | **18%** |

The last column is a deliberate lower bound. The Essential Plan cooling program served only members of one health plan with persistent asthma, so it did not protect the general public.

Two things to keep in mind. Counting any day at 95 °F or more as an alert day makes the gap look smaller, because alerts usually need two such days in a row. On the other hand, the visit data does not say who had already received an air conditioner, so the gap describes days, not people.

## Closing dates: how sure are we?

Each date comes from a numbered state notice or a city page. The state's site blocks automated downloads, so I confirmed the 2022 to 2025 notices from the text quoted in search results and from other official pages, not from the original PDF. Opening dates for 2022 to 2024 come from state announcements and are not used in any result.

Inputs with no direct count are worked out in [assumptions.md](assumptions.md).

## Still open

- **Who receives cooling aid.** Federal reports list the share of New York's cooling recipients with a member aged 60 or over, but the site blocks automated downloads. The model uses the share for all energy aid (42%) until that table is checked.
- **2026 cooling budget.** Press reports say about $15 million. I found no government document, so the business case treats it as low confidence.
- **2024 state deliveries.** The state expected 27,000 households; a news report puts the actual number at 23,104.
- **End date of the Essential Plan program in 2026.** The city's page says July 6, an insurer's page says August 31. I use July 6.
