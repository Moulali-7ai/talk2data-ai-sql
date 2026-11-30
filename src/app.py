import os
import sqlite3
import pandas as pd
import streamlit as st
from src.db_setup import create_database, DB_PATH
from src.sql_engine import ask_database, get_database_schema
from src.visualizer import build_auto_chart

st.set_page_config(
    page_title="Talk2Data | AI SQL & Auto-BI Assistant",
    page_icon="📊",
    layout="wide",
)

# Ensure database exists (helpful when deploying fresh to Streamlit Cloud)
if not os.path.exists(DB_PATH):
    create_database()

# Custom Dark-Accent Styling
st.markdown("""
<style>
    .stApp {
        background-color: #0E1117;
        color: #FAFAFA;
    }
    .insight-box {
        background-color: #161B22;
        border-left: 4px solid #00D4FF;
        padding: 16px 20px;
        border-radius: 8px;
        margin-bottom: 16px;
        font-size: 1.05rem;
        line-height: 1.6;
    }
    .kpi-card {
        background-color: #161B22;
        border: 1px solid #30363D;
        padding: 14px;
        border-radius: 8px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_overview_kpis() -> dict:
    conn = sqlite3.connect(DB_PATH)
    kpi_query = """
    SELECT
        COUNT(DISTINCT o.order_id) AS total_orders,
        ROUND(SUM(oi.total_revenue), 0) AS total_revenue,
        ROUND(SUM(oi.total_profit), 0) AS total_profit,
        ROUND(100.0 * SUM(CASE WHEN o.order_status = 'Returned' THEN 1 ELSE 0 END) / COUNT(DISTINCT o.order_id), 1) AS return_rate
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status != 'Cancelled';
    """
    row = pd.read_sql_query(kpi_query, conn).iloc[0].to_dict()
    conn.close()
    return row


# Sidebar: Schema Explorer & Sample Questions
with st.sidebar:
    st.title("📊 Talk2Data")
    st.caption("Natural Language to SQL & Auto-BI Engine")
    st.divider()

    st.subheader("💡 Try Executive Questions")
    sample_questions = [
        "Which region generated the highest total revenue and profit?",
        "Show monthly revenue and profit trend across 2025 and 2026.",
        "Compare total revenue, profit, and profit margin % by product category.",
        "Which top 5 cities have the highest order revenue?",
        "What is the return count and lost profit by ship mode?",
        "Compare revenue across Consumer, Corporate, and Small Business segments.",
    ]
    for q in sample_questions:
        if st.button(q, use_container_width=True):
            st.session_state["selected_question"] = q

    st.divider()
    with st.expander("🗄️ View Database Schema (4 Tables)"):
        st.code(get_database_schema(), language="sql")

    with st.expander("🛡️ Security Guardrails"):
        st.markdown(
            "- **Read-Only Enforcement:** Blocks `DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, and stacked queries.\n"
            "- **Auto-Retry Loop:** Self-corrects SQLite syntax errors automatically.\n"
            "- **Multi-Model Failover:** Switches across Gemini models with local Ollama fallback."
        )


# Main Header & Top KPI Strip
st.title("Talk2Data — AI Self-Service BI Assistant")
st.caption("Ask plain-English business questions over a normalized 4-table Retail Analytics database.")

kpis = load_overview_kpis()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Active Orders", f"{int(kpis['total_orders']):,}")
c2.metric("Net Revenue", f"₹{kpis['total_revenue']:,.0f}")
c3.metric("Net Profit", f"₹{kpis['total_profit']:,.0f}")
c4.metric("Order Return Rate", f"{kpis['return_rate']}%")

st.divider()

# Query Input Form
default_q = st.session_state.get("selected_question", "Compare total revenue and profit by product category.")
with st.form(key="query_form"):
    user_question = st.text_input(
        "Ask a question about sales, profit, regions, products, or returns:",
        value=default_q,
        placeholder="e.g., Which products have the highest profit margin in Hyderabad?",
    )
    submitted = st.form_submit_button("Analyze Data 🚀", type="primary")

if submitted and user_question.strip():
    with st.spinner("Translating question to SQL, validating guardrails, and building insights..."):
        result = ask_database(user_question.strip())

    if not result["success"]:
        st.error(result["error"])
        if result["sql"]:
            with st.expander("Inspect Blocked / Failed SQL"):
                st.code(result["sql"], language="sql")
    else:
        # 1. Executive Summary Card
        st.subheader("Executive Insight")
        st.markdown(f"<div class='insight-box'>{result['summary']}</div>", unsafe_allow_html=True)

        # 2. Auto-Generated Chart + Data Table
        df = result["df"]
        fig = build_auto_chart(df, user_question)

        tab_visual, tab_data, tab_sql = st.tabs(["📈 Auto-Visualization", "📋 Query Results Table", "🔍 Generated SQL"])

        with tab_visual:
            if fig is not None:
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Single-row KPI result — view exact figures in the Query Results Table tab.")
                st.dataframe(df, use_container_width=True)

        with tab_data:
            st.dataframe(df, use_container_width=True)
            csv_bytes = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Download Results as CSV",
                data=csv_bytes,
                file_name="talk2data_export.csv",
                mime="text/csv",
            )

        with tab_sql:
            st.code(result["sql"], language="sql")