# Assumptions and evidence

The business case needs a few numbers that no agency publishes. Each one below is estimated from the closest published equivalent. The raw figures are in [`input_evidence.csv`](../data/reference/input_evidence.csv), and the model works out these values from that file.

| Input | Cautious | Central | Favorable |
|---|---|---|---|
| Units going to homes that had none | 29% | 57% | 100% |
| Units going to homes with someone aged 60+, found from records | 37% | 64% | 92% |
| Cost to find one household from records | $197 | $82 | $28 |
| Heat deaths aged 60+ | 75% | 82% | 89% |
| Units used when needed | 66% | 86% | 89% |

Units going to homes with someone aged 60+ today, options A and B: 37% in every case.

## Units going to homes that had none

- **Central, 57%.** In summer 2020 the city gave air conditioners to nearly 73,000 older, low-income residents. In the city's follow-up survey, 819 of 1,447 recipients (57%, 95% interval 54% to 59%) had none the summer before ([Lane and others 2023](https://doi.org/10.1007/s11524-022-00704-9), Table 1).
- **Cautious, 29%.** The share of homes without one in the city's lowest-access neighborhoods. This is the result if units reach low-income homes with no regard to who already has one.
- **Favorable, 100%.** The 2020 program's rule: only homes without a *working* unit.
- **Weak point.** 16% of recipients answered, and the authors think some misread the question about the year before. State aid also replaces working units that are five years old, so 57% may flatter options A and B.

## Units going to homes with someone aged 60 or over

- **Today, 37%.** The share of New York State households on federal cooling aid with a member aged 60+, fiscal year 2022 (36.8% of 23,520 households, [LIHEAP Report to Congress, Table III-8b](https://acf.gov/sites/default/files/documents/ocs/RPT_LIHEAP_RTC09TblHHByVulnerability_FY2022-compliant.pdf)).
- **Found from records, 64%.** The city's 2020 program reached 92% by limiting it to that age group and enrolling mainly from benefit programs. State aid must also serve young children and people with medical needs, so the central case goes only halfway from 37% to 92%. The cautious case assumes no gain at all.
- **Weak point.** The 37% is one year and covers the whole state. The share may differ by year and in the city. If options A and B already reached 64%, option A would cost $8.5 million per death avoided and option D would still rank first at $7.1 million.

## Cost to find one household from records

- **Source.** A randomized trial wrote to about 30,000 Pennsylvanians aged 60+, found from Medicaid records, who were missing out on food aid ([Finkelstein and Notowidigdo 2018](https://www.ipr.northwestern.edu/documents/working-papers/2018/wp-18-03.pdf)). A letter cost $1 a person and raised enrollment from 6% to 11%. A letter with help to apply cost $7 and raised it to 18%.
- **Central, $82.** $7 ÷ (18% − 6%) = $58, at 2026 prices.
- **Cautious, $197.** The $7 cost, but only the response to a letter: $7 ÷ (11% − 6%).
- **Favorable, $28.** Letter only: $1 ÷ (11% − 6%).
- **Weak point.** The trial left out fixed costs such as staff training and setting up the data. In the cautious case option A moves ahead of option D once finding a household costs more than $260. In the central case the ranking does not depend on it.

## Heat deaths aged 60 or over

- **Method.** The city estimates most heat deaths from everyday natural causes made worse by heat, and gives no split by age. I use the age pattern of all [New York City deaths in 2023](https://healthweb-back.health.ny.gov/statistics/vital_statistics/2023/table32c.htm), without accidents, violence and nursing homes.
- **Range.** 75% were 65 or over, and a further 14% were 55 to 64. The central value counts half of that group as 60 or over; the range counts none or all of it.
- **Weak point.** It assumes heat raises deaths at the same rate at every age. Deaths with heat written on the certificate skew younger, because they include more people outdoors.

## Units used when needed

- **Central, 86%.** 14% of city adults limit their use of air conditioning because of cost ([city heat report 2026](https://a816-dohbesp.nyc.gov/IndicatorPublic/data-features/heat-report/)). The 2020 survey agrees: 87% of recipients used the unit at least half the time in very hot weather.
- **Cautious, 66%.** 34% of rent-stabilized households went without air conditioning because of cost in 2023 ([Community Service Society](https://www.cssny.org/news/entry/rent-stabilized-apartments-climate-change-earth-week-2026), quoting the city's housing survey).
- **Favorable, 89%.** The upper end of the interval around 87%.
