"""Charts and maps: automatic chart selection for SQL results, district price map, audit charts."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from sqlalchemy import bindparam, text

NAVY, GOLD = "#0e1a30", "#e8b13c"
TONE_COLORS = {"good": "#1a9850", "ok": "#2c7fb8", "warn": "#e08a00", "bad": "#d73027"}
# Contrast palette matching Navy & Gold: from deep blue (more affordable) through gold to amber-terracotta (more expensive)
GOLD_SCALE = ["#1e3a8a", "#2c7fb8", "#e8b13c", "#d97706", "#7a2e0e"]

# shared chart style: transparent background, theme palette
_grid = dict(gridcolor="rgba(27,36,56,.08)", zerolinecolor="rgba(27,36,56,.15)")
pio.templates["gc"] = go.layout.Template(layout=dict(
    font=dict(family="Open Sans, sans-serif", color="#1b2438"),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    colorway=[NAVY, GOLD, "#b9800f", "#4f6d9f", "#8d9bb3", "#d98a1c"],
    xaxis=_grid, yaxis=_grid))
pio.templates.default = "gc"
BISHKEK_BBOX = (42.75, 42.95, 74.4, 74.8)  # lat_min, lat_max, lon_min, lon_max
MAP_STYLE = "open-street-map"
MAP_STYLES = {"OpenStreetMap": "open-street-map", "Light (Carto)": "carto-positron", "No basemap": "white-bg"}
METRIC_HINTS = ("avg", "price", "цен", "mean", "median", "m2", "cnt", "count", "total")
ID_HINTS = ("id", "code", "latitude", "longitude")


def _view(lat, lon):
    """Map center and zoom from points. Plotly Express does not compute center: without it, the map drifts to (0, 0)."""
    lat = pd.Series(lat).astype(float)
    lon = pd.Series(lon).astype(float)
    span = max(lat.max() - lat.min(), (lon.max() - lon.min()) * 0.74)
    zoom = 13 if span < 0.02 else 12 if span < 0.05 else 11 if span < 0.12 else 10.5
    return dict(lat=float((lat.max() + lat.min()) / 2), lon=float((lon.max() + lon.min()) / 2)), zoom


def _numeric_frame(df: pd.DataFrame) -> pd.DataFrame:
    """MySQL returns AVG() as Decimal (object dtype): convert such columns to numeric."""
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == object:
            conv = pd.to_numeric(out[col], errors="coerce")
            if out[col].notna().any() and conv.notna().sum() == out[col].notna().sum():
                out[col] = conv
    return out


def _is_id(col: str) -> bool:
    c = col.lower()
    return c == "id" or c.endswith("_id") or any(h in c for h in ID_HINTS[1:])


def _pick_metric(nums: list) -> str:
    for hint in METRIC_HINTS[:6]:          # averages and prices first, then counts
        for col in nums:
            if hint in col.lower():
                return col
    return nums[-1]


def auto_chart(df: pd.DataFrame):
    """Selects a chart based on table shape. Returns (figure, caption) or (None, None)."""
    if df is None or df.empty:
        return None, None
    df = _numeric_frame(df)
    cols = list(df.columns)
    lower = {c.lower(): c for c in cols}

    lat = next((lower[k] for k in ("latitude", "lat") if k in lower), None)
    lon = next((lower[k] for k in ("longitude", "lon", "lng") if k in lower), None)
    if lat and lon:
        pts = df.dropna(subset=[lat, lon])
        pts = pts[pts[lat].between(BISHKEK_BBOX[0], BISHKEK_BBOX[1]) & pts[lon].between(BISHKEK_BBOX[2], BISHKEK_BBOX[3])]
        if len(pts):
            metric_cols = [c for c in pts.columns if pd.api.types.is_numeric_dtype(pts[c]) and c not in (lat, lon) and not _is_id(c)]
            color = _pick_metric(metric_cols) if metric_cols else None
            hover = [c for c in pts.columns if c not in (lat, lon)][:4]
            center, zoom = _view(pts[lat], pts[lon])
            fig = px.scatter_map(pts, lat=lat, lon=lon, color=color, hover_data=hover, center=center, zoom=zoom,
                                 map_style=MAP_STYLE, color_continuous_scale=GOLD_SCALE, opacity=0.92)
            fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=460)
            return fig, "Map of listings from query result"

    nums = [c for c in cols if pd.api.types.is_numeric_dtype(df[c]) and not _is_id(c)]
    cats = [c for c in cols if c not in nums and not _is_id(c)]

    # turn numeric category columns (rooms, floor, year) into labels
    for c in list(nums):
        if len(nums) >= 2 and len(df) <= 40 and any(h in c.lower() for h in ("room", "floor", "year")):
            df[c] = df[c].map(lambda v: str(int(v)) if float(v).is_integer() else str(v))
            nums.remove(c)
            cats.insert(0, c)
            break

    if not nums:
        return None, None
    metric = _pick_metric(nums)

    if len(cats) == 1 and 2 <= len(df) <= 40:
        d = df.sort_values(metric)
        fig = px.bar(d, x=metric, y=cats[0], orientation="h", text_auto=True)
        fig.update_layout(height=max(280, 28 * len(d) + 120), margin=dict(l=0, r=10, t=10, b=0), yaxis_title=None)
        return fig, f"{metric} by {cats[0]}"

    if len(cats) == 2 and 2 <= len(df) <= 60:
        fig = px.bar(df, x=cats[0], y=metric, color=cats[1], barmode="group")
        fig.update_layout(height=420, margin=dict(l=0, r=10, t=10, b=0), xaxis_title=None)
        return fig, f"{metric} by {cats[0]} and {cats[1]}"

    if not cats and len(nums) == 1 and len(df) >= 20:
        fig = px.histogram(df, x=nums[0], nbins=30)
        fig.update_layout(height=360, margin=dict(l=0, r=10, t=10, b=0))
        return fig, f"Distribution: {nums[0]}"
    return None, None


# ---------- district price map ----------
def district_prices(engine, rooms=None, min_n=10) -> pd.DataFrame:
    sql = """
        SELECT loc.district,
               AVG(loc.latitude) AS lat, AVG(loc.longitude) AS lon,
               COUNT(*) AS n,
               ROUND(AVG(l.price_usd / l.area)) AS price_per_m2,
               ROUND(AVG(l.price_usd)) AS avg_price_usd,
               ROUND(AVG(l.area), 1) AS avg_area,
               ROUND(AVG(l.rooms), 1) AS avg_rooms,
               ROUND(MIN(l.price_usd / l.area)) AS min_ppm2,
               ROUND(MAX(l.price_usd / l.area)) AS max_ppm2
        FROM listings l JOIN locations loc ON loc.location_id = l.location_id
        WHERE loc.address LIKE 'Бишкек%'
          AND l.area > 0 AND l.price_usd / l.area BETWEEN 200 AND 10000
          AND loc.latitude BETWEEN :la1 AND :la2 AND loc.longitude BETWEEN :lo1 AND :lo2
          {rooms_filter}
        GROUP BY loc.district HAVING COUNT(*) >= :min_n
    """
    params = dict(la1=BISHKEK_BBOX[0], la2=BISHKEK_BBOX[1], lo1=BISHKEK_BBOX[2], lo2=BISHKEK_BBOX[3], min_n=min_n)
    stmt = text(sql.format(rooms_filter="AND l.rooms IN :rooms" if rooms else ""))
    if rooms:
        stmt = stmt.bindparams(bindparam("rooms", expanding=True))
        params["rooms"] = list(rooms)
    with engine.connect() as conn:
        df = pd.read_sql(stmt, conn, params=params)
    return _numeric_frame(df)


def price_map(df: pd.DataFrame, style: str = MAP_STYLE):
    center, zoom = _view(df["lat"], df["lon"])
    fig = px.scatter_map(
        df, lat="lat", lon="lon", size="n", color="price_per_m2", hover_name="district",
        hover_data={
            "n": True,
            "price_per_m2": ":,.0f",
            "avg_price_usd": ":,.0f",
            "avg_area": ":.1f",
            "avg_rooms": ":.1f",
            "min_ppm2": ":,.0f",
            "max_ppm2": ":,.0f",
            "lat": False,
            "lon": False,
        },
        size_max=28, center=center, zoom=zoom, map_style=style, color_continuous_scale=GOLD_SCALE, opacity=0.92,
        labels={
            "price_per_m2": "$ per m²",
            "n": "listings",
            "avg_price_usd": "avg price, $",
            "avg_area": "avg area, m²",
            "avg_rooms": "avg rooms",
            "min_ppm2": "min $ / m²",
            "max_ppm2": "max $ / m²",
        },
    )
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=560, coloraxis_colorbar=dict(thickness=12, len=0.7))
    return fig


def listing_points(engine, district=None, rooms=None, limit=1500) -> pd.DataFrame:
    where = [
        "loc.address LIKE 'Бишкек%'",
        "l.area > 0",
        "l.price_usd / l.area BETWEEN 200 AND 10000",
        "loc.latitude BETWEEN :la1 AND :la2",
        "loc.longitude BETWEEN :lo1 AND :lo2",
    ]
    params = dict(la1=BISHKEK_BBOX[0], la2=BISHKEK_BBOX[1], lo1=BISHKEK_BBOX[2], lo2=BISHKEK_BBOX[3], lim=limit)
    if district and district != "Any":
        where.append("loc.district = :district")
        params["district"] = district
    stmt = text(f"""
        SELECT l.listing_code, loc.district, loc.address, loc.latitude AS lat, loc.longitude AS lon,
               l.rooms, l.area, l.price_usd, ROUND(l.price_usd / l.area) AS price_per_m2,
               l.condition_state, l.house_type
        FROM listings l JOIN locations loc ON loc.location_id = l.location_id
        WHERE {" AND ".join(where)}
        {"AND l.rooms IN :rooms" if rooms else ""}
        LIMIT :lim
    """)
    if rooms:
        stmt = stmt.bindparams(bindparam("rooms", expanding=True))
        params["rooms"] = list(rooms)
    with engine.connect() as conn:
        df = pd.read_sql(stmt, conn, params=params)
    return _numeric_frame(df)


def listings_map(df: pd.DataFrame, style: str = MAP_STYLE):
    center, zoom = _view(df["lat"], df["lon"])
    fig = px.scatter_map(
        df, lat="lat", lon="lon", color="price_per_m2", hover_name="address",
        hover_data={
            "listing_code": True, "district": True, "rooms": True, "area": ":.1f",
            "price_usd": ":,.0f", "price_per_m2": ":,.0f",
            "condition_state": True, "house_type": True, "lat": False, "lon": False,
        },
        center=center, zoom=zoom, map_style=style, color_continuous_scale=GOLD_SCALE, opacity=0.88,
        labels={"price_per_m2": "$ per m²", "price_usd": "price, $", "area": "area, m²"},
    )
    fig.update_traces(marker=dict(size=9))
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=560, coloraxis_colorbar=dict(thickness=12, len=0.7))
    return fig


# ---------- audit charts ----------
def audit_histogram(res):
    color = TONE_COLORS[res.tone]
    fig = go.Figure()
    fig.add_histogram(x=res.comps["price_per_m2"], nbinsx=30, marker_color="rgba(14,26,48,0.30)", showlegend=False)
    fig.add_vrect(x0=res.p25_per_m2, x1=res.p75_per_m2, fillcolor="#e8b13c", opacity=0.28, line_width=0)
    fig.add_vline(x=res.median_per_m2, line_dash="dash", line_color="#0e1a30")
    fig.add_vline(x=res.asking_per_m2, line_width=3, line_color=color)
    # labels via legend: on-chart annotations overlapped each other
    fig.add_scatter(x=[None], y=[None], mode="lines", name="your price", line=dict(color=color, width=3))
    fig.add_scatter(x=[None], y=[None], mode="lines", name="comps median", line=dict(color="#0e1a30", dash="dash"))
    fig.add_scatter(x=[None], y=[None], mode="markers", name="typical range (middle 50%)",
                    marker=dict(color="rgba(232,177,60,0.55)", symbol="square", size=12))
    fig.update_layout(height=340, margin=dict(l=0, r=10, t=30, b=0), xaxis_title="$ per m²", yaxis_title="listings",
                      legend=dict(orientation="h", y=1.12, x=0))
    return fig


def audit_map(res, style: str = MAP_STYLE):
    pts = res.comps.dropna(subset=["latitude", "longitude"])
    pts = pts[pts["latitude"].astype(float).between(BISHKEK_BBOX[0], BISHKEK_BBOX[1])
              & pts["longitude"].astype(float).between(BISHKEK_BBOX[2], BISHKEK_BBOX[3])].copy()
    if pts.empty:
        return None
    pts[["latitude", "longitude"]] = pts[["latitude", "longitude"]].astype(float)
    center, zoom = _view(pts["latitude"], pts["longitude"])
    fig = px.scatter_map(
        pts, lat="latitude", lon="longitude", color="price_per_m2", center=center, zoom=zoom, map_style=style,
        color_continuous_scale=GOLD_SCALE, hover_name="district",
        hover_data={"price_usd": True, "area": True, "price_per_m2": True, "latitude": False, "longitude": False},
        labels={"price_per_m2": "$ per m²"})
    fig.update_traces(marker=dict(size=11, opacity=0.9))
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=380)
    return fig