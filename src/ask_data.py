"""Ask-your-data: turns plain-English questions into safe, read-only SQL."""
import os
import re
import sqlite3
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from groq import Groq

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

MODEL = "openai/gpt-oss-120b"
DB_PATH = ROOT / "app_data" / "app.db"

SCHEMA = """
You write SQLite queries for a retail customer analytics database (dunnhumby Complete Journey).
Money is in US dollars. There are no real calendar dates: WEEK_NO runs 1-102.

Tables:
1. customer_value - one row per household (2,500 rows).
   Columns: household_key, segment_name ('Champions','Regulars','Light shoppers','Lapsing'),
   spend_per_week, annual_value, clv_12m (predicted 12-month value), churn_risk (0-1, higher = riskier),
   cvs (Customer Value Score 300-900), cvs_band ('Poor','Fair','Good','Excellent'),
   action ('Save now','Reward','Grow','Low-cost reminder'), revenue_at_risk.
2. kpis - one row. Columns: customers, revenue, trips, avg_basket_value.
3. department_revenue - columns: department, revenue, customers.
4. hourly_trips - columns: hour (0-23), trips.
5. weekly_revenue - columns: WEEK_NO, revenue (weeks 17-101).
6. revenue_forecast - columns: WEEK_NO, forecast.
7. campaign_results - columns: campaign, receivers, effect_per_week, p_value.

Rules:
- Return ONLY one SQLite SELECT query. No explanation, no markdown, no semicolon at the end.
- Add LIMIT 50 unless the question asks for a single number.
- Never use INSERT, UPDATE, DELETE, DROP, ALTER or CREATE.
"""

BANNED = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "ATTACH", "PRAGMA"]


def get_client():
    return Groq(api_key=os.getenv("GROQ_API_KEY"))


def generate_sql(question, client=None):
    client = client or get_client()
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SCHEMA},
            {"role": "user", "content": question},
        ],
        temperature=0,
    )
    sql = response.choices[0].message.content.strip()
    return sql.replace("```sql", "").replace("```", "").strip().rstrip(";")


def is_safe(sql):
    text = sql.strip().upper()
    if not (text.startswith("SELECT") or text.startswith("WITH")):
        return False
    if ";" in text:
        return False
    return not any(re.search(rf"\b{word}\b", text) for word in BANNED)


def ask(question, client=None):
    sql = generate_sql(question, client)
    if not is_safe(sql):
        return sql, None
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as conn:
        return sql, pd.read_sql(sql, conn)