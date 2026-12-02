"""AgriForecast PH - Streamlit app.

    python -m streamlit run app.py

Needs agriforecast_budgeting.py, the cleaned prices CSV and
agriforecast_phase3_outputs/future_price_forecasts.csv in the same folder.
"""
from __future__ import annotations

import inspect
from datetime import date
from html import escape
from pathlib import Path
from string import Template

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from agriforecast_budgeting import estimate_cost, get_prices, load_forecasts, plan_budget

ROOT = Path(__file__).resolve().parent
FORECAST_PATH = ROOT / "agriforecast_phase3_outputs" / "future_price_forecasts.csv"
HISTORY_PATH = ROOT / "agriforecast_clean_regional_prices.csv"

FOREST = "#176B46"
LEAF = "#E4F0E6"
PAGE = "#F5F8F4"
SUN = "#F4B860"
SUN_SOFT = "#FFF6E3"
DARK = "#1F3A2D"
MUTED = "#5B7064"
BORDER = "#DCE6DE"
WHITE = "#FFFFFF"
UP = "#9A4B12"        # price rising
UP_BG = "#FDEBD3"
DOWN = "#14623F"      # price falling
DOWN_BG = "#DDF1E4"
FLAT = "#4F6358"
FLAT_BG = "#EAEFEB"
CHART_COLORS = [FOREST, "#D98A1F", "#3F7F9E", "#8A5BA8", "#7A8F3B"]

# set a fixed date (e.g. date(2026, 11, 10)) to keep a demo the same on any day
AS_OF_DATE: date | None = None

# 2026 test MAE (PHP/kg) of the Random Forest, by months ahead (from model_metrics.csv)
MAE_BY_HORIZON = {1: 8.04, 2: 10.33, 3: 11.41}

# months hidden from the dropdown (YYYY-MM)
HIDDEN_MONTHS = {"2026-10"}

st.set_page_config(page_title="AgriForecast PH", page_icon="🥬", layout="wide", initial_sidebar_state="collapsed")

# newer Streamlit uses width="stretch", older uses use_container_width
_STRETCH = {"width": "stretch"} if "width" in inspect.signature(st.dataframe).parameters else {"use_container_width": True}

