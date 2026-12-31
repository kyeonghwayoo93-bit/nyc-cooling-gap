# Not Where, but When: New York's Cooling Gap Before 2030

> **Work in progress.** Steps 1 and 2 of 6, the model audit and the data layer, are complete.

This project builds on my master's final project (Hult International Business School, 2025, team of five). The question, data pipeline, analysis and recommendations in this repository are my own independent extension.

- [Why a 0.95 model could not support a decision](docs/model_audit.md)
- [Audit notebook](notebooks/01_model_audit.ipynb)
- [Sources, definitions and open points](docs/sources.md)

## Run it

```
conda env create -f environment.yml
conda activate nyc-cooling-gap
python -m nyc_cooling all
pytest
```

The audit needs files from the original student challenge, which I cannot share. Without them that step is skipped, and the tables in `results/audit` stay as published.
