"""Web interface: AI SQL agent, price fairness audit, and district price map.

Run:  streamlit run app.py
"""
import os

import pandas as pd
import streamlit as st
from sqlalchemy import text

import agent_core as core
import audit
import charts
import ui

st.set_page_config(page_title="Bishkek Apartment Market", page_icon="🏙️", layout="wide")
ui.inject_css()

EXAMPLE_QUESTIONS = [
    ("Cheapest districts", "Name the 5 cheapest districts by price per square meter"),
    ("Common amenities", "What amenities appear most frequently?"),
    ("Price by rooms", "Average apartment price by number of rooms"),
    ("With Red Book", "How many apartments have a Red Book (красная книга)?"),
    ("Complex classes", "Compare prices across residential complex classes"),
]
PROVIDERS = ["gemini", "groq", "anthropic", "openai", "xai"]
ANY = "any"

RU_TO_EN = {
    "any": "Any",
    "евроремонт": "Euro renovation",
    "хорошее": "Good",
    "среднее": "Average",
    "под самоотделку (псо)": "Shell & core (PSO)",
    "не достроено": "Under construction",
    "кирпич": "Brick",
    "монолит": "Monolithic",
    "панель": "Panel",
    "дерево": "Wood",
}


def fmt_val(val: str) -> str:
    return RU_TO_EN.get(val, val)


def spaced(n) -> str:
    return f"{int(n):,}".replace(",", " ")


# ---------- cached data ----------
@st.cache_resource(show_spinner="Building schema index in ChromaDB (downloading embedding model on first run)...")
def get_index():
    core.init_index()
    return True


@st.cache_data(ttl=3600)
def load_filters():
    sql = """
        SELECT loc.district, l.condition_state, l.house_type
        FROM listings l JOIN locations loc ON loc.location_id = l.location_id
        WHERE loc.address LIKE 'Бишкек%'
    """
    with core.engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)
    counts = df["district"].value_counts()
    return (sorted(counts[counts >= 20].index),
            sorted(df["condition_state"].dropna().unique()),
            sorted(df["house_type"].dropna().unique()))


@st.cache_data(ttl=3600)
def load_kpis():
    sql = """
        SELECT COUNT(*) AS n, COUNT(DISTINCT loc.district) AS districts,
               ROUND(AVG(l.price_usd / l.area)) AS ppm2, ROUND(AVG(l.price_usd)) AS budget
        FROM listings l JOIN locations loc ON loc.location_id = l.location_id
        WHERE loc.address LIKE 'Бишкек%' AND l.area > 0 AND l.price_usd / l.area BETWEEN 200 AND 10000
    """
    with core.engine.connect() as conn:
        return pd.read_sql(text(sql), conn).iloc[0]


# ---------- sidebar ----------
with st.sidebar:
    st.markdown('<div class="gc-side-title">&#10022; LLM Settings</div>', unsafe_allow_html=True)
    default = os.getenv("LLM_PROVIDER", "gemini").lower()
    provider = st.selectbox("Provider", PROVIDERS, index=PROVIDERS.index(default) if default in PROVIDERS else 0,
                            help="API keys are loaded from your .env file")
    model = st.text_input("Model (optional)", value=os.getenv("LLM_MODEL", ""),
                          placeholder=core.DEFAULT_MODELS[provider])
    os.environ["LLM_PROVIDER"] = provider
    os.environ["LLM_MODEL"] = model.strip()
    map_choice = st.selectbox("Map Basemap", list(charts.MAP_STYLES),
                              help="If the map is blank, select 'No basemap': if points appear, "
                                   "the issue is only tile loading (network or blocked access).")
    map_style = charts.MAP_STYLES[map_choice]
    ui.md('<div class="gc-side-card"><b>Price Audit</b> and <b>Price Map</b> query MySQL directly '
          'without consuming LLM tokens.</div>')
    st.divider()
    st.markdown('<div class="gc-side-title">&#10022; Data Source</div>', unsafe_allow_html=True)
    ui.md('<div class="gc-side-text">Database <code>cs205_realestate</code> (house.kg snapshot, '
          'late December 2025). Figures reflect asking prices, not closed deals.</div>')

# ---------- header ----------
ui.hero("Text-to-SQL + Schema RAG · Real estate analytics",
        'Bishkek Apartment <span>Market</span>',
        "Natural-language real estate search, price fairness audit, and district price heatmap")