CSS = Template(
    """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500..800&family=Nunito+Sans:wght@400..800&display=swap');
  :root { color-scheme: light; }
  /* hide Streamlit's top-right toolbar (Deploy, menu, running status) */
  #MainMenu, footer { visibility: hidden; }
  [data-testid="stToolbar"], [data-testid="stDeployButton"], [data-testid="stStatusWidget"], [data-testid="stDecoration"] { display: none !important; }
  header[data-testid="stHeader"] { background: transparent; }
  /* keep expander and inputs light */
  [data-testid="stExpander"] details { background: $white; border: 1px solid $border; border-radius: 12px; }
  [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p { color: $dark; background: $white; border-radius: 12px; }
  .stApp { background: $page; color: $dark; font-family: 'Nunito Sans', system-ui, -apple-system, 'Segoe UI', sans-serif; }
  .stApp p, .stApp label, .stApp li, .stApp button, .stApp input { font-family: 'Nunito Sans', system-ui, -apple-system, 'Segoe UI', sans-serif; }
  .block-container { max-width: 1080px; padding-top: 1.6rem; padding-bottom: 3rem; }
  h1, h2, h3, h4 { font-family: 'Plus Jakarta Sans', 'Nunito Sans', system-ui, sans-serif !important; color: $dark; letter-spacing: -.02em; }
  h3 { font-size: 1.25rem !important; margin-top: .4rem !important; }
  p, label { color: $dark; }
  [data-testid="stCaptionContainer"] { color: $muted; }

  /* keyboard focus */
  .stApp :focus-visible { outline: 3px solid $sun !important; outline-offset: 2px; }

  /* header */
  .af-hero { padding: 6px 2px 14px; }
  .af-brand { font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 800; font-size: 2.3rem; letter-spacing: -.04em; color: $forest; line-height: 1.05; }
  .af-tagline { color: $muted; font-size: 1.05rem; margin-top: .35rem; max-width: 36rem; }

  /* inputs */
  div[data-baseweb="select"] > div, div[data-baseweb="input"] > div { border-radius: 10px; min-height: 46px; background: $white; color: $dark; }
  [data-testid="stNumberInput"] input { font-size: 1.05rem; }
  div.stButton > button, div.stDownloadButton > button { border-radius: 999px; border: 1px solid $border; background: $white; color: $dark; font-weight: 600; min-height: 42px; padding: 0 18px; }
  div.stButton > button:hover, div.stDownloadButton > button:hover { border-color: $forest; color: $forest; }
  div.stDownloadButton > button { background: $forest; color: $white; border-color: $forest; }
  div.stDownloadButton > button:hover { background: #0F5636; color: $white; }
  div.stButton > button p { color: inherit; }
  div.stDownloadButton > button p, div.stDownloadButton > button span { color: $white !important; }

  /* tabs */
  [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid $border; }
  button[data-baseweb="tab"] { padding: 12px 16px; font-weight: 700; font-size: 1rem; color: $muted; border-radius: 10px 10px 0 0; }
  button[data-baseweb="tab"][aria-selected="true"] { color: $forest !important; }
  [data-baseweb="tab-highlight"] { background: $forest !important; height: 3px !important; }

  /* selector panel */
  div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; border-color: $border; background: $white; }

  /* summary tiles */
  .af-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin: 6px 0 18px; }
  .af-tile { background: $white; border: 1px solid $border; border-radius: 14px; padding: 14px 16px; }
  .af-tile-label { color: $muted; font-size: .86rem; }
  .af-tile-value { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.35rem; font-weight: 700; color: $dark; margin-top: 2px; }
  .af-tile-sub { color: $muted; font-size: .88rem; }

  /* price cards */
  .af-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 12px; margin: 8px 0 8px; }
  .af-card { background: $white; border: 1px solid $border; border-radius: 14px; padding: 15px 16px 14px; }
  .af-card-top { display: flex; align-items: center; gap: 10px; }
  .af-name { font-weight: 700; font-size: 1.02rem; }
  .af-price { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.9rem; font-weight: 750; letter-spacing: -.03em; margin-top: 10px; line-height: 1.1; }
  .af-unit { color: $muted; font-size: .88rem; font-weight: 500; letter-spacing: 0; }
  .af-margin { color: $muted; font-size: .82rem; margin-top: 8px; }
  .af-chip { display: inline-block; margin-top: 10px; padding: 3px 10px; border-radius: 999px; font-size: .82rem; font-weight: 650; }
  .af-up { background: $up_bg; color: $up; }
  .af-down { background: $down_bg; color: $down; }
  .af-flat { background: $flat_bg; color: $flat; }

  /* totals */
  .af-total { background: $sun_soft; border: 1px solid #F0D7A3; border-left: 5px solid $sun; border-radius: 12px; padding: 16px 20px; margin: 14px 0 10px; }
  .af-total-label { color: $muted; font-size: .92rem; }
  .af-total-value { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 2.2rem; font-weight: 750; letter-spacing: -.03em; line-height: 1.15; }
  .af-total-note { color: $muted; font-size: .9rem; margin-top: 2px; }

  /* shopping list rows */
  .af-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; background: $white; border: 1px solid $border; border-radius: 12px; padding: 12px 16px; margin-bottom: 8px; }
  .af-row-main { display: flex; align-items: center; gap: 12px; }
  .af-row-name { font-weight: 700; }
  .af-row-sub { color: $muted; font-size: .88rem; }
  .af-row-cost { font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 700; font-size: 1.15rem; white-space: nowrap; }
  .af-qty { font-weight: 700; color: $forest; }

  /* budget summary bar and split list */
  .af-bar { height: 10px; background: #EFE3C4; border-radius: 999px; overflow: hidden; margin: 10px 0 8px; }
  .af-bar-fill { height: 100%; background: $forest; border-radius: 999px; }
  .af-split { display: flex; justify-content: space-between; gap: 12px; padding: 6px 2px; border-bottom: 1px solid $border; font-size: .95rem; }
  .af-split span:last-child { font-weight: 700; color: $forest; }

  /* shopping cart rows */
  .af-cost-pill { background: $leaf; border-radius: 12px; padding: 8px 14px; }
  .af-cost-label { color: $muted; font-size: .8rem; }
  .af-cost-value { font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 750; font-size: 1.3rem; color: $forest; line-height: 1.2; }

  .af-note { background: $leaf; border-radius: 10px; padding: 10px 14px; color: $dark; font-size: .92rem; margin: 6px 0 12px; }
  .af-footer { color: $muted; font-size: .85rem; margin-top: 2rem; border-top: 1px solid $border; padding-top: 1rem; line-height: 1.6; }

  @media (max-width: 640px) {
    .block-container { padding-left: 1rem; padding-right: 1rem; padding-top: 1rem; }
    .af-brand { font-size: 1.8rem; }
    .af-grid { grid-template-columns: repeat(2, 1fr); gap: 10px; }
    .af-price { font-size: 1.55rem; }
    .af-total-value { font-size: 1.8rem; }
    button[data-baseweb="tab"] { padding: 10px 10px; }
  }
  @media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
</style>
"""
).safe_substitute(
    page=PAGE, dark=DARK, muted=MUTED, forest=FOREST, leaf=LEAF, border=BORDER, white=WHITE, sun=SUN,
    sun_soft=SUN_SOFT, up=UP, up_bg=UP_BG, down=DOWN, down_bg=DOWN_BG, flat=FLAT, flat_bg=FLAT_BG,
)
st.markdown(CSS, unsafe_allow_html=True)


