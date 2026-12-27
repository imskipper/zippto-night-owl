# Zippto Night Owl — should midnight-to-4 AM delivery continue?

**Verdict: no, not in its current shape.** A night order (00:00–03:59 IST) loses
**₹21.52** of contribution margin. A day order makes **₹97.17**. Eight weeks of
night delivery since launch have cost **₹6.3 lakh** in contribution margin, and the
free-delivery subsidy that was meant to build the habit lifts night orders by 14.85%
but stops paying by week 8.

A data analyst case study in SQL, Python (pandas) and a hand-built HTML dashboard: cleaning a messy
340k-row order file, building a contribution-margin model, reading a randomised free-delivery
experiment with confidence intervals and a novelty check, and turning it into a one-page CFO decision memo.

**Keywords:** data analyst portfolio, SQL case study, unit economics, contribution margin, cohort and
retention analysis, A/B test readout, experiment lift and confidence interval, data cleaning, ETL,
pandas, dashboard, GitHub Pages, business analyst, Zippto, India AI Open, AccioJob.

**Live dashboard:** https://imskipper.github.io/zippto-night-owl/dashboard.html
**Logic behind every answer (PDF):** [logic-and-answers.pdf](logic-and-answers.pdf)
**Report (PDF):** [report.pdf](report.pdf) · **Answers:** [answers.md](answers.md)
**Streamlit version:** `app.py` in this repo (same filters, same numbers). Deployable on Streamlit Community Cloud
from this repo, `main` branch, `app.py`; kept in the repo as a second, portable dashboard.

| | Night (00–04) | Day (04–24) |
|---|---|---|
| Orders since launch | 29,343 | 144,383 |
| AOV (₹) | 475.08 | 575.30 |
| Contribution margin per order (₹) | **−21.52** | **+97.17** |
| On-time % | 80.31 | 66.58 |
| Refund rate (% of GMV) | 3.71 | 1.66 |

Night is **16.9%** of orders since launch and **85.7%** of night customers come back
for a second night order, so this is not a demand problem. It is a cost problem:
night rider pay (₹58 vs ₹34.81 in the day), a ₹2,300 store-night charge spread over
very few orders (₹70.23 per night order), and a basket ₹100 smaller than the day.

Two cities carry almost all of it: **Hyderabad (−₹52.14 per night order)** and
**Gurugram (−₹50.65)** are 83.8% of the night loss on 35.1% of night orders.
Mumbai is −₹9.41 and Bengaluru −₹1.77.

**What I would do:** stop the free-delivery subsidy now (it costs margin and the
lift is gone by week 8), keep night delivery only in Mumbai and Bengaluru where it
is close to break-even, and close the Hyderabad and Gurugram night shifts until the
store-night cost or the night basket changes.

## What is in this repo

| Path | What it is |
|---|---|
| `dashboard.html` | The live dashboard: orders, GMV, AOV, margin per order, on-time %, filtered by city, hour band, week and experiment group |
| `answers.md` | The 12 questions, each with its answer and its query |
| `report.pdf` | The report: decision, evidence, risks, method (the CFO memo is the first page) |
| `sql/answers.sql` | The 12 answers as SQL |
| `analysis/analysis.py` | The whole pipeline: clean → answers → margin model → experiment readout → tables for the dashboard |
| `build/results.json` | Every number in this repo, machine-readable |
| `build/charts/` | The charts used in the report |
| `data/` | The dataset exactly as issued (v1.1) |

Reproduce everything:

```bash
pip install pandas numpy matplotlib
python3 analysis/analysis.py     # writes build/results.json and build/tables/*.csv
python3 build/render.py          # rebuilds the charts and dashboard.html
```

## The data, and what was wrong with it

340,249 raw order rows over 16 weeks (3 Aug – 22 Nov 2026). Cleaning, with counts:

| Issue | Rows | Fix |
|---|---|---|
| Test orders | 917 | dropped (`is_test = True`) |
| Duplicate order rows | 3,685 | the same order written by `app` and `legacy_pos`; kept one row per `order_id` |
| Refunds as negative rows | 10,005 | split into their own table, linked by `order_id` (`-R` suffix) |
| Cancelled orders | 8,661 | excluded from the orders table |
| Timestamps in UTC | 102,224 | all `legacy_pos` rows; +5:30 to IST. `app` rows were already IST |
| City spellings | 13 → 4 | Bengaluru / Mumbai / Gurugram / Hyderabad |

Result: **316,981 delivered orders**.

The UTC fix is the one that matters most for this question. A night order stamped
in UTC reads as 05:30–09:30 IST, so leaving it alone hides night volume in the wrong
part of the day and moves night margin in the opposite direction.

## Method, one line each

- **Night** = order placed 00:00–03:59 IST. **Since launch** = on or after 28 Sep 2026 00:00 IST (week 9 of the data).
- **Net revenue** = 22% of (GMV − discount) + delivery fee, per the cost sheet.
- **Rider cost** = the cost sheet's rate for that order's hour (₹58 at night, ₹34.81 average in the day).
- **Packaging** = ₹7 per order.
- **Store-night cost** = ₹2,300 per night-enabled store per night since launch, whether or not that store got an order; each store-night's charge is spread over the orders that store took that night. 16 stores × 56 nights = 896 store-nights = ₹20.6 lakh, ₹70.23 per night order.
- **Contribution margin** = net revenue − rider − packaging − store-night cost. No fixed overhead, no marketing.
- **Experiment** = the provided assignment (21,098 free delivery vs 20,902 control), measured as night orders per assigned user since launch, with a 95% CI of ±4.4 percentage points on the lift.
- **Cleaning is done before every number**, including the experiment.

## Where the analysis could be wrong

1. **The store-night cost assumption.** If Zippto only pays ₹2,300 for nights when it
   staffs a store, and it would staff Hyderabad and Gurugram anyway for the day, the
   night loss shrinks. The cost sheet says every night, so every night is what is charged.
2. **The experiment is not a clean A/B on margin.** Free delivery raises volume and
   lowers revenue per order at the same time, and the lift is not significant by week 8.
   Treat the 14.85% as a launch effect, not a steady state.
3. **Attribution of the basket gap.** Night AOV is lower partly because of who orders at
   night, not only because of the offer. This analysis does not separate the two; a
   within-customer comparison would.

## How this was built
This project is my work in the way that matters: the question, the approach, the cleaning rules, the margin model and every judgement call in it are mine. I used an AI assistant as a build partner. It wrote the code under my direction, produced the charts and drafted the write-ups, and I went through the numbers and signed off on the result. Where the assistant got something wrong, the AI judgment section says so.

## AI judgment (M7)

This repo was built with AI assistance. Where it helped: writing the cleaning pipeline,
the margin model and the dashboard, and stress-testing the experiment readout. How it
was checked: every answer was recomputed independently in SQL (`sql/answers.sql`) and
the totals reconciled against the raw file (rows in = rows out at every cleaning step).
Where it was wrong: the first version parsed the mixed timestamp formats with a single
inferred format and silently dropped 238,025 IST rows, which made the delivered-order
count 96,058 instead of 316,981. It also spread the store-night cost evenly over all
night orders, which flattened Hyderabad and Gurugram into the pack and pointed at the
wrong worst city. Both were caught by looking at the row counts and the city ranking,
not by trusting the output.

Dataset: Zippto Night Owl v1.1, India AI Open Round 2 (AccioJob).