kpi = load_kpis()
ui.kpi_cards([
    dict(icon="building", label="Listings in Bishkek", value=spaced(kpi["n"])),
    dict(icon="pin", label="Districts & Neighborhoods", value=spaced(kpi["districts"])),
    dict(icon="dollar", label="Average Price per m²", value=f"${spaced(kpi['ppm2'])}"),
    dict(icon="wallet", label="Average Apartment Budget", value=f"${spaced(kpi['budget'])}"),
])

tab_agent, tab_audit, tab_map = st.tabs(["Ask Agent", "Price Audit", "Price Map"])

# ---------- tab 1: agent ----------
with tab_agent:
    ui.heading("Text-to-SQL Agent", "Query the Database in Plain English",
               "The agent finds relevant tables via ChromaDB, generates a safe SELECT query, and builds a chart.")
    cols = st.columns(len(EXAMPLE_QUESTIONS))
    for col, (label, example) in zip(cols, EXAMPLE_QUESTIONS):
        if col.button(label, width="stretch", key=f"ex_{label}", help=example):
            st.session_state["question"] = example
            st.session_state["run_agent"] = True

    with st.form("agent_form"):
        question = st.text_input("Your question about the real estate database", key="question",
                                 placeholder="e.g., Which 3-room apartments in the center cost less than $1,200 per m²?")
        submitted = st.form_submit_button("Ask Agent", type="primary")
    if submitted:
        st.session_state["run_agent"] = True

    if st.session_state.pop("run_agent", False) and question.strip():
        try:
            get_index()
            with st.spinner("Agent is thinking..."):
                st.session_state["agent_result"] = {"question": question, **core.ask(question)}
            st.session_state.pop("agent_error", None)
        except Exception as err:  # display error instead of crashing
            st.session_state["agent_error"] = f"{type(err).__name__}: {err}"
            st.session_state.pop("agent_result", None)

    if "agent_error" in st.session_state:
        st.error(st.session_state["agent_error"])
    result = st.session_state.get("agent_result")
    if result:
        ui.heading("Result", result["question"])
        if result["explanation"]:
            ui.answer_card(result["explanation"])
        fig, caption = charts.auto_chart(result["data"])
        if fig is not None:
            st.caption(caption)
            st.plotly_chart(fig, width="stretch")
        st.dataframe(result["data"], width="stretch", hide_index=True)
        with st.expander("Generated SQL"):
            st.code(result["sql"], language="sql")


# ---------- tab 2: price audit ----------
def fill_random_listing():
    """Fills the form with a random listing from the database for demo purposes."""
    sql = """
        SELECT loc.district, l.rooms, l.area, l.price_usd, l.condition_state, l.house_type
        FROM listings l JOIN locations loc ON loc.location_id = l.location_id
        WHERE loc.address LIKE 'Бишкек%' AND l.rooms BETWEEN 1 AND 5 AND l.area BETWEEN 20 AND 300
        ORDER BY RAND() LIMIT 200
    """
    districts, conditions, houses = load_filters()
    with core.engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)
    df = df[df["district"].isin(districts)]
    row = df.iloc[0]
    st.session_state.update(
        a_district=row["district"], a_rooms=int(row["rooms"]), a_area=float(row["area"]),
        a_price=int(row["price_usd"]),
        a_cond=row["condition_state"] if row["condition_state"] in conditions else ANY,
        a_house=row["house_type"] if row["house_type"] in houses else ANY)