# helpers
def peso(value: object) -> str:
    return f"₱{float(value):,.2f}"


def qty_label(kg: object) -> str:
    """Show small amounts in grams (350 g) and larger ones in kilos (2.5 kg)."""
    kg = float(kg)
    if kg < 1:
        return f"{round(kg * 1000):,} g"
    return f"{kg:.2f}".rstrip("0").rstrip(".") + " kg"


def month_label(value: str) -> str:
    return pd.Period(value, freq="M").strftime("%B %Y")


@st.cache_data(show_spinner=False)
def read_forecast(path: str, modified_at: float) -> pd.DataFrame:
    del modified_at
    return load_forecasts(Path(path))


@st.cache_data(show_spinner=False)
def read_history(path: str, modified_at: float) -> pd.DataFrame:
    del modified_at
    data = pd.read_csv(path, parse_dates=["date"])
    needed = {"region", "vegetable", "date", "price_php_per_kg"}
    if needed - set(data.columns):
        raise ValueError(f"History CSV is missing columns: {sorted(needed - set(data.columns))}")
    data["price_php_per_kg"] = pd.to_numeric(data["price_php_per_kg"], errors="raise")
    return data


def format_table(rows: list[dict], quantity_column: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Vegetable": row["vegetable"],
                "Price per kg": peso(row["price_php_per_kg"]),
                "Quantity (kg)": f"{float(row[quantity_column]):.2f}",
                "Cost": peso(row["estimated_cost_php"]),
            }
            for row in rows
        ]
    )


def plot_style(fig: go.Figure, height: int = 420) -> go.Figure:
    axis_font = dict(color=DARK, size=13)
    title_font = dict(color=DARK, size=14)
    fig.update_layout(
        height=height,
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        font=dict(family="Nunito Sans, Arial, sans-serif", color=DARK, size=13),
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None,
                    font=dict(color=DARK, size=14)),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=WHITE, font_color=DARK),
        dragmode=False,
    )
    fig.update_xaxes(
        title=dict(text="Month", font=title_font), tickfont=axis_font, tickformat="%b %Y",
        showgrid=False, linecolor=BORDER, ticks="outside", tickcolor=BORDER, fixedrange=True,
        automargin=True, title_standoff=14,
    )
    fig.update_yaxes(
        title=dict(text="Price per kg (₱)", font=title_font), tickfont=axis_font, tickprefix="₱",
        gridcolor="#E3EAE4", zeroline=False, fixedrange=True,
        automargin=True, title_standoff=14,
    )
    return fig


def change_chip(price: float, last: float | None, since: str) -> str:
    if not last or last <= 0:
        return ""
    pct = (price - last) / last * 100
    if abs(pct) < 1:
        return f'<span class="af-chip af-flat">● About the same as {since}</span>'
    if pct > 0:
        return f'<span class="af-chip af-up">▲ Up {pct:.0f}% from {since}</span>'
    return f'<span class="af-chip af-down">▼ Down {abs(pct):.0f}% from {since}</span>'


def price_cards(items: list[tuple[str, float]], last_prices: dict[str, float], since: str,
                margin: float | None = None) -> str:
    cards = []
    margin_html = f'<div class="af-margin">May be off by about ₱{margin:.0f}/kg</div>' if margin else ""
    for veg, price in items:
        cards.append(
            '<div class="af-card">'
            f'<div class="af-card-top"><div class="af-name">{escape(veg)}</div></div>'
            f'<div class="af-price">{peso(price)} <span class="af-unit">/ kg</span></div>'
            f'{change_chip(price, last_prices.get(veg), since)}{margin_html}'
            "</div>"
        )
    return f'<div class="af-grid">{"".join(cards)}</div>'


