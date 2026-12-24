"""Core of the Text-to-SQL agent (extracted from agent.ipynb into a module for app.py).

All queries are executed using a read-only MySQL user.
"""
import os
import re
import time

import chromadb
import pandas as pd
import sqlglot
from chromadb.utils import embedding_functions
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlglot import exp

load_dotenv()
engine = create_engine(URL.create(
    "mysql+pymysql",
    username=os.getenv("AGENT_USER", "agent_ro"),
    password=os.getenv("AGENT_PASSWORD", "change_me_ro"),
    host=os.getenv("MYSQL_HOST", "localhost"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    database="cs205_realestate",
    query={"charset": "utf8mb4"},
), pool_pre_ping=True)

# ---------- Schema and Few-Shot Examples ----------
SCHEMA_DOCS = {
    "listings": (
        "Table listings: apartment sale listings. listing_id (PK), listing_code, "
        "location_id (FK locations), complex_id (FK residential_complexes), rooms (number of rooms), "
        "area (m2), floor, total_floors, price_usd (price in USD), "
        "house_type (building material in Russian: кирпич, монолит, панель), year_built, "
        "building_series, ceiling_height, condition_state (renovation condition in Russian: "
        "евроремонт, хорошее, среднее, под самоотделку (псо), не достроено), "
        "heating (heating type in Russian: центральное, на газе, автономное, электрическое), "
        "offer_type (seller type in Russian: от собственника, от агента), "
        "mortgage, installment, photo_count, parsed_at."
    ),
    "locations": (
        "Table locations: property addresses. location_id (PK), address, "
        "district (neighborhood/microdistrict in Russian), latitude, longitude."
    ),
    "residential_complexes": (
        "Table residential_complexes: residential complexes (ЖК). complex_id (PK), name, "
        "complex_class (class in Russian: эконом, комфорт, бизнес, премиум, элит), "
        "build_status (completed, under_construction)."
    ),
    "listing_descriptions": (
        "Table listing_descriptions: full listing text. listing_id (PK, FK listings), description."
    ),
    "listing_amenities": (
        "Table listing_amenities: apartment amenities, one row per amenity. listing_id (FK listings), "
        "amenity (lowercase Russian, e.g.: кондиционер, встроенная кухня, пластиковые окна)."
    ),
    "listing_security": (
        "Table listing_security: building security features. listing_id (FK listings), "
        "security_feature (lowercase Russian, e.g.: домофон, видеонаблюдение, кодовый замок)."
    ),
    "listing_documents": (
        "Table listing_documents: legal property documents. listing_id (FK listings), "
        "document_type (lowercase Russian, e.g.: красная книга, технический паспорт, "
        "договор долевого участия, договор купли-продажи)."
    ),
    "v_listings": (
        "VIEW v_listings: denormalized listings joined with district and complex info, suitable for most queries. "
        "Columns: listing_id, listing_code, district, address, complex_name, complex_class, build_status, "
        "rooms, area, floor, total_floors, price_usd, price_per_m2 (price per square meter), "
        "house_type, year_built, condition_state, offer_type."
    ),
    "v_district_prices": (
        "VIEW v_district_prices: average prices by district (districts with at least 20 listings). "
        "Columns: district, listings_count, avg_price_per_m2, avg_price_usd."
    ),
    "v_complex_class_prices": (
        "VIEW v_complex_class_prices: prices grouped by residential complex class and build status. "
        "Columns: complex_class, build_status, listings_count, avg_price_per_m2."
    ),
}

CLEAN = "price_per_m2 BETWEEN 200 AND 10000"
EXAMPLES = [
    ("Which districts have the highest price per square meter?",
     "SELECT district, listings_count, avg_price_per_m2 FROM v_district_prices ORDER BY avg_price_per_m2 DESC LIMIT 10"),
    ("Find 2-room apartments under 80000 USD priced below the district average",
     f"WITH m AS (SELECT district, condition_state, AVG(price_per_m2) AS avg_m2 FROM v_listings WHERE rooms = 2 AND {CLEAN} GROUP BY district, condition_state HAVING COUNT(*) >= 10) SELECT v.listing_code, v.district, v.condition_state, v.price_usd, v.price_per_m2, ROUND(m.avg_m2) AS market_avg_m2 FROM v_listings v JOIN m ON m.district = v.district AND m.condition_state = v.condition_state WHERE v.rooms = 2 AND v.price_usd <= 80000 AND v.{CLEAN} AND v.price_per_m2 < m.avg_m2 ORDER BY v.price_per_m2 / m.avg_m2 LIMIT 20"),
    ("How does renovation condition affect price per square meter?",
     f"SELECT condition_state, COUNT(*) AS cnt, ROUND(AVG(price_per_m2)) AS avg_m2 FROM v_listings WHERE condition_state IS NOT NULL AND {CLEAN} GROUP BY condition_state ORDER BY avg_m2 DESC"),
    ("Compare prices across residential complex classes",
     "SELECT complex_class, build_status, listings_count, avg_price_per_m2 FROM v_complex_class_prices ORDER BY avg_price_per_m2 DESC"),
    ("How many apartments are sold by owners vs agents?",
     "SELECT offer_type, COUNT(*) AS cnt FROM listings GROUP BY offer_type ORDER BY cnt DESC"),
    ("How many apartments have a red book (красная книга)?",
     "SELECT COUNT(DISTINCT listing_id) AS cnt FROM listing_documents WHERE document_type = 'красная книга'"),
    ("What are the most common apartment amenities?",
     "SELECT amenity, COUNT(*) AS cnt FROM listing_amenities GROUP BY amenity ORDER BY cnt DESC LIMIT 10"),
    ("Are apartments with CCTV (видеонаблюдение) more expensive?",
     f"SELECT CASE WHEN s.listing_id IS NULL THEN 'not specified' ELSE 'available' END AS cctv, COUNT(*) AS cnt, ROUND(AVG(v.price_per_m2)) AS avg_m2 FROM v_listings v LEFT JOIN listing_security s ON s.listing_id = v.listing_id AND s.security_feature = 'видеонаблюдение' WHERE v.{CLEAN} GROUP BY cctv"),
    ("Average apartment price by number of rooms",
     "SELECT rooms, COUNT(*) AS cnt, ROUND(AVG(price_usd)) AS avg_price FROM listings WHERE rooms IS NOT NULL GROUP BY rooms ORDER BY rooms"),
    ("Which residential complexes have the most listings?",
     "SELECT c.name, COUNT(*) AS cnt FROM listings l JOIN residential_complexes c ON c.complex_id = l.complex_id GROUP BY c.complex_id, c.name ORDER BY cnt DESC LIMIT 10"),
]

# ---------- ChromaDB ----------
schema_col = None
example_col = None


def get_embedder():
    """Multilingual embedding model (downloaded on first run)."""
    return embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name="paraphrase-multilingual-MiniLM-L12-v2"
    )


