# Employee Sentiment Analysis

Analysis of ~2,200 unlabeled internal emails (Enron dataset sample). The project labels each
message as Positive / Negative / Neutral, computes monthly sentiment scores per employee,
produces monthly rankings, flags flight risks and trains a small linear regression model.

## How to run

```bash
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace employee_sentiment_analysis.ipynb
python generate_report.py   # rebuilds Final_Report.docx from notebook outputs
```

Data lives in `data/test.csv`. The notebook writes tables to `output/` and figures to
`visualization/`.

## Approach

- **Sentiment labeling:** VADER lexicon on `Subject + body`, thresholds ±0.05 on the compound
  score. Chosen because it is offline, free and deterministic.
- **Monthly score:** +1 / -1 / 0 per message, summed per employee per `YYYY-MM`, resets monthly.
- **Ranking:** top 3 by score each month; ties broken alphabetically.
- **Flight risk:** 4+ negative mails inside any rolling 30-day window (crosses month boundaries).
- **Model:** `LinearRegression` predicting monthly score from n_messages, avg_body_len,
  total_words, active_days, avg_subject_len. 80/20 random split.

## Headline results

**Latest month (2011-12) - Top 3 positive:** eric.bass (12), patti.thompson (12), lydia.delgado (11)

**Latest month (2011-12) - Top 3 negative:** johnny.palmer (1), bobette.riner (3), john.arnold (4)

**Highest average monthly score:** lydia.delgado (7.8) - consistently the most positive sender.

**Flight risks flagged (4+ negatives in 30 days):**
bobette.riner (first flagged 2011-03-05), eric.bass (2011-04-22), john.arnold (2010-05-25),
johnny.palmer (2010-02-09), kayne.coulter (2010-04-06), patti.thompson (2011-07-02),
sally.beck (2011-08-06, worst cluster with 5 negatives in the window).

Not flagged: don.baughman, lydia.delgado, rhonda.denton.

## Key insights

- ~72% of mail is positive, ~20% neutral, ~8% negative.
- 7 of 10 employees hit the flight-risk threshold at some point - clustered negativity is a
  better early warning than monthly scores.
- sally.beck has both the highest negative share and the biggest negative cluster.
- Linear regression reaches R² ≈ 0.66 on held-out employee-months; message volume is the
  strongest predictor.

## Files

- `employee_sentiment_analysis.ipynb` - main notebook, all tasks end to end
- `generate_report.py` - rebuilds `Final_Report.docx` from `output/`
- `data/test.csv` - raw dataset
- `output/` - labeled emails, monthly scores, rankings, flight risks, model metrics
- `visualization/` - all charts used in the report
- `Final_Report.docx` - written report