def shopping_rows(rows: list[dict], quantity_column: str) -> str:
    out = []
    for row in rows:
        planned = f' · from {peso(row["allocated_budget_php"])} planned' if "allocated_budget_php" in row else ""
        out.append(
            '<div class="af-row"><div class="af-row-main">'
            f'<div><div class="af-row-name">{escape(row["vegetable"])}</div>'
            f'<div class="af-row-sub"><span class="af-qty">{qty_label(row[quantity_column])}</span>'
            f' at {peso(row["price_php_per_kg"])} per kg{planned}</div></div></div>'
            f'<div class="af-row-cost">{peso(row["estimated_cost_php"])}</div></div>'
        )
    return "".join(out)


def list_as_text(title: str, rows: list[dict], quantity_column: str, total_line: str) -> str:
    lines = [title, ""]
    lines += [
        f"- {r['vegetable']}: {qty_label(r[quantity_column])} x {peso(r['price_php_per_kg'])} = {peso(r['estimated_cost_php'])}"
        for r in rows
    ]
    lines += ["", total_line, "Estimates only. Actual market prices may differ."]
    return "\n".join(lines)


def equal_split(n: int) -> list[int]:
    """Whole-number percentages that share 100 as evenly as possible."""
    base, extra = divmod(100, n)
    return [base + (1 if i < extra else 0) for i in range(n)]


def rebalance(changed: str, vegs: tuple) -> None:
    """When one slider moves, rescale the others so the total stays 100."""
    remaining = 100 - st.session_state[f"pct_{changed}"]
    others = [v for v in vegs if v != changed]
    old = [st.session_state[f"pct_{v}"] for v in others]
    if sum(old) == 0:
        new = equal_split(len(others))
        new = [round(p * remaining / 100) for p in new]
    else:
        new = [round(o * remaining / sum(old)) for o in old]
    new[new.index(max(new))] += remaining - sum(new)  # fix rounding
    for v, p in zip(others, new):
        st.session_state[f"pct_{v}"] = p


def add_veg() -> None:
    pick = st.session_state.get("add_veg")
    if pick and pick not in st.session_state["cart"]:
        st.session_state["cart"] = [*st.session_state["cart"], pick]
    st.session_state["add_veg"] = None


def remove_veg(veg: str) -> None:
    st.session_state["cart"] = [v for v in st.session_state["cart"] if v != veg]


def switch_unit(veg: str) -> None:
    """Keep the same amount when switching between g and kg."""
    new = st.session_state[f"unit_{veg}"]
    old = "kg" if new == "g" else "g"
    current = st.session_state.get(f"amt_{veg}_{old}")
    if current is not None:
        st.session_state[f"amt_{veg}_{new}"] = float(round(current * 1000)) if new == "g" else round(current / 1000, 3)


# header
st.markdown(
    '<div class="af-hero"><div class="af-brand">AgriForecast PH</div>'
    '<div class="af-tagline">Check what vegetables may cost in your area, then plan your grocery budget.</div></div>',
    unsafe_allow_html=True,
)

missing = [str(p.relative_to(ROOT)) for p in (FORECAST_PATH, HISTORY_PATH) if not p.is_file()]
if missing:
    st.error("Missing project file(s): " + ", ".join(missing))
    st.info("Run the Phase 1 cleaning and Phase 3 forecasting scripts first. Keep their output paths unchanged.")
    st.stop()

try:
    forecasts = read_forecast(str(FORECAST_PATH), FORECAST_PATH.stat().st_mtime)
    history = read_history(str(HISTORY_PATH), HISTORY_PATH.stat().st_mtime)
except (OSError, ValueError, KeyError) as exc:
    st.error(f"Unable to load the project data: {exc}")
    st.stop()

regions = sorted(forecasts["region"].dropna().unique().tolist())
if not regions:
    st.error("No regions found in the forecast data.")
    st.stop()

# region and month
TODAY = AS_OF_DATE or date.today()
today_month = pd.Period(TODAY, freq="M").strftime("%Y-%m")


def months_ahead(target: str, origin_dt: pd.Timestamp | None) -> int | None:
    """How many months after the latest PSA observation the target month is."""
    if origin_dt is None:
        return None
    return (pd.Period(target, freq="M") - origin_dt.to_period("M")).n