def init_index(embedder=None, path="./chroma_db"):
    """Creates (or updates) ChromaDB collections for schema docs and SQL examples. Call once."""
    global schema_col, example_col
    embedder = embedder or get_embedder()
    client = chromadb.PersistentClient(path=path)

    def build(name, ids, documents, metadatas):
        col = client.get_or_create_collection(
            name,
            embedding_function=embedder,
            metadata={"hnsw:space": "cosine"},
        )
        col.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return col

    schema_col = build(
        "schema_docs",
        list(SCHEMA_DOCS),
        list(SCHEMA_DOCS.values()),
        [{"object": n, "type": "view" if n.startswith("v_") else "table"} for n in SCHEMA_DOCS],
    )
    example_col = build(
        "sql_examples",
        [f"ex{i}" for i in range(len(EXAMPLES))],
        [q for q, _ in EXAMPLES],
        [{"sql": s} for _, s in EXAMPLES],
    )


# ---------- LLM ----------
DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash-lite",
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-6-luna",
    "groq": "openai/gpt-oss-120b",   # free tier on Groq
    "xai": "grok-4.3",               # Grok by xAI (paid)
}

# Providers with OpenAI-compatible API: (base_url, env_key_name)
OPENAI_COMPAT = {
    "openai": (None, "OPENAI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "xai": ("https://api.x.ai/v1", "XAI_API_KEY"),
}


def _with_retry(fn, tries=4):
    """Retries on rate limits (429) or temporary overload (503)."""
    for i in range(tries):
        try:
            return fn()
        except Exception as err:
            msg = str(err).lower()
            transient = any(k in msg for k in ("429", "rate limit", "rate_limit", "503", "unavailable"))
            if i == tries - 1 or not transient:
                raise
            time.sleep(5 * (i + 1))


def call_llm(system: str, user: str) -> str:
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    if provider not in DEFAULT_MODELS:
        raise ValueError("LLM_PROVIDER must be one of: gemini, anthropic, openai, groq, or xai")
    model = os.getenv("LLM_MODEL") or DEFAULT_MODELS[provider]

    if provider in OPENAI_COMPAT:
        from openai import OpenAI
        base_url, key_var = OPENAI_COMPAT[provider]
        client = OpenAI(base_url=base_url, api_key=os.getenv(key_var))
        resp = _with_retry(lambda: client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        ))
        return resp.choices[0].message.content or ""

    if provider == "anthropic":
        import anthropic
        msg = _with_retry(lambda: anthropic.Anthropic().messages.create(
            model=model,
            max_tokens=4000,
            system=system,
            messages=[{"role": "user", "content": user}],
        ))
        return "".join(b.text for b in msg.content if b.type == "text")

    from google import genai
    client = genai.Client()
    return _with_retry(lambda: client.models.generate_content(
        model=model,
        contents=user,
        config={"system_instruction": system},
    ).text)


