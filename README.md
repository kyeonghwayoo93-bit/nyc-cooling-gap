# Not Where, but When: New York's Cooling Gap Before 2030

> **Work in progress.** Steps 1 to 4 of 6 are complete: model audit, data layer, analysis and business case.

This project builds on my master's final project (Hult International Business School, 2025, team of five). The question, data pipeline, analysis and recommendations in this repository are my own independent extension.

- [Why a 0.95 model could not support a decision](docs/model_audit.md)
- [Audit notebook](notebooks/01_model_audit.ipynb)
- [What to do in the three summers before the law](docs/business_case.md), with an [Excel model](model/bridge_business_case.xlsx)
- [When protection ends, and who is missed](docs/findings.md)
- [Stakeholders and measures](docs/kpis.md)
- [Sources, definitions and open points](docs/sources.md)
- [Ideas I tested and dropped](docs/dropped_hypotheses.md)

## Run it

```
conda env create -f environment.yml
conda activate nyc-cooling-gap
python -m nyc_cooling all
pytest
```

The audit needs files from the original student challenge, which I cannot share. Without them that step is skipped, and the tables in `results/audit` stay as published.