with st.container(border=True):
    col_region, col_month = st.columns(2, gap="medium")
    with col_region:
        default_region = next((r for r in regions if "Davao Region" in r), regions[0])
        region = st.selectbox("Your region", regions, index=regions.index(default_region))

    origin = pd.to_datetime(forecasts.loc[forecasts["region"] == region, "origin_date"])
    latest_origin_dt = origin.max() if not origin.empty else None
    since_label = latest_origin_dt.strftime("%b %Y") if latest_origin_dt is not None else "last PSA data"
    latest_origin = latest_origin_dt.strftime("%B %Y") if latest_origin_dt is not None else "Unknown"

    months = sorted(
        m for m in forecasts.loc[forecasts["region"] == region, "target_date"].unique().tolist()
        if m not in HIDDEN_MONTHS
    )
    if not months:
        st.warning("No forecast months are available for this region. Try another region.")
        st.stop()

    with col_month:
        closest_month = next((m for m in months if m >= today_month), months[-1])
        month = st.selectbox("Shopping month", months, index=months.index(closest_month), format_func=month_label)

horizon = months_ahead(month, latest_origin_dt)
margin = MAE_BY_HORIZON.get(horizon)

if today_month > months[-1]:
    st.warning(
        f"Our newest price data is from {latest_origin}. We can only estimate prices from "
        f"{month_label(months[0])} to {month_label(months[-1])}, so there is no estimate for "
        f"{month_label(today_month)} yet. The months shown are older estimates, not today's prices."
    )
elif month < today_month:
    st.warning("This month is already over. These are the prices we expected, not today's prices.")

try:
    prices = get_prices(forecasts, region, month)  # keep Decimal for the budgeting functions
except ValueError as exc:
    st.error(str(exc))
    st.stop()
fprices = {veg: float(p) for veg, p in prices.items()}  # floats for display

regional_all = history.loc[history["region"] == region].sort_values("date")
last_prices = (
    regional_all.groupby("vegetable")["price_php_per_kg"].last().astype(float).to_dict() if not regional_all.empty else {}
)

if not prices:
    st.info("No vegetable prices are available for this selection.")
    st.stop()

veg_names = sorted(prices)

tab_prices, tab_basket, tab_budget = st.tabs(["Prices", "Shopping cost", "Budget planner"])

