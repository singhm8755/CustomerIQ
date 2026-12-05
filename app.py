"""CustomerIQ: an end-to-end customer analytics app (Streamlit)."""
import os
import sqlite3
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from src.ask_data import ask

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "app_data" / "app.db"

st.set_page_config(page_title="CustomerIQ", page_icon="📊", layout="wide")


@st.cache_data
def load(table):
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as conn:
        return pd.read_sql(f"SELECT * FROM {table}", conn)


customers = load("customer_value")
kpis = load("kpis").iloc[0]

st.title("📊 CustomerIQ")
st.caption(
    "From raw transactions to customer insights. Built on dunnhumby's Complete Journey "
    "data: 2,500 households, 2 years of grocery shopping. Money is in US dollars."
)

tabs = st.tabs(["Overview", "Segments", "Action list", "Customer lookup",
                "Forecast", "Campaigns", "Ask your data"])

# ---------- Overview ----------
with tabs[0]:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Customers", f"{int(kpis['customers']):,}")
    c2.metric("Grocery revenue", f"${kpis['revenue'] / 1e6:.2f}M")
    c3.metric("Shopping trips", f"{int(kpis['trips']):,}")
    c4.metric("Average basket", f"${kpis['avg_basket_value']:.2f}")

    left, right = st.columns(2)
    with left:
        st.subheader("Revenue by department (top 10)")
        dept = load("department_revenue").head(10)
        chart = alt.Chart(dept).mark_bar().encode(
            x=alt.X("revenue:Q", title="Revenue ($)"),
            y=alt.Y("department:N", sort="-x", title=None),
            tooltip=["department", alt.Tooltip("revenue:Q", format="$,.0f")],
        )
        st.altair_chart(chart)
    with right:
        st.subheader("Shopping trips by hour of day")
        st.bar_chart(load("hourly_trips").set_index("hour")["trips"])
    st.caption("Fuel and miscellaneous transactions are excluded, so figures reflect grocery behaviour.")

# ---------- Segments ----------
with tabs[1]:
    st.subheader("Four customer segments (RFM + K-means)")
    seg = customers.groupby("segment_name").agg(
        customers=("household_key", "count"),
        median_spend_per_week=("spend_per_week", "median"),
        annual_value=("annual_value", "sum"),
        median_cvs=("cvs", "median"),
    )
    seg["share_of_value"] = seg["annual_value"] / seg["annual_value"].sum()
    seg = seg.sort_values("annual_value", ascending=False).reset_index()
    st.dataframe(
        seg,
        hide_index=True,
        column_config={
            "segment_name": "Segment",
            "customers": "Customers",
            "median_spend_per_week": st.column_config.NumberColumn("Median spend / week", format="$%.2f"),
            "annual_value": st.column_config.NumberColumn("Annual value", format="$%.0f"),
            "share_of_value": st.column_config.ProgressColumn("Share of value", format="percent", min_value=0, max_value=1),
            "median_cvs": st.column_config.NumberColumn("Median CVS"),
        },
    )
    st.markdown(
        "- **Champions:** shop about twice a week; protect and reward them.\n"
        "- **Regulars:** steady weekly shoppers; the biggest value at risk.\n"
        "- **Light shoppers:** visit often but spend little; grow their baskets.\n"
        "- **Lapsing:** rarely seen; low-cost reminders only."
    )

# ---------- Action list ----------
with tabs[2]:
    st.subheader("Who to contact first")
    counts = customers["action"].value_counts()
    cols = st.columns(4)
    for col, name in zip(cols, ["Save now", "Reward", "Grow", "Low-cost reminder"]):
        col.metric(name, f"{counts.get(name, 0):,}")

    save = customers[customers["action"] == "Save now"].sort_values("revenue_at_risk", ascending=False)
    st.metric("Annual value of 'Save now' customers", f"${save['annual_value'].sum():,.0f}")
    st.dataframe(
        save[["household_key", "segment_name", "annual_value", "churn_risk", "cvs", "revenue_at_risk"]],
        hide_index=True,
        column_config={
            "household_key": st.column_config.NumberColumn("Customer", format="%d"),
            "segment_name": "Segment",
            "annual_value": st.column_config.NumberColumn("Annual value", format="$%.0f"),
            "churn_risk": st.column_config.NumberColumn("Churn risk score", format="%.2f"),
            "cvs": "CVS",
            "revenue_at_risk": st.column_config.NumberColumn("Revenue at risk", format="$%.0f"),
        },
    )
    st.download_button("Download call list (CSV)", save.to_csv(index=False), "save_now_call_list.csv", "text/csv")
    st.caption("Churn risk scores rank customers; they are not calibrated probabilities.")