with tab_audit:
    districts, conditions, houses = load_filters()
    ui.heading("Price Fairness Audit", "Overpriced or Fair?",
               "Enter apartment specs and asking price to compare against similar listings in the database.")
    st.button("Fill with a Random Listing from DB", on_click=fill_random_listing)

    left, right = st.columns([1, 2], gap="large")
    with left:
        with st.form("audit_form"):
            district = st.selectbox("District", districts, key="a_district")
            rooms = st.selectbox("Rooms", [1, 2, 3, 4, 5], index=1, key="a_rooms")
            area = st.number_input("Area, m²", min_value=10.0, max_value=500.0, value=60.0, step=1.0, key="a_area")
            condition = st.selectbox("Condition", [ANY] + list(conditions), format_func=fmt_val, key="a_cond")
            house_type = st.selectbox("Building Material", [ANY] + list(houses), format_func=fmt_val, key="a_house")
            price = st.number_input("Asking Price, $", min_value=1000, max_value=5_000_000, value=90000,
                                    step=1000, key="a_price")
            go_audit = st.form_submit_button("Check Price", type="primary")

    if go_audit:
        try:
            st.session_state["audit_result"] = audit.audit_price(
                core.engine, district=district, rooms=int(rooms), area=float(area),
                condition=None if condition == ANY else condition,
                house_type=None if house_type == ANY else house_type, asking_usd=float(price))
            st.session_state.pop("audit_error", None)
        except ValueError as err:
            st.session_state["audit_error"] = str(err)
            st.session_state.pop("audit_result", None)

    with right:
        if "audit_error" in st.session_state:
            st.warning(st.session_state["audit_error"])
        res = st.session_state.get("audit_result")
        if res is None and "audit_error" not in st.session_state:
            ui.empty_card("Fill out the form on the left and click «Check Price».")
        if res is not None:
            ui.verdict_card(res)
            ui.kpi_cards([
                dict(icon="dollar", label="Your Price per m²", value=f"${res.asking_per_m2:,.0f}"),
                dict(icon="scale", label="Comps Median per m²", value=f"${res.median_per_m2:,.0f}"),
                dict(icon="wallet", label="Fair Price", value=f"${res.fair_usd:,.0f}", accent=True,
                     sub=f"range ${res.fair_low_usd:,.0f} - ${res.fair_high_usd:,.0f}"),
            ], min_width=165)
            st.caption(f"Comparables: {res.n_comps}. Matching criteria: {res.level}. "
                       "Range: middle 50% of comparables.")
            for note in res.notes:
                st.warning(note)
            st.plotly_chart(charts.audit_histogram(res), width="stretch")
            amap = charts.audit_map(res, map_style)
            if amap is not None:
                st.caption("Where comparables are located (color: $ per m²)")
                st.plotly_chart(amap, width="stretch")
            with st.expander("Comparables Table"):
                comps = res.comps.assign(delta=(res.comps["price_per_m2"] - res.asking_per_m2).abs())
                comps = comps.sort_values("delta").drop(columns=["delta", "latitude", "longitude"]).head(50)
                st.dataframe(comps.rename(columns={
                    "listing_code": "Code", "district": "District", "address": "Address", "rooms": "Rooms",
                    "area": "m²", "floor": "Floor", "total_floors": "Floors", "price_usd": "Price, $",
                    "condition_state": "Condition", "house_type": "Material", "price_per_m2": "$ per m²"}),
                    width="stretch", hide_index=True)
            st.caption("Based on asking prices. Floor, construction year, and infrastructure are not included: "
                       "use this as a negotiation guide rather than a formal appraisal.")

# ---------- tab 3: price map ----------
with tab_map:
    districts, _, _ = load_filters()
    ui.heading("Heatmap & Points", "Price per m² by District or Listing",
               "Switch between district bubbles and individual listing points with detailed price hover tooltips.")
    c1, c2, c3, c4 = st.columns([1.5, 1.5, 1.5, 1])
    map_mode = c1.radio("View mode", ["Districts (bubbles)", "Listings (points)"], horizontal=True)
    room_filter = c2.multiselect("Rooms (empty = all)", [1, 2, 3, 4, 5])
    selected_district = c3.selectbox("District (for points)", ["Any"] + list(districts))
    min_n = c4.slider("Min listings", 5, 50, 10)

    dp = charts.district_prices(core.engine, rooms=room_filter or None, min_n=min_n)
    if map_mode == "Listings (points)":
        pts_df = charts.listing_points(core.engine, district=selected_district, rooms=room_filter or None)
        if pts_df.empty:
            ui.empty_card("No listings match the selected filters.")
        else:
            st.caption(f"Showing up to {len(pts_df)} listings on map")
            st.plotly_chart(charts.listings_map(pts_df, map_style), width="stretch")
    else:
        if dp.empty:
            ui.empty_card("No districts match this minimum listing count.")
        else:
            st.plotly_chart(charts.price_map(dp, map_style), width="stretch")

    if not dp.empty:
        top = dp.sort_values("price_per_m2", ascending=False).head(6)
        low = dp.sort_values("price_per_m2").head(6)
        top_col, low_col = st.columns(2, gap="large")
        peak = float(dp["price_per_m2"].max())
        with top_col:
            ui.ranking_card("Most Expensive", list(zip(top["district"], top["price_per_m2"], top["n"])), peak)
        with low_col:
            ui.ranking_card("Most Affordable", list(zip(low["district"], low["price_per_m2"], low["n"])), peak)

ui.md('<div class="gc-foot">&#10022; CS205 · Databases · house.kg data · asking prices, not closed deals &#10022;</div>')