# Prices tab
with tab_prices:
    st.markdown(f"### Expected prices in {month_label(month)}")
    st.caption(f"Average price per kilo in {region}. Changes are compared with {latest_origin} prices.")
    if margin:
        st.markdown(
            f'<div class="af-note">These prices are our best estimate, based on price records up to {escape(latest_origin)}. '
            f"When we compared our estimates with real 2026 prices, they were usually off by about ₱{margin:.0f} per kg. "
            "The further away the month, the less sure we are.</div>",
            unsafe_allow_html=True,
        )

    cheapest = min(fprices, key=fprices.get)
    priciest = max(fprices, key=fprices.get)
    rising = sum(1 for v, p in fprices.items() if last_prices.get(v) and p > last_prices[v] * 1.01)
    falling = sum(1 for v, p in fprices.items() if last_prices.get(v) and p < last_prices[v] * 0.99)
    st.markdown(
        '<div class="af-tiles">'
        f'<div class="af-tile"><div class="af-tile-label">Cheapest</div>'
        f'<div class="af-tile-value">{escape(cheapest)}</div><div class="af-tile-sub">{peso(prices[cheapest])} per kg</div></div>'
        f'<div class="af-tile"><div class="af-tile-label">Most expensive</div>'
        f'<div class="af-tile-value">{escape(priciest)}</div><div class="af-tile-sub">{peso(prices[priciest])} per kg</div></div>'
        f'<div class="af-tile"><div class="af-tile-label">Price changes</div>'
        f'<div class="af-tile-value">{rising} up, {falling} down</div><div class="af-tile-sub">compared with {escape(since_label)}</div></div>'
        "</div>",
        unsafe_allow_html=True,
    )

    sort_choice = st.radio("Sort by", ["Name", "Lowest price first", "Highest price first"], horizontal=True)
    if sort_choice == "Lowest price first":
        ordered = sorted(fprices.items(), key=lambda kv: kv[1])
    elif sort_choice == "Highest price first":
        ordered = sorted(fprices.items(), key=lambda kv: kv[1], reverse=True)
    else:
        ordered = sorted(fprices.items())
    st.markdown(price_cards(ordered, last_prices, since_label, margin), unsafe_allow_html=True)

    with st.expander("See how prices have changed", expanded=False):
        c_veg, c_period = st.columns([2, 1], gap="medium")
        with c_veg:
            chosen_vegs = st.multiselect(
                "Vegetables",
                veg_names,
                default=(["Tomato", "Eggplant"] if {"Tomato", "Eggplant"}.issubset(veg_names) else veg_names[:2]),
                key="trend_vegs",
            )
        with c_period:
            period = st.radio("Show the last", ["1 year", "2 years", "All time"], index=1, horizontal=True)

        if not chosen_vegs:
            st.info("Pick at least one vegetable to see how its price has moved.")
        else:
            hist = regional_all.loc[regional_all["vegetable"].isin(chosen_vegs)]
            if period != "All time" and not hist.empty:
                months_back = 12 if period == "1 year" else 24
                hist = hist.loc[hist["date"] >= hist["date"].max() - pd.DateOffset(months=months_back - 1)]
            fc = forecasts.loc[(forecasts["region"] == region) & (forecasts["vegetable"].isin(chosen_vegs))]

            fig = go.Figure()
            end_vals = {
                v: float(g.sort_values("target_date")["forecast_price_php_per_kg"].iloc[-1])
                for v, g in fc.groupby("vegetable") if not g.empty
            }
            ranked = sorted(end_vals, key=end_vals.get, reverse=True)
            label_pos = {v: ("top center" if k % 2 == 0 else "bottom center") for k, v in enumerate(ranked)}
            last_actual = hist["date"].max() if not hist.empty else None
            first_actual = hist["date"].min() if not hist.empty else None
            last_forecast = None
            for i, veg in enumerate(chosen_vegs):
                color = CHART_COLORS[i % len(CHART_COLORS)]
                h = hist.loc[hist["vegetable"] == veg].sort_values("date")
                f = fc.loc[fc["vegetable"] == veg].sort_values("target_date")
                if not h.empty:
                    fig.add_trace(go.Scatter(
                        x=h["date"], y=h["price_php_per_kg"], mode="lines", name=veg,
                        legendgroup=veg, line=dict(width=3, color=color),
                        hovertemplate="%{x|%b %Y}: ₱%{y:,.2f}/kg<extra>" + veg + "</extra>",
                    ))
                if not f.empty:
                    fx = list(pd.to_datetime(f["target_date"]))
                    fy = list(f["forecast_price_php_per_kg"].astype(float))
                    labels = [""] * (len(fy) - 1) + [f"₱{fy[-1]:,.0f}"]  # label the last estimate only
                    sizes = [9] * len(fy)
                    if not h.empty:  # connect to the last real price
                        fx.insert(0, h["date"].iloc[-1])
                        fy.insert(0, float(h["price_php_per_kg"].iloc[-1]))
                        labels.insert(0, "")
                        sizes.insert(0, 0)
                    last_forecast = max(fx) if last_forecast is None else max(last_forecast, max(fx))
                    fig.add_trace(go.Scatter(
                        x=fx, y=fy, mode="lines+markers+text", name=f"{veg} (estimate)", legendgroup=veg,
                        showlegend=False, line=dict(width=3, color=color, dash="dot"),
                        marker=dict(size=sizes, color=color, line=dict(color=WHITE, width=1.5)),
                        text=labels, textposition=label_pos.get(veg, "top center"), textfont=dict(color=color, size=13),
                        hovertemplate="%{x|%b %Y}: ₱%{y:,.2f}/kg<extra>" + veg + " estimate</extra>",
                    ))

            # shade the estimate period
            if last_actual is not None and last_forecast is not None and last_forecast > last_actual:
                end_pad = last_forecast + pd.Timedelta(days=20)
                fig.add_vrect(x0=last_actual, x1=end_pad, fillcolor=LEAF, opacity=0.8, line_width=0, layer="below")
                fig.add_annotation(
                    x=last_actual + (end_pad - last_actual) / 2, y=1, yref="paper", yanchor="bottom",
                    text="Our estimates", showarrow=False, font=dict(color=FOREST, size=13),
                )
                fig.update_xaxes(range=[str(first_actual.date()), str(end_pad.date())])

            tick_gap = {"1 year": "M2", "2 years": "M3", "All time": "M12"}[period]
            fig.update_xaxes(dtick=tick_gap)
            st.plotly_chart(
                plot_style(fig), theme=None,
                config={"displayModeBar": False, "scrollZoom": False}, **_STRETCH,
            )
            st.caption("Solid lines are real past prices. Dotted lines in the green area are our estimates.")

