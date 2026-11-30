import os
import re
import sqlite3
import urllib.request
import json
import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(override=True)

DB_PATH = os.path.join("data", "retail_analytics.db")
GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
]


def get_gemini_client() -> genai.Client:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing. Add it to your .env file.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=25000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def call_llm_with_fallback(prompt: str, system_instruction: str = "") -> str:
    """Tries fast Gemini models in order; falls back to local Ollama llama3:8b if cloud is busy."""
    client = get_gemini_client()
    last_error = None

    for model_id in GEMINI_MODELS:
        try:
            config_args = {}
            if system_instruction:
                config_args["system_instruction"] = system_instruction
            if "3.8" in model_id:
                config_args["thinking_config"] = types.ThinkingConfig(thinking_level="LOW")

            response = client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=types.GenerateContentConfig(**config_args),
            )
            if response and response.text:
                return response.text.strip()
        except Exception as exc:
            last_error = exc
            print(f"   [Fallback] {model_id} busy/timeout, switching model...", flush=True)

    # Local Ollama fallback (offline resilience on your Lenovo laptop)
    try:
        full_prompt = f"{system_instruction}\n\n{prompt}".strip()
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=json.dumps({"model": "llama3:8b", "prompt": full_prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print("   [Fallback] Answered via local Ollama llama3:8b", flush=True)
            return data.get("response", "").strip()
    except Exception:
        raise RuntimeError(f"All Gemini models busy and local Ollama not running. Last error: {last_error}")


def get_database_schema(db_path: str = DB_PATH) -> str:
    """Extracts table DDL and sample rows so the LLM writes accurate SQLite queries."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    tables = cursor.fetchall()

    schema_parts = []
    for table_name, create_sql in tables:
        sample_df = pd.read_sql_query(f"SELECT * FROM {table_name} LIMIT 2;", conn)
        schema_parts.append(
            f"--- TABLE: {table_name} ---\n"
            f"{create_sql};\n"
            f"Sample rows:\n{sample_df.to_string(index=False)}"
        )

    conn.close()
    return "\n\n".join(schema_parts)


def clean_sql_output(raw_text: str) -> str:
    """Removes markdown code fences if present."""
    return re.sub(r"```sql\s*|```", "", raw_text, flags=re.IGNORECASE).strip()


def validate_read_only_sql(sql_query: str) -> tuple[bool, str]:
    """Enforces strict read-only access (SELECT / WITH only) and blocks destructive keywords."""
    normalized = sql_query.strip()
    if not normalized:
        return False, "Generated SQL query is empty."

    no_comments = re.sub(r"--.*?$|/\*.*?\*/", "", normalized, flags=re.MULTILINE | re.DOTALL).strip()
    statements = [s.strip() for s in no_comments.split(";") if s.strip()]
    if len(statements) > 1:
        return False, "Security Block: Multiple SQL statements are not permitted."

    first_word = statements[0].split()[0].upper()
    if first_word not in {"SELECT", "WITH"}:
        return False, f"Security Block: Only SELECT queries are allowed (detected '{first_word}')."

    forbidden_pattern = r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|REPLACE|CREATE|ATTACH|DETACH|PRAGMA|VACUUM)\b"
    match = re.search(forbidden_pattern, statements[0], flags=re.IGNORECASE)
    if match:
        return False, f"Security Block: Forbidden keyword '{match.group(0).upper()}' detected."

    return True, "Valid read-only query."


def generate_sql_from_question(question: str, schema: str, error_context: str = "") -> str:
    """Converts a natural-language business question into SQLite SQL."""
    system_instruction = (
        "You are an expert SQLite Data Analyst. Convert the user's business question into a single, "
        "accurate, read-only SQLite SELECT query using ONLY the provided schema.\n"
        "Rules:\n"
        "1. Return ONLY raw SQL—no markdown fences, no explanations.\n"
        "2. Use SQLite date functions like strftime('%Y-%m', order_date) for monthly trends.\n"
        "3. Use clear column aliases (e.g., total_revenue, profit_margin_pct).\n"
        "4. Exclude 'Cancelled' orders when calculating net sales unless the user asks about cancellations.\n"
        "5. Limit large raw listings to 100 rows unless aggregated."
    )

    prompt = f"Database Schema:\n{schema}\n\nBusiness Question: {question}"
    if error_context:
        prompt += f"\n\nPrevious SQL attempt failed with this SQLite error. Fix it:\n{error_context}"

    raw_sql = call_llm_with_fallback(prompt, system_instruction)
    return clean_sql_output(raw_sql)


def generate_executive_summary(question: str, sql_query: str, df: pd.DataFrame) -> str:
    """Generates a concise 2-3 sentence business insight from the query result."""
    if df.empty:
        return "No records matched your question criteria."

    preview = df.head(15).to_string(index=False)
    prompt = (
        f"Business Question: {question}\n"
        f"SQL Executed: {sql_query}\n"
        f"Query Result (top rows):\n{preview}\n\n"
        "Write a crisp 2-3 sentence executive summary highlighting the key numbers, top/bottom performers, "
        "and actionable takeaway. Currency is in INR (₹)."
    )
    return call_llm_with_fallback(prompt)


def ask_database(question: str, db_path: str = DB_PATH) -> dict:
    """End-to-end pipeline: NL -> SQL -> Guardrail Check -> Execute (with 1 auto-retry) -> Summary."""
    print("1/3 Reading database schema...", flush=True)
    schema = get_database_schema(db_path)
    error_context = ""

    for attempt in range(2):
        print(f"2/3 Generating SQL (attempt {attempt + 1})...", flush=True)
        sql_query = generate_sql_from_question(question, schema, error_context)
        is_safe, reason = validate_read_only_sql(sql_query)
        if not is_safe:
            return {"success": False, "error": reason, "sql": sql_query, "df": pd.DataFrame(), "summary": ""}

        try:
            conn = sqlite3.connect(db_path)
            df = pd.read_sql_query(sql_query, conn)
            conn.close()
            print("3/3 Generating executive summary...", flush=True)
            summary = generate_executive_summary(question, sql_query, df)
            return {"success": True, "error": "", "sql": sql_query, "df": df, "summary": summary}
        except Exception as exc:
            error_context = f"SQL: {sql_query}\nError: {str(exc)}"
            if attempt == 1:
                return {"success": False, "error": f"SQL Execution Error: {exc}", "sql": sql_query, "df": pd.DataFrame(), "summary": ""}


if __name__ == "__main__":
    test_q = "Which region generated the highest total revenue and profit?"
    result = ask_database(test_q)
    if result["success"]:
        print("\nSQL:\n", result["sql"])
        print("\nData:\n", result["df"])
        print("\nSummary:\n", result["summary"])
    else:
        print("\nError:\n", result["error"])