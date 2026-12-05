# CustomerIQ: End-to-End Customer Analytics Platform

**From raw transactions to customer insights. Segment customers, predict churn, value every customer, forecast sales, test campaigns and ask the data in plain English.**

🔗 **Live app:** https://customeriq-singhm.streamlit.app
*(Free hosting sleeps when idle. If you see a "wake up" button, it takes about 30 seconds.)*

---

## Screenshots

**Overview:** headline KPIs, revenue by department and shopping by hour
![Overview](docs/images/overview.png)

**Action list:** 78 high-value customers to contact first, sorted by revenue at risk
![Action list](docs/images/action_list.png)

**Ask your data:** plain-English questions turned into safe, read-only SQL
![Ask your data](docs/images/ask_your_data.png)

---

## The business problem

A grocery retailer has 2,500 loyal households and $7.4M of grocery revenue over two years. It needs to know:

1. **Who are our customers?** → Segmentation
2. **Who is about to stop shopping with us?** → Churn prediction
3. **How much is each customer worth?** → Customer Lifetime Value
4. **Who should we contact first?** → Customer Value Score and action list
5. **How much will we sell?** → Sales forecasting
6. **Did our marketing campaigns work?** → Campaign analysis (A/B testing)
7. **Can a manager ask questions without knowing SQL?** → AI text-to-SQL

## Key results

| Question | Finding |
|---|---|
| Value concentration | The top 20% of customers bring in **53% of revenue** |
| Segments | **Champions** are 26% of customers but **57% of value** |
| Churn model | Logistic regression, **ROC-AUC 0.80**, 78% of churners caught |
| Who to save | **78 high-value, high-risk customers** worth **~$160,000 a year** |
| Forecast | Simple 4-week moving average matched exponential smoothing (**~7% MAPE**) |
| Campaigns | Naive comparison suggested **+$32/week**; difference-in-differences showed the true lift was **+$2.36/week** (p = 0.01) |
| AI feature | **18/18** on a text-to-SQL benchmark against the app database |

## How it works

```
dunnhumby CSVs (7 tables, 2.6M transactions)
        │
        ▼
SQLite analytics database ──► SQL analysis (JOINs, CTEs, window functions)
        │
        ▼
Cleaning (remove fuel, misc and zero-value lines) ──► transactions_clean
        │
        ├──► RFM + K-means segmentation
        ├──► Churn prediction (time split, logistic regression vs random forest)
        ├──► CLV (BG/NBD + Gamma-Gamma)
        ├──► Sales forecast (naive vs moving average vs Holt)
        └──► Campaign analysis (difference-in-differences, Welch's t-test)
                │
                ▼
Customer Value Score (300–900) + action list
                │
                ▼
Small app database (results only, ~300 KB) ──► Streamlit app + AI "ask your data"
```

## Notebooks

| # | Notebook | What it does |
|---|---|---|
| 01 | `01_data_exploration` | Load 7 CSVs into a SQLite database |
| 02 | `02_sql_analysis` | Business overview in SQL: KPIs, JOINs, CTEs, NTILE, CASE WHEN, LAG |
| 03 | `03_data_preparation` | Clean outliers (fuel, misc, zero-value lines) and save `transactions_clean` |
| 04 | `04_customer_segmentation` | RFM with tenure-adjusted rates, log + scaling, K-means (4 segments) |
| 05 | `05_churn_prediction` | Leakage-free time split, engineered features, model comparison with cross-validation |
| 06 | `06_customer_lifetime_value` | 12-month CLV with BG/NBD and Gamma-Gamma, assumption checks |
| 07 | `07_customer_value_score` | Combine value, loyalty and future value into one score and an action list |
| 08 | `08_sales_forecast` | Weekly forecast with baselines, time-based split, MAPE |
| 09 | `09_campaign_analysis` | Selection bias, difference-in-differences, hypothesis testing |
| 10 | `10_ask_your_data` | LLM text-to-SQL with a schema prompt, safety checks and a benchmark |
| 11 | `11_build_app_database` | Build the small serving database for the app |

## Decisions worth highlighting

- **Counted baskets, not rows.** Each row is one product on one trip, so visits use `COUNT(DISTINCT BASKET_ID)`.
- **Found two time-series traps:** households joined gradually over weeks 1–16 (fake growth), and weeks 1 and 102 are partial (fake drops). Both were excluded from forecasting.
- **No invented dates.** The data has no real calendar, so I didn't fake seasonality.
- **Engineered `gap_ratio`:** each customer's current absence divided by their own usual gap between visits. It became the strongest churn warning sign.
- **Chose the simpler model when performance tied:** cross-validation showed random forest and logistic regression were within noise, so I kept the explainable one.
- **Noticed BG/NBD already prices in churn:** a frequent shopper who goes silent gets a CLV near zero, so retention priority uses *revenue at risk* rather than CLV alone.
- **Defence in depth for the AI:** read-only database connection plus a SQL safety check.

## Limitations

- Churn scores are for **ranking**, not calibrated probabilities (balanced class weights inflate them).
- Campaign ROI can't be calculated: the data has no campaign costs.
- The Customer Value Score is **relative** (percentile-based).
- The AI benchmark is small (18–21 questions) and written by me; real users ask messier questions.

## Tech stack

Python · pandas · NumPy · SQL (SQLite) · scikit-learn · lifetimes · statsmodels · SciPy · matplotlib · Altair · Streamlit · Groq API (LLM) · Git/GitHub

## Run it locally

```bash
git clone https://github.com/singhm8755/CustomerIQ.git
cd CustomerIQ
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
echo 'GROQ_API_KEY=your_key_here' > .env   # free key from console.groq.com
streamlit run app.py
```

### Or run it with Docker

```bash
docker build -t customeriq .
docker run --rm -p 8501:8501 --env-file .env customeriq
```

Then open http://localhost:8501. The API key is passed in at run time and never baked into the image.

To re-run the full analysis notebooks, install `requirements-dev.txt` and download the data (below) into a `data/` folder.

## Data

[dunnhumby – The Complete Journey](https://www.dunnhumby.com/source-files/): two years of grocery transactions from 2,500 households. The raw data isn't included in this repository; download it from dunnhumby. The app uses only aggregated results.

## Author

**Manthan Singh Jantwal**, MSc Data Science, Coventry University
GitHub: [singhm8755](https://github.com/singhm8755)