# ---------- Customer lookup ----------
with tabs[3]:
    st.subheader("Look up a customer")
    customer_id = st.number_input("Customer ID (1-2500)", min_value=1, max_value=2500, value=232, step=1)
    row = customers[customers["household_key"] == customer_id]
    if row.empty:
        st.warning("No customer with that ID.")
    else:
        r = row.iloc[0]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Customer Value Score", f"{int(r['cvs'])}", r["cvs_band"])
        c2.metric("12-month CLV", f"${r['clv_12m']:,.0f}")
        c3.metric("Annual value", f"${r['annual_value']:,.0f}")
        c4.metric("Churn risk score", f"{r['churn_risk']:.2f}")
        st.info(f"**Segment:** {r['segment_name']}  ·  **Recommended action:** {r['action']}")

# ---------- Forecast ----------
with tabs[4]:
    st.subheader("Weekly grocery revenue and 12-week forecast")
    weekly = load("weekly_revenue").set_index("WEEK_NO")["revenue"].rename("Actual")
    forecast = load("revenue_forecast").set_index("WEEK_NO")["forecast"].rename("Forecast")
    st.line_chart(pd.concat([weekly, forecast], axis=1))
    st.metric("Forecast per week (weeks 102-113)", f"${forecast.iloc[0]:,.0f}")
    st.caption(
        "4-week moving average. It matched Holt's exponential smoothing and a naive forecast "
        "(all about 7% error), so the simplest model was chosen. Weeks 1-16 (ramp-up) and the "
        "partial week 102 are excluded."
    )

# ---------- Campaigns ----------
with tabs[5]:
    st.subheader("Did the marketing campaigns work?")
    camp = load("campaign_results")
    camp["verdict"] = camp["p_value"].apply(lambda p: "Worked" if p < 0.05 else "Not proven")
    st.dataframe(
        camp,
        hide_index=True,
        column_config={
            "campaign": "Campaign",
            "receivers": "Receivers",
            "effect_per_week": st.column_config.NumberColumn("Effect per customer per week", format="$%.2f"),
            "p_value": st.column_config.NumberColumn("p-value", format="%.3f"),
            "verdict": "Verdict",
        },
    )
    st.caption(
        "Difference-in-differences with Welch's t-test. Receivers were hand-picked high spenders, "
        "so comparing groups directly would overstate the effect about 14 times."
    )

# ---------- Ask your data ----------
with tabs[6]:
    st.subheader("Ask your data in plain English")
    st.caption("An AI writes the SQL; it runs on a read-only database. Scored 18/18 on a test benchmark.")
    examples = [
        "Which 10 customers have the most revenue at risk?",
        "How many customers are in each segment?",
        "Which department brings in the most revenue?",
        "What is the average Customer Value Score of each segment?",
    ]
    question = st.text_input("Your question", placeholder=examples[0])
    st.caption("Try: " + " · ".join(examples))
    if question:
        if not os.getenv("GROQ_API_KEY"):
            st.error("The AI feature needs a GROQ_API_KEY to be set.")
        else:
            with st.spinner("Thinking..."):
                try:
                    sql, result = ask(question)
                except Exception as error:
                    sql, result = None, None
                    st.error(f"Something went wrong: {error}")
            if sql:
                with st.expander("SQL the AI wrote"):
                    st.code(sql, language="sql")
                if result is None:
                    st.warning("That query was blocked by the safety check.")
                else:
                    st.dataframe(result, hide_index=True)