# ---------- Agent ----------
def retrieve(question, k_schema=4, k_examples=3):
    if schema_col is None or example_col is None:
        init_index()
    s = schema_col.query(query_texts=[question], n_results=k_schema)
    e = example_col.query(query_texts=[question], n_results=k_examples)
    # v_listings is needed for most questions, so always include it in context
    docs = dict(zip(s["ids"][0], s["documents"][0]))
    docs.setdefault("v_listings", SCHEMA_DOCS["v_listings"])
    examples = [(q, m["sql"]) for q, m in zip(e["documents"][0], e["metadatas"][0])]
    return docs, examples


def extract_sql(answer: str) -> str:
    block = re.search(r"```(?:sql)?\s*(.*?)```", answer, re.S | re.I)
    return (block.group(1) if block else answer).strip().rstrip(";").strip()


FORBIDDEN_FUNCS = {"sleep", "benchmark", "load_file", "get_lock"}


def validate_sql(sql: str) -> str:
    statements = [s for s in sqlglot.parse(sql, read="mysql") if s is not None]
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise ValueError("Only a single SELECT query is allowed")
    tree = statements[0]
    if tree.find(exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Into, exp.Lock):
        raise ValueError("Query attempts to modify data or lock rows")
    names = {str(f.this).lower() for f in tree.find_all(exp.Anonymous)}
    if names & FORBIDDEN_FUNCS:
        raise ValueError("Forbidden SQL function used")
    allowed = set(SCHEMA_DOCS) | {c.alias_or_name for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.name not in allowed or table.db not in ("", "cs205_realestate"):
            raise ValueError(f"Disallowed or unknown table: {table.sql()}")
    return sql


def run_query(sql: str, max_rows: int = 200) -> pd.DataFrame:
    with engine.connect() as conn:
        try:  # query timeout supported in MySQL 8
            conn.execute(text("SET SESSION max_execution_time = 10000"))
        except Exception:
            pass
        result = conn.exec_driver_sql(sql.replace("%", "%%"))
        return pd.DataFrame(result.fetchmany(max_rows), columns=list(result.keys()))


SYSTEM_SQL = (
    "You write SQL queries for MySQL 8. Use only the tables and columns provided in the context. "
    "Return exactly one SELECT query without any explanation or markdown commentary. "
    "Note that string values stored in the database are in Russian (and lowercase for amenities, "
    "security features, and documents) — filter using the exact Russian values shown in the schema/examples. "
    "When computing average price per square meter, filter out outliers using: "
    "price_per_m2 BETWEEN 200 AND 10000. "
    "Evaluate whether an apartment is a good deal relative to the same district, room count, and renovation condition."
)


def ask(question: str, explain: bool = True) -> dict:
    docs, examples = retrieve(question)
    context = "SCHEMA:\n" + "\n".join(docs.values())
    context += "\n\nEXAMPLES:\n" + "\n".join(f"Question: {q}\nSQL: {s}" for q, s in examples)
    prompt = f"{context}\n\nQuestion: {question}\nSQL:"

    for attempt in range(2):  # second attempt receives the validation/execution error
        sql = extract_sql(call_llm(SYSTEM_SQL, prompt))
        try:
            data = run_query(validate_sql(sql))
            break
        except Exception as err:
            if attempt:
                raise
            prompt += f"\n{sql}\nError: {err}\nCorrected SQL:"

    note = ""
    if explain:
        note = call_llm(
            "Briefly (2-3 sentences) answer the user's question in English based strictly on the query results. Do not invent numbers.",
            f"Question: {question}\nFirst rows of result:\n{data.head(20).to_string(index=False)}",
        )
    return {"sql": sql, "data": data, "explanation": note}