# Shopping cost tab
with tab_basket:
    st.markdown("### How much will my groceries cost?")
    st.caption(f"Choose your vegetables and how many kilos or grams you need. We use the expected prices for {month_label(month)}.")

    if "cart" not in st.session_state:
        st.session_state["cart"] = veg_names[:1]
    cart = [v for v in st.session_state["cart"] if v in veg_names]

    quantities: dict[str, str] = {}
    for veg in cart:
        unit = st.session_state.get(f"unit_{veg}", "g")
        amt_key = f"amt_{veg}_{unit}"
        st.session_state.setdefault(amt_key, 500.0 if unit == "g" else 1.0)
        with st.container(border=True):
            c_name, c_amt, c_unit, c_cost, c_del = st.columns([2.6, 1.4, 1.0, 1.6, 0.5], gap="small", vertical_alignment="center")
            with c_name:
                st.markdown(
                    f'<div class="af-row-name">{escape(veg)}</div>'
                    f'<div class="af-row-sub">{peso(prices[veg])} per kg</div>',
                    unsafe_allow_html=True,
                )
            with c_amt:
                if unit == "g":
                    amount = st.number_input("Amount", min_value=0.0, max_value=50000.0, step=50.0, format="%.0f", key=amt_key)
                else:
                    amount = st.number_input("Amount", min_value=0.0, max_value=50.0, step=0.25, format="%.2f", key=amt_key)
            with c_unit:
                st.selectbox("Unit", ["g", "kg"], key=f"unit_{veg}", on_change=switch_unit, args=(veg,))
            quantities[veg] = f"{(amount / 1000 if unit == 'g' else amount):.3f}"
            row_cost = estimate_cost(prices, {veg: quantities[veg]})["estimated_total_php"]
            c_cost.markdown(
                '<div class="af-cost-pill"><div class="af-cost-label">Estimated cost</div>'
                f'<div class="af-cost-value">{peso(row_cost)}</div></div>',
                unsafe_allow_html=True,
            )
            with c_del:
                st.button("🗑", key=f"del_{veg}", help=f"Remove {veg}", on_click=remove_veg, args=(veg,))

    left = [v for v in veg_names if v not in cart]
    if left:
        st.selectbox("Add another vegetable", left, index=None, key="add_veg", on_change=add_veg,
                     placeholder="＋  Add another vegetable", label_visibility="collapsed")

    if not cart:
        st.info("Add a vegetable above to see your estimated cost.")
    else:
        try:
            calc = estimate_cost(prices, quantities)
            c_total, c_save = st.columns([3, 1.3], gap="medium", vertical_alignment="center")
            with c_total:
                st.markdown(
                    '<div class="af-total"><div class="af-total-label">Total estimated cost</div>'
                    f'<div class="af-total-value">{peso(calc["estimated_total_php"])}</div>'
                    f'<div class="af-total-note">for {len(cart)} vegetable{"s" if len(cart) != 1 else ""}</div></div>',
                    unsafe_allow_html=True,
                )
            with c_save:
                st.download_button(
                    "Save shopping list",
                    list_as_text(f"Shopping list for {month_label(month)} ({region})", calc["items"], "quantity_kg",
                                 f"Estimated total: {peso(calc['estimated_total_php'])}"),
                    file_name="agriforecast_shopping_list.txt", mime="text/plain", key="dl_cost",
                )
            if margin:
                st.caption(f"Prices can be off by about ₱{margin:.0f} per kg, so treat this total as a guide, not an exact bill.")
        except ValueError as exc:
            st.error(str(exc))

