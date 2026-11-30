import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def build_auto_chart(df: pd.DataFrame, question: str) -> go.Figure | None:
    """Automatically selects and builds an interactive Plotly chart based on result column types."""
    if df is None or df.empty or len(df) < 2 or len(df.columns) < 2:
        return None

    # Identify numeric vs non-numeric columns
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    # Exclude ID columns from charting
    numeric_cols = [c for c in numeric_cols if not c.lower().endswith("_id") and c.lower() != "id"]
    categorical_cols = [c for c in df.columns if c not in numeric_cols and not c.lower().endswith("_id")]

    if not numeric_cols:
        return None

    # Check if the first categorical column represents time (month, date, year, quarter)
    time_keywords = ("date", "month", "year", "quarter", "week", "day")
    time_col = next((c for c in categorical_cols if any(k in c.lower() for k in time_keywords)), None)

    chart_title = question[:75] + ("..." if len(question) > 75 else "")

    # Case 1: Time-Series Trend -> Line Chart
    if time_col:
        df_sorted = df.sort_values(by=time_col)
        y_cols = numeric_cols[:2]  # Plot up to 2 metrics (e.g., revenue & profit)
        fig = px.line(
            df_sorted,
            x=time_col,
            y=y_cols,
            markers=True,
            title=chart_title,
            template="plotly_dark",
        )
        fig.update_layout(hovermode="x unified", legend_title_text="Metric")
        return fig

    # Case 2: Categorical Breakdown -> Bar Chart (Grouped if 2 numeric metrics)
    if categorical_cols:
        x_col = categorical_cols[0]
        plot_df = df.head(15)  # Keep charts readable for top 15 categories
        y_cols = numeric_cols[:2]

        fig = px.bar(
            plot_df,
            x=x_col,
            y=y_cols,
            barmode="group",
            text_auto=".2s",
            title=chart_title,
            template="plotly_dark",
        )
        fig.update_layout(xaxis_tickangle=-25, legend_title_text="Metric")
        return fig

    # Case 3: Purely Two Numeric Columns -> Scatter Plot
    if len(numeric_cols) >= 2:
        fig = px.scatter(
            df.head(100),
            x=numeric_cols[0],
            y=numeric_cols[1],
            title=chart_title,
            template="plotly_dark",
        )
        return fig

    return None
