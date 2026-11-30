# Talk2Data — AI-Powered Self-Service BI & Text-to-SQL Assistant

**Talk2Data** eliminates ad-hoc SQL bottlenecks for business teams by translating plain-English questions into validated, read-only SQLite queries, generating interactive Plotly visualizations, and summarizing key takeaways in INR.

## Architecture & Key Engineering Highlights
- **4-Table Normalized Relational Schema (`src/db_setup.py`):** Models `customers`, `products`, `orders`, and `order_items` with enforced foreign keys, indexes, and 2,500+ multi-item retail transactions across 2025–2026.
- **Dynamic Schema Extraction (`src/sql_engine.py`):** Reads live DDL definitions and sample rows from `sqlite_master` so the LLM writes accurate joins and aggregations without schema hallucination.
- **Strict Read-Only Guardrail Layer:** Strips SQL comments, blocks multi-statement stacking, enforces `SELECT` / `WITH` entrypoints, and rejects destructive keywords (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `PRAGMA`, `ATTACH`).
- **Self-Healing Query Execution & Multi-Model Failover:** Automatically feeds SQLite execution errors back to the LLM for 1-step self-correction, and fails over across Gemini models (`gemini-3.8-flash` -> `gemini-3.5-flash-lite`) with local Ollama (`llama3:8b`) resilience.
- **Type-Aware Auto-Visualization (`src/visualizer.py`):** Inspects query output columns (`datetime/month`, `categorical`, `numeric`) to dynamically render Plotly time-series line charts, grouped bar charts, or scatter plots.

## Tech Stack
- **Language & Data:** Python 3.14, SQLite, Pandas, NumPy
- **AI & Orchestration:** Google GenAI SDK (`google-genai`), Prompt Engineering, Read-Only SQL Guardrails
- **Frontend & Visualization:** Streamlit, Plotly Express

## Local Setup
1. Clone the repository and create a virtual environment:
   `git clone https://github.com/Moulali-7ai/talk2data-ai-sql.git`
2. Install dependencies:
   `pip install -r requirements.txt`
3. Build the database and run the app:
   `python src/db_setup.py`
   `streamlit run app.py`
