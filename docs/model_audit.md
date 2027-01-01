# Why a 0.95 model could not support a decision

*This audit covers the heat-island model from my master's team project. The audit is my own later work.*

**In short.** Our model predicted street-level temperature in New York from satellite images and scored R² 0.954 in our own test. The file we submitted scored 0.185. Two separate faults explain this, and neither was the choice of algorithm. Fixing both still leaves a model that cannot say how hot an unmeasured neighborhood is, so I stopped improving it and changed the question.

## One model, three questions, three scores

| Question the score answers | R² | Of the places flagged as the hottest 10%, share that truly were |
|---|---|---|
| Can it fill gaps between readings on the same street? (original test, rebuilt) | 0.95 | not computed |
| Did the file we submitted match the real readings? | 0.185 | 24% |
| Would it have matched without the row-order fault? | 0.91 | 82% |
| Can it predict an area about 400 m from any reading? | 0.18 (range 0.12 to 0.27) | 32% |

Picking places at random would give 10% in the last column.

![Score against distance](../figures/audit_score_vs_distance.png)

## Fault 1: the test had the answers next door

Temperatures were logged while moving along streets, then split at random into training and test data. The median test point sat 8.6 m from a training reading, and the median temperature gap to that reading was 0.0 °F.

The simplest benchmark shows what that means: **copying the nearest reading, with no model at all, scores 0.96. The model scored 0.95.** As the test areas move away from the training readings, both scores fall together.

## Fault 2: a "distance" that was a row number

A feature meant to measure metres to the nearest green area was computed on a column of the table instead of a map. No row met its condition, so it returned the row number times ten. In training it ran up to 112,280; in the submission file, which starts counting again, up to 10,400. The three features built this way carried 39% of the importance in the rebuilt model and 61% in the chart of our original notebook.

It passed our test because row number is a good stand-in for location: used alone, it scores 0.96. It failed on the submission because the numbers no longer pointed to the same places.

## Would better features have saved it?

Partly. I rebuilt the features on the actual map. About 400 m from any reading, R² rises from 0.18 to 0.31, and at about 800 m from −0.05 to 0.23. That is better, but too weak to rank neighborhoods for funding.

## Checks I now run first

| Check | What it would have shown |
|---|---|
| Compare with a no-model benchmark | Copying the nearest reading wins, 0.96 to 0.95 |
| Shuffle the rows and rebuild the features | Three features change; they should not |
| Compare each feature's range in training and scoring data | 112,280 against 10,400 |
| Hold out whole areas, not random rows | 0.95 becomes 0.18 |
| Write down the decision first, then choose the test | We needed new areas and tested old streets |

The row-shuffle and area hold-out checks run automatically in [`tests/test_audit.py`](../tests/test_audit.py).

## Limits

- The rebuild has 20 of the original 21 features, because one Landsat thermal band was not archived. It gives 0.951 on average where the notebook reported 0.954. With the fault left in, the rebuilt submission scores −0.36, not 0.185, so it reproduces the failure but not its exact size.
- Large hold-out areas leave few blocks to shuffle, so scores beyond 200 m are averages of six splits with a visible range.
- True values come from the public results of the July 2021 temperature campaign ([OSF](https://osf.io/j6eqr/)). No licence is stated, so the code downloads them and this repository does not include them.
- All readings come from one afternoon, July 24, 2021, in parts of Manhattan and the Bronx.