# Budget planner tab
with tab_budget:
    st.markdown("### What can my budget buy?")
    st.caption("Enter how much you want to spend. We will show how much of each vegetable you can afford.")

    if "budget" not in st.session_state:
        st.session_state["budget"] = 500.0

    def set_budget(amount: float) -> None:
        st.session_state["budget"] = float(amount)

    presets = [200, 500, 1000, 2000]
    preset_cols = st.columns(len(presets) + 2, gap="small")
    for col, amount in zip(preset_cols, presets):
        with col:
            st.button(f"₱{amount:,}", key=f"preset_{amount}", on_click=set_budget, args=(amount,))

    budget = st.number_input("My budget (₱)", min_value=0.0, step=50.0, format="%.2f", key="budget")
    budget_vegs = st.multiselect("Vegetables I want", veg_names, default=veg_names[:2], key="budget_vegs",
                                 placeholder="Choose vegetables")
    allocation = st.radio("How should I split my money?", ["Equally", "I'll choose"], horizontal=True)

    weights = None
    split_ok = True
    if allocation == "I'll choose" and len(budget_vegs) == 1:
        st.caption(f"All of your budget goes to {budget_vegs[0]}.")
    elif allocation == "I'll choose" and budget_vegs:
        st.caption("Move a slider and the others adjust, so the total always stays at 100%.")
        vegs_now = tuple(budget_vegs)
        if st.session_state.get("pct_for") != vegs_now or any(f"pct_{v}" not in st.session_state for v in vegs_now):
            for v, p in zip(vegs_now, equal_split(len(vegs_now))):
                st.session_state[f"pct_{v}"] = p
            st.session_state["pct_for"] = vegs_now
        for veg in vegs_now:
            st.slider(veg, 0, 100, key=f"pct_{veg}", format="%d%%", on_change=rebalance, args=(veg, vegs_now))
        weights = {veg: str(st.session_state[f"pct_{veg}"]) for veg in vegs_now}
        if budget > 0:
            st.markdown(
                "".join(
                    f'<div class="af-split"><span>{escape(veg)}</span>'
                    f'<span>{int(w)}% · {peso(budget * int(w) / 100)}</span></div>'
                    for veg, w in weights.items()
                ),
                unsafe_allow_html=True,
            )
    elif budget_vegs and budget > 0:
        st.caption(f"Each vegetable gets {peso(budget / len(budget_vegs))}.")

    if not budget_vegs:
        st.info("Choose one or more vegetables to see what your budget can buy.")
    elif budget <= 0:
        st.info("Enter a budget above ₱0 to see what you can buy.")
    elif not split_ok:
        st.info("Move at least one slider above 0 to share your budget.")
    else:
        try:
            plan = plan_budget(prices, str(budget), budget_vegs, weights=weights, quantity_increment_kg="0.25")
            spent = float(plan["estimated_total_php"])
            budget_total = float(plan["budget_php"])
            used = min(100.0, spent / budget_total * 100) if budget_total else 0.0
            st.markdown(
                '<div class="af-total"><div class="af-total-label">You will spend about</div>'
                f'<div class="af-total-value">{peso(spent)} <span class="af-unit">of {peso(budget_total)}</span></div>'
                f'<div class="af-bar"><div class="af-bar-fill" style="width:{used:.1f}%"></div></div>'
                f'<div class="af-total-note">{peso(plan["estimated_remaining_php"])} left over, because amounts are rounded down to the nearest ¼ kg.</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown("#### You can buy")
            st.markdown(shopping_rows(plan["items"], "affordable_quantity_kg"), unsafe_allow_html=True)

            too_small = [r["vegetable"] for r in plan["items"] if float(r["affordable_quantity_kg"]) <= 0]
            if too_small:
                st.markdown(
                    f'<div class="af-note">Your budget for {escape(", ".join(too_small))} is not enough to buy even 0.25 kg. '
                    "Try a bigger budget, fewer vegetables, or a bigger share for it.</div>",
                    unsafe_allow_html=True,
                )
            st.caption(
                "Real market prices can differ"
                + (f" by about ₱{margin:.0f} per kg." if margin else ".")
            )
            st.download_button(
                "Save shopping list",
                list_as_text(f"Budget plan for {month_label(month)} ({region})", plan["items"], "affordable_quantity_kg",
                             f"Spending: {peso(plan['estimated_total_php'])} of {peso(plan['budget_php'])}. "
                             f"Left over: {peso(plan['estimated_remaining_php'])}"),
                file_name="agriforecast_budget_plan.txt", mime="text/plain", key="dl_budget",
            )
        except ValueError as exc:
            st.error(str(exc))

# footer
st.markdown(
    '<div class="af-footer"><strong>About these prices.</strong> These are estimates of the average monthly price in your region, '
    f'based on Philippine Statistics Authority (PSA) data up to {escape(latest_origin)}. '
    "They are not today's store or market prices, so what you pay may differ. "
    "AgriForecast PH is a student project made to help with grocery budgeting.</div>",
    unsafe_allow_html=True,
)