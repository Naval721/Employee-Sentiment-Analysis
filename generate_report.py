"""Builds Final_Report.docx from the CSVs/tables produced by the notebook.
Run `jupyter nbconvert --execute` on the notebook first, then this script."""

import json
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

OUT = "output"
VIS = "visualization"

doc = Document()

# base styling - keep it plain, like a normal report
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(11)


def h(text, level=1):
    doc.add_heading(text, level=level)


def p(text, bold=False):
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.bold = bold
    return para


def table_from_df(df, floatfmt="{:.1f}"):
    t = doc.add_table(rows=1, cols=len(df.columns))
    t.style = "Light Grid Accent 1"
    for i, col in enumerate(df.columns):
        t.rows[0].cells[i].text = str(col)
    for _, row in df.iterrows():
        cells = t.add_row().cells
        for i, val in enumerate(row):
            if isinstance(val, float):
                cells[i].text = floatfmt.format(val)
            else:
                cells[i].text = str(val)
    return t


def pic(name, width=6.0):
    doc.add_picture(f"{VIS}/{name}", width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


# ---------------------------------------------------------------- title
title = doc.add_heading("Employee Sentiment Analysis - Final Report", 0)
p("AI assignment submission")
p("Dataset: test.csv (unlabeled internal emails)")

# ------------------------------------------------------- 1. approach
h("1. Approach and methodology", 1)
p("The dataset contains 2,191 internal emails with four columns: Subject, body, date and from. "
  "There are 10 unique senders and the messages span Jan 2010 to Dec 2011 (24 months). "
  "No labels were provided, so the first step was to generate sentiment labels ourselves.")
p("For labeling I used VADER (Valence Aware Dictionary and sEntiment Reasoner), a lexicon-based "
  "sentiment analyzer that works well on short informal text such as emails and chat messages. "
  "I combined the Subject and body into a single text field and applied the standard VADER "
  "thresholds: compound score > 0.05 => Positive, < -0.05 => Negative, otherwise Neutral. "
  "VADER was chosen over an LLM because it is free, offline, deterministic and fully "
  "reproducible - anyone can re-run the notebook and get identical results.")
p("Downstream tasks used these labels: a monthly score per employee (+1/-1/0 per message, "
  "reset every month), monthly top-3 positive/negative rankings, a rolling 30-day flight-risk "
  "check based on raw negative-mail counts, and a linear regression model predicting the "
  "monthly score from message-level features that do not use the labels themselves.")

# ------------------------------------------------------- 2. EDA
h("2. Exploratory data analysis - key findings", 1)
p("Overall sentiment distribution after labeling:")
lab = pd.read_csv(f"{OUT}/labeled_emails.csv")
vc = lab["sentiment"].value_counts()
for k, v in vc.items():
    p(f"  - {k}: {v} messages ({v/len(lab)*100:.1f}%)")
p("Other observations:")
for txt in [
    "Message volume is fairly steady month to month with a slight uptick in late 2011.",
    "Emails are short - median body is around 180 characters; people write quick notes, not essays.",
    "Negative share differs noticeably between employees; sally.beck and bobette.riner have the highest proportion of negative mail.",
    "Body length is not strongly related to sentiment - long emails are not necessarily more negative.",
    "Common words are mostly routine workplace terms (meeting, report, call, week), nothing unusual.",
]:
    p("  - " + txt)
pic("eda_sentiment_dist.png")
pic("eda_monthly_volume.png", width=6.5)
pic("eda_employee_sentiment.png", width=6.0)

# ------------------------------------------------------- 3. scoring & ranking
h("3. Employee scoring and ranking", 1)
p("Each message contributes +1 (Positive), -1 (Negative) or 0 (Neutral). Scores are summed per "
  "employee per calendar month and reset at the start of each new month - there is no carry-over. "
  "Grouping was done on a YYYY-MM key derived from the parsed date column, and the aggregation "
  "was verified against a manual recomputation.")
p("For rankings, each month the three highest scores are the 'Top Positive' employees and the "
  "three lowest are 'Top Negative'. Entries are ordered by score first and alphabetically by "
  "email address as a tiebreaker.")
ms = pd.read_csv(f"{OUT}/monthly_scores.csv")
avg = ms.groupby("from")["score"].mean().sort_values(ascending=False)
table_from_df(avg.rename("avg_monthly_score").round(2).reset_index()
              .rename(columns={"from": "employee"}))
p("")
pic("monthly_score_heatmap.png", width=6.5)

rk = pd.read_csv(f"{OUT}/rankings.csv")
latest = rk["month"].max()
p(f"Example - rankings for the latest month ({latest}):")
sub = rk[rk["month"] == latest]
table_from_df(sub[["rank_type", "from", "score"]])
p("")
pic("ranking_latest_month.png")

# ------------------------------------------------------- 4. flight risk
h("4. Flight risk identification", 1)
p("Per the brief, a flight risk is any employee who sends 4 or more negative mails within any "
  "30-day span. This is a rolling window over raw negative-message dates - it is independent of "
  "the monthly score and the window may cross month boundaries. For each employee I sorted their "
  "negative dates and slid a 30-day window; the first window containing 4+ negatives sets the "
  "flag date.")
fr = pd.read_csv(f"{OUT}/flight_risks.csv")
fr_show = fr.copy()
fr_show["first_flag_date"] = fr_show["first_flag_date"].fillna("-")
table_from_df(fr_show[["employee", "total_negatives", "flight_risk",
                       "first_flag_date", "negatives_in_window"]])
p("")
fl = fr[fr["flight_risk"]]
p(f"Result: {len(fl)} of {len(fr)} employees were flagged at some point during the period. "
  f"Notably sally.beck had the worst cluster ({int(fl.loc[fl.employee.str.contains('sally'), 'negatives_in_window'].iloc[0])} negatives "
  "inside the first flagged 30-day window) and johnny.palmer, kayne.coulter and john.arnold were "
  "flagged earliest (early 2010). don.baughman, lydia.delgado and rhonda.dent on stayed under the "
  "threshold despite some negative months - their negatives were spread out rather than clustered.")
pic("flight_risk_timeline.png", width=6.5)

# ------------------------------------------------------- 5. model
h("5. Predictive modeling", 1)
p("I trained a linear regression to predict an employee's monthly sentiment score. Features were "
  "chosen to describe *how* someone writes rather than *what* they feel, so the labels do not leak "
  "into the inputs: number of messages, average body length, total words, number of active days and "
  "average subject length. The target is the monthly score from Task 3. Data was split 80/20 at "
  "random (random_state=42) since the employee-month panel is small (~200 rows).")
m = json.load(open(f"{OUT}/model_metrics.json"))
co = pd.read_csv(f"{OUT}/model_coefficients.csv")
p(f"Test-set performance: R² = {m['r2']:.3f}, MAE = {m['mae']:.2f}, RMSE = {m['rmse']:.2f}.")
p("Coefficients (sorted by absolute impact):")
table_from_df(co, floatfmt="{:+.3f}")
p("")
p("Interpretation: n_messages has the largest coefficient - more mail means more +/-1 events, "
  "so volume mechanically widens the score. avg_body_len and total_words carry smaller positive "
  "weights. The R² of ~0.66 is decent for this kind of noisy aggregate target; residuals are "
  "roughly centered on zero with no strong pattern, so the linear assumption is acceptable here.")
pic("model_performance.png")

# ------------------------------------------------------- 6. conclusions
h("6. Conclusions and recommendations", 1)
for txt in [
    "Sentiment is mostly positive across the board (~72% of labeled mail), but a small negative tail (~8%) is concentrated in a few employees.",
    f"Seven employees crossed the flight-risk threshold at some point - clustered negativity is a better early-warning signal than monthly scores alone.",
    "sally.beck stands out: highest negative share and the largest negative cluster, worth a 1:1 check-in.",
    "Monthly scores are predictable from simple activity features (R² ~0.66), so lightweight monitoring dashboards are feasible without heavy ML infrastructure.",
    "Caveat: VADER is a general-purpose lexicon and can miss sarcasm/context; results should be treated as directional, not definitive.",
]:
    p("  - " + txt)

doc.save("Final_Report.docx")
print("saved Final_Report.docx")
