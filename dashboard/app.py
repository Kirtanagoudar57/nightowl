"""ZIPTO | NIGHT OWL ANALYTICS — Production Interactive BI Dashboard."""

import re
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import build_engine, check_database_health

st.set_page_config(
    page_title="ZIPTO | NIGHT OWL ANALYTICS",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Modern Dark Navy & Crisp White SaaS Styling
st.markdown(
    """
    <style>
    .main { background-color: #F8FAFC; }
    section[data-testid="stSidebar"] { background-color: #0F172A; color: #F8FAFC; }
    section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] .stMarkdown { color: #E2E8F0 !important; }
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 4px solid #0F172A;
        border-radius: 10px;
        padding: 14px 16px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
        margin-bottom: 10px;
    }
    .kpi-label { font-size: 12px; font-weight: 600; color: #64748B; text-transform: uppercase; letter-spacing: 0.04em; }
    .kpi-value { font-size: 24px; font-weight: 700; color: #0F172A; margin-top: 4px; }
    .kpi-sub { font-size: 12px; color: #475569; margin-top: 2px; }
    .header-banner {
        background: linear-gradient(90deg, #0F172A 0%, #1E293B 100%);
        color: #FFFFFF;
        padding: 18px 24px;
        border-radius: 12px;
        margin-bottom: 18px;
    }
    .header-banner h1 { margin: 0; font-size: 26px; font-weight: 800; letter-spacing: 0.02em; color: #FFFFFF; }
    .header-banner p { margin: 4px 0 0 0; font-size: 14px; color: #CBD5E1; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_engine():
    return build_engine()


@st.cache_data(ttl=120)
def get_db_health():
    return check_database_health(get_engine())


@st.cache_data(ttl=600)
def load_orders():
    engine = get_engine()
    with engine.connect() as conn:
        df = pd.read_sql(text("SELECT * FROM v_delivered_orders_enriched"), conn)
    df["order_date_ist"] = pd.to_datetime(df["order_date_ist"])
    return df


@st.cache_data(ttl=600)
def load_reference_tables():
    engine = get_engine()
    with engine.connect() as conn:
        stores = pd.read_sql(text("SELECT * FROM stores"), conn)
        customers = pd.read_sql(text("SELECT * FROM customers"), conn)
        exp = pd.read_sql(text("SELECT * FROM experiment_assignments"), conn)
        dq = pd.read_sql(text("SELECT issue, rows_before, rows_affected, fix_applied, rows_after FROM data_quality_report ORDER BY id"), conn)
        city_map = pd.read_sql(text("SELECT * FROM city_mapping ORDER BY cleaned_city, raw_row_count DESC"), conn)
    return stores, customers, exp, dq, city_map


def kpi_card(label: str, value: str, sub: str = ""):
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def compute_night_store_cost(df_filtered: pd.DataFrame, stores_df: pd.DataFrame, selected_cities, selected_stores, date_range):
    """Allocate ₹2,300 per night-enabled store-night since launch (2026-09-28) for active filtered scope."""
    launch = pd.Timestamp("2026-09-28")
    d_start = max(pd.Timestamp(date_range[0]), launch)
    d_end = pd.Timestamp(date_range[1])
    if d_end < launch:
        return 0.0, 0
    n_nights = (d_end - d_start).days + 1
    active_stores = stores_df[
        (stores_df["night_enabled"] == True)
        & (stores_df["city"].isin(selected_cities))
        & (stores_df["store_id"].isin(selected_stores))
    ]
    n_store_nights = len(active_stores) * n_nights
    return n_store_nights * 2300.0, n_store_nights


# Header
st.markdown(
    """
    <div class="header-banner">
        <h1>🦉 ZIPTO | NIGHT OWL ANALYTICS</h1>
        <p>End-to-End Business Intelligence, Unit Economics &amp; Experimentation Platform (00:00–04:00 IST Night Operations)</p>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    health = get_db_health()
except RuntimeError as cfg_err:
    st.error(f"Configuration error: {cfg_err}")
    st.stop()
except Exception:
    st.error("Unable to initialize database connection. Please verify DATABASE_URL in Streamlit Secrets or .env.")
    st.stop()

if not health["ok"]:
    st.error(
        f"Database health check failed: {health['error']} "
        f"(Tables: {health['tables_found']}/{health['tables_expected']}, "
        f"Views: {health['views_found']}/{health['views_expected']})"
    )
    if health["missing_tables"] or health["missing_views"]:
        st.warning(f"Missing tables: {health['missing_tables']} | Missing views: {health['missing_views']}")
    st.stop()

st.sidebar.success(
    f"DB Connected: {health['database']} ({health['schema']}) • "
    f"{health['tables_found']}/{health['tables_expected']} tables, "
    f"{health['views_found']}/{health['views_expected']} view"
)

orders_all = load_orders()
stores_df, customers_df, exp_df, dq_df, city_map_df = load_reference_tables()

# Sidebar Navigation & Global Filters
st.sidebar.title("Navigation")
page = st.sidebar.radio(
    "Select Page",
    [
        "1. Executive Overview",
        "2. Night vs Day Analysis",
        "3. Unit Economics",
        "4. Experiment Analysis",
        "5. Customer Analytics",
        "6. Data Quality",
        "7. Business Questions",
        "8. Forecast & Ask the Data",
    ],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Global Filters")
all_cities = sorted(orders_all["city"].unique().tolist())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

min_d, max_d = orders_all["order_date_ist"].min().date(), orders_all["order_date_ist"].max().date()
sel_dates = st.sidebar.date_input("Date Range (IST)", value=(min_d, max_d), min_value=min_d, max_value=max_d)
if isinstance(sel_dates, tuple) and len(sel_dates) == 2:
    d_start, d_end = sel_dates
else:
    d_start, d_end = min_d, max_d

all_weeks = sorted(orders_all["week_num"].unique().tolist())
sel_weeks = st.sidebar.multiselect("Week Number", all_weeks, default=all_weeks)

sel_hour_band = st.sidebar.selectbox("Hour Band", ["All", "Night (00:00-04:00)", "Day (04:00-24:00)"])

all_exp = sorted(orders_all["experiment_group"].unique().tolist())
sel_exp = st.sidebar.multiselect("Experiment Group", all_exp, default=all_exp)

avail_stores = sorted(stores_df.loc[stores_df["city"].isin(sel_cities), "store_id"].unique().tolist())
sel_stores = st.sidebar.multiselect("Store", avail_stores, default=avail_stores)

# Apply global filters
f = orders_all[
    (orders_all["city"].isin(sel_cities))
    & (orders_all["order_date_ist"].dt.date >= d_start)
    & (orders_all["order_date_ist"].dt.date <= d_end)
    & (orders_all["week_num"].isin(sel_weeks))
    & (orders_all["experiment_group"].isin(sel_exp))
    & (orders_all["store_id"].isin(sel_stores))
].copy()

if sel_hour_band == "Night (00:00-04:00)":
    f = f[f["is_night"] == True]
elif sel_hour_band == "Day (04:00-24:00)":
    f = f[f["is_night"] == False]

# Since-launch subset of filtered data
f_launch = f[f["is_since_launch"] == True]
night_store_cost_total, n_store_nights = compute_night_store_cost(f_launch, stores_df, sel_cities, sel_stores, (d_start, d_end))
if sel_hour_band == "Day (04:00-24:00)":
    night_store_cost_total = 0.0

# -------------------------------------------------------------------------
# PAGE 1: EXECUTIVE OVERVIEW
# -------------------------------------------------------------------------
if page == "1. Executive Overview":
    st.subheader("Executive Overview")
    total_orders = len(f)
    total_gmv = f["gmv"].sum()
    total_net_rev = f["net_revenue"].sum()
    aov = total_gmv / total_orders if total_orders > 0 else 0.0
    var_cost = f["rider_cost_per_order"].sum() + f["packaging_cost_per_order"].sum()
    total_contrib = total_net_rev - var_cost - night_store_cost_total
    contrib_per_order = total_contrib / total_orders if total_orders > 0 else 0.0

    night_share = (f_launch["is_night"].mean() * 100.0) if len(f_launch) > 0 else 0.0
    night_cust = f_launch[f_launch["is_night"]].groupby("customer_id")["order_id"].count()
    night_repeat = ((night_cust >= 2).mean() * 100.0) if len(night_cust) > 0 else 0.0
    ontime_pct = (f["is_on_time"].mean() * 100.0) if total_orders > 0 else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi_card("Delivered Orders", f"{total_orders:,}", "Cleaned, non-test delivered orders")
    with c2: kpi_card("Total GMV", f"₹{total_gmv/1e6:,.2f}M", f"Net GMV: ₹{f['net_gmv'].sum()/1e6:,.2f}M")
    with c3: kpi_card("Net Revenue", f"₹{total_net_rev/1e6:,.2f}M", "22%*(GMV-Disc) + Delivery Fee")
    with c4: kpi_card("Average Order Value", f"₹{aov:,.2f}", "Gross GMV per delivered order")

    c5, c6, c7, c8 = st.columns(4)
    with c5: kpi_card("Contribution / Order", f"₹{contrib_per_order:,.2f}", f"Total: ₹{total_contrib/1e6:,.2f}M")
    with c6: kpi_card("Night Order Share", f"{night_share:.2f}%", "Post-launch (00:00–04:00 IST)")
    with c7: kpi_card("Night Repeat Rate", f"{night_repeat:.2f}%", f"{(night_cust>=2).sum():,} / {len(night_cust):,} night users")
    with c8: kpi_card("On-Time Delivery %", f"{ontime_pct:.2f}%", "Delivered <= promised minutes")

    col1, col2 = st.columns(2)
    with col1:
        daily = f.groupby(["order_date_ist", "is_night"], as_index=False)["order_id"].count()
        daily["Band"] = np.where(daily["is_night"], "Night (00–04)", "Day (04–24)")
        fig = px.line(daily, x="order_date_ist", y="order_id", color="Band", title="Daily Delivered Orders Trend (Night vs Day)",
                      color_discrete_map={"Night (00–04)": "#0F172A", "Day (04–24)": "#3B82F6"})
        fig.update_layout(xaxis_title="Date (IST)", yaxis_title="Orders", template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        city_gmv = f.groupby("city", as_index=False).agg(net_gmv=("net_gmv", "sum"), orders=("order_id", "count")).sort_values("net_gmv", ascending=False)
        fig2 = px.bar(city_gmv, x="city", y="net_gmv", text_auto=".2s", title="Net GMV by City", color="city",
                      color_discrete_sequence=["#0F172A", "#1E40AF", "#3B82F6", "#60A5FA"])
        fig2.update_layout(showlegend=False, yaxis_title="Net GMV (₹)", template="plotly_white")
        st.plotly_chart(fig2, use_container_width=True)

    col3, col4 = st.columns(2)
    with col3:
        # Contribution by city
        city_ue = f.groupby("city", as_index=False).agg(
            orders=("order_id", "count"),
            net_rev=("net_revenue", "sum"),
            var_cost=("rider_cost_per_order", "sum"),
            pkg=("packaging_cost_per_order", "sum"),
        )
        # Allocate night store cost per city
        launch_days = max(0, (pd.Timestamp(d_end) - max(pd.Timestamp(d_start), pd.Timestamp("2026-09-28"))).days + 1) if pd.Timestamp(d_end) >= pd.Timestamp("2026-09-28") else 0
        night_stores_city = stores_df[(stores_df["night_enabled"]) & (stores_df["store_id"].isin(sel_stores))].groupby("city")["store_id"].count().to_dict()
        city_ue["night_store_cost"] = 0.0 if sel_hour_band == "Day (04:00-24:00)" else city_ue["city"].map(night_stores_city).fillna(0) * launch_days * 2300.0
        city_ue["contribution"] = city_ue["net_rev"] - city_ue["var_cost"] - city_ue["pkg"] - city_ue["night_store_cost"]
        fig3 = px.bar(city_ue, x="city", y="contribution", text_auto=".2s", title="Total Contribution by City (Filtered Scope)",
                      color="contribution", color_continuous_scale=["#DC2626", "#F59E0B", "#16A34A"])
        fig3.update_layout(yaxis_title="Contribution (₹)", template="plotly_white")
        st.plotly_chart(fig3, use_container_width=True)

    with col4:
        wk = f.groupby("week_num", as_index=False).agg(orders=("order_id", "count"), gmv=("gmv", "sum"))
        fig4 = px.bar(wk, x="week_num", y="orders", title="Weekly Delivered Orders (Weeks 1–16)", text_auto=True)
        fig4.update_traces(marker_color="#1E293B")
        fig4.update_layout(xaxis_title="Week #", yaxis_title="Delivered Orders", template="plotly_white")
        st.plotly_chart(fig4, use_container_width=True)

    st.download_button("Download Filtered Summary CSV", city_ue.to_csv(index=False), "executive_city_summary.csv", "text/csv")

# -------------------------------------------------------------------------
# PAGE 2: NIGHT VS DAY ANALYSIS
# -------------------------------------------------------------------------
elif page == "2. Night vs Day Analysis":
    st.subheader("Night vs Day Performance (Since Launch)")
    src = f_launch if len(f_launch) > 0 else f
    nvd = src.groupby("is_night", as_index=False).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        on_time_pct=("is_on_time", "mean"),
        refunded_gmv=("refunded_gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost_per_order", "sum"),
        pkg_cost=("packaging_cost_per_order", "sum"),
    )
    nvd["Band"] = np.where(nvd["is_night"], "Night (00–04)", "Day (04–24)")
    nvd["on_time_pct"] *= 100
    nvd["refund_rate_pct"] = nvd["refunded_gmv"] / nvd["gmv"] * 100
    nvd["night_store_cost"] = np.where(nvd["is_night"], night_store_cost_total, 0.0)
    nvd["contrib_per_order"] = (nvd["net_revenue"] - nvd["rider_cost"] - nvd["pkg_cost"] - nvd["night_store_cost"]) / nvd["orders"]

    st.dataframe(nvd[["Band", "orders", "aov", "on_time_pct", "refund_rate_pct", "contrib_per_order"]].round(2), use_container_width=True)

    hr = src.groupby("order_hour_ist", as_index=False).agg(
        orders=("order_id", "count"),
        aov=("gmv", "mean"),
        on_time_pct=("is_on_time", "mean"),
    )
    hr["on_time_pct"] *= 100
    hr["Band"] = np.where(hr["order_hour_ist"] < 4, "Night", "Day")

    c1, c2 = st.columns(2)
    with c1:
        fig_h1 = px.bar(hr, x="order_hour_ist", y="orders", color="Band", title="Hourly Order Distribution (IST)",
                        color_discrete_map={"Night": "#0F172A", "Day": "#60A5FA"})
        fig_h1.update_layout(template="plotly_white", xaxis=dict(dtick=1))
        st.plotly_chart(fig_h1, use_container_width=True)
    with c2:
        fig_h2 = px.line(hr, x="order_hour_ist", y="aov", markers=True, title="Hourly Average Order Value (₹)")
        fig_h2.update_layout(template="plotly_white", xaxis=dict(dtick=1))
        st.plotly_chart(fig_h2, use_container_width=True)

# -------------------------------------------------------------------------
# PAGE 3: UNIT ECONOMICS
# -------------------------------------------------------------------------
elif page == "3. Unit Economics":
    st.subheader("Unit Economics & Store-Night Cost Allocation (Post-Launch)")
    ue_nvd = pd.read_csv(ROOT_DIR / "outputs/tables/ue_night_vs_day.csv")
    ue_city = pd.read_csv(ROOT_DIR / "outputs/tables/ue_night_by_city.csv")
    ue_store = pd.read_csv(ROOT_DIR / "outputs/tables/ue_night_by_store.csv")
    ue_hour = pd.read_csv(ROOT_DIR / "outputs/tables/ue_by_hour.csv")
    ue_ch = pd.read_csv(ROOT_DIR / "outputs/tables/ue_city_by_hour.csv")

    nr = ue_nvd.loc[ue_nvd["is_night"]].iloc[0]
    fig_wf = go.Figure(go.Waterfall(
        orientation="v",
        measure=["absolute", "relative", "relative", "relative", "total"],
        x=["Net Revenue", "Rider Cost (₹58/ord)", "Packaging (₹7/ord)", "Night Store Cost (896 store-nights)", "Night Contribution"],
        y=[nr["net_revenue"], -nr["rider_cost"], -nr["packaging_cost"], -nr["night_store_cost"], 0],
        text=[f"₹{nr['net_revenue']/1e5:.2f}L", f"-₹{nr['rider_cost']/1e5:.2f}L", f"-₹{nr['packaging_cost']/1e5:.2f}L", f"-₹{nr['night_store_cost']/1e5:.2f}L", f"₹{nr['total_contribution']/1e5:.2f}L"],
        textposition="outside",
    ))
    fig_wf.update_layout(title="Night Operations Revenue-to-Contribution Waterfall (Since Launch)", template="plotly_white", yaxis_title="INR (₹)")
    st.plotly_chart(fig_wf, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_c = px.bar(ue_city, x="city", y="contribution_per_order", color="contribution_per_order",
                       title="Night Contribution per Order by City (₹)", color_continuous_scale=["#DC2626", "#F59E0B", "#16A34A"])
        fig_c.update_layout(template="plotly_white")
        st.plotly_chart(fig_c, use_container_width=True)
    with c2:
        piv = ue_ch.pivot(index="city", columns="order_hour_ist", values="contribution_per_order")
        fig_hm = px.imshow(piv, aspect="auto", color_continuous_scale="RdYlGn", title="Contribution per Order Heatmap (City × Hour IST)")
        st.plotly_chart(fig_hm, use_container_width=True)

    st.markdown("#### Night-Enabled Store Performance (All 16 Stores × 56 Nights = 896 Store-Nights)")
    st.dataframe(ue_store[["store_id", "city", "orders", "orders_per_store_night", "net_revenue", "night_store_cost", "total_contribution", "contribution_per_order"]].round(2), use_container_width=True)
    st.download_button("Download Store Unit Economics CSV", ue_store.to_csv(index=False), "ue_night_by_store.csv", "text/csv")

# -------------------------------------------------------------------------
# PAGE 4: EXPERIMENT ANALYSIS
# -------------------------------------------------------------------------
elif page == "4. Experiment Analysis":
    st.subheader("Free-Delivery vs Control Experiment (Intent-to-Treat)")
    bal = pd.read_csv(ROOT_DIR / "outputs/tables/randomization_balance.csv")
    exp_sum = pd.read_csv(ROOT_DIR / "outputs/tables/experiment_summary.csv")
    exp_wk = pd.read_csv(ROOT_DIR / "outputs/tables/experiment_weekly.csv")

    st.markdown("#### 1. Randomization & Pre-Experiment Balance (Weeks 1–8)")
    st.dataframe(bal, use_container_width=True)

    st.markdown("#### 2. Intent-to-Treat Statistical Results (95% Confidence)")
    st.dataframe(exp_sum, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_wk = go.Figure()
        fig_wk.add_trace(go.Scatter(x=exp_wk["week_num"], y=exp_wk["free_delivery"], mode="lines+markers", name="Free Delivery"))
        fig_wk.add_trace(go.Scatter(x=exp_wk["week_num"], y=exp_wk["control"], mode="lines+markers", name="Control"))
        fig_wk.update_layout(title="Weekly Night Orders per Assigned User (Novelty Decay)", xaxis_title="Week #", yaxis_title="Night Orders / User", template="plotly_white")
        st.plotly_chart(fig_wk, use_container_width=True)
    with c2:
        fig_lift = px.bar(exp_wk, x="week_num", y="lift_pct", title="Weekly Lift % (Free Delivery vs Control) — Decays to 0% by Week 16", text_auto=".1f")
        fig_lift.update_traces(marker_color="#0F172A")
        fig_lift.update_layout(xaxis_title="Week #", yaxis_title="Lift (%)", template="plotly_white")
        st.plotly_chart(fig_lift, use_container_width=True)

# -------------------------------------------------------------------------
# PAGE 5: CUSTOMER ANALYTICS
# -------------------------------------------------------------------------
elif page == "5. Customer Analytics":
    st.subheader("Customer Repeat Behaviour & Night User Daytime Activity")
    bonus_a = pd.read_csv(ROOT_DIR / "outputs/tables/bonus_night_users_daytime.csv")

    night_ord = f_launch[f_launch["is_night"]]
    cust_freq = night_ord.groupby("customer_id", as_index=False)["order_id"].count().rename(columns={"order_id": "night_orders"})
    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi_card("Unique Active Customers", f"{f['customer_id'].nunique():,}")
    with c2: kpi_card("Night Customers", f"{len(cust_freq):,}")
    with c3: kpi_card("Repeat Night Customers (2+)", f"{(cust_freq['night_orders']>=2).sum():,}")
    with c4: kpi_card("Night Repeat Rate", f"{((cust_freq['night_orders']>=2).mean()*100 if len(cust_freq)>0 else 0):.2f}%")

    fig_hist = px.histogram(cust_freq, x="night_orders", nbins=15, title="Night Order Frequency Distribution (Post-Launch)")
    fig_hist.update_traces(marker_color="#0F172A")
    fig_hist.update_layout(template="plotly_white", xaxis_title="Night Orders per Customer", yaxis_title="Customer Count")
    st.plotly_chart(fig_hist, use_container_width=True)

    st.markdown("#### Bonus Analysis: Daytime Behaviour of Night Users vs Day-Only Users")
    st.dataframe(bonus_a, use_container_width=True)

# -------------------------------------------------------------------------
# PAGE 6: DATA QUALITY
# -------------------------------------------------------------------------
elif page == "6. Data Quality":
    st.subheader("Data Quality & Cleaning Pipeline Audit")
    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi_card("Raw Order Rows", "340,249")
    with c2: kpi_card("Cleaned Order Records", "335,647", "After dedup + test removal")
    with c3: kpi_card("Delivered Orders", "316,981", "Excludes 10,005 refunds & 8,661 cancels")
    with c4: kpi_card("UTC Rows Normalized", "102,224", "legacy_pos ('Z' suffix) -> IST")

    st.markdown("#### Data Quality Summary Table")
    st.dataframe(dq_df, use_container_width=True)
    st.markdown("#### City Standardization Mapping")
    st.dataframe(city_map_df, use_container_width=True)

# -------------------------------------------------------------------------
# PAGE 7: BUSINESS QUESTIONS
# -------------------------------------------------------------------------
elif page == "7. Business Questions":
    st.subheader("All 12 Business Questions (SQL-Backed Answers)")
    bq = pd.read_csv(ROOT_DIR / "outputs/business_questions_answers.csv")
    for _, row in bq.iterrows():
        st.markdown(f"**Q{int(row['question_number'])}. {row['business_question']}**")
        st.success(f"**Answer:** {row['final_answer']}")
        st.caption(row["business_interpretation"])
        with st.expander(f"View SQL Query (Q{int(row['question_number'])})"):
            st.code(row["sql_query"], language="sql")
    st.download_button("Download 12 Business Questions CSV", bq.to_csv(index=False), "business_questions_answers.csv", "text/csv")

# -------------------------------------------------------------------------
# PAGE 8: FORECAST & ASK THE DATA
# -------------------------------------------------------------------------
elif page == "8. Forecast & Ask the Data":
    st.subheader("4-Week Night Demand Forecast & Ask the Data")
    fc_df = pd.read_csv(ROOT_DIR / "outputs/tables/bonus_night_forecast.csv")
    eval_df = pd.read_csv(ROOT_DIR / "outputs/tables/bonus_forecast_eval.csv")

    fig_fc = go.Figure()
    hist = fc_df[fc_df["type"] == "Historical"]
    fc = fc_df[fc_df["type"] != "Historical"]
    fig_fc.add_trace(go.Scatter(x=hist["date"], y=hist["actual_orders"], mode="lines", name="Historical Night Orders", line=dict(color="#0F172A")))
    fig_fc.add_trace(go.Scatter(x=fc["date"], y=fc["forecast_orders"], mode="lines", name="4-Week Forecast (Holt-Winters)", line=dict(color="#2563EB", dash="dash")))
    fig_fc.add_trace(go.Scatter(x=pd.concat([fc["date"], fc["date"][::-1]]), y=pd.concat([fc["ci_high"], fc["ci_low"][::-1]]),
                                fill="toself", fillcolor="rgba(37, 99, 235, 0.15)", line=dict(color="rgba(255,255,255,0)"), name="95% Confidence Interval"))
    fig_fc.update_layout(title="4-Week Night Demand Forecast (28 Days Post-Week 16)", template="plotly_white", yaxis_title="Night Orders / Day")
    st.plotly_chart(fig_fc, use_container_width=True)
    st.dataframe(eval_df, use_container_width=True)
    st.caption("Assumptions & Limitations: Assumes current 16 night-enabled stores, stable pricing/promo structure, and no major external holidays.")

    st.markdown("---")
    st.subheader("💬 Ask the Data (Read-Only SQL Assistant)")
    presets = [
        "Which city has the highest night GMV?",
        "What is the most profitable hour?",
        "How much do night orders cost?",
        "Is free delivery improving profitability?",
    ]
    q_input = st.text_input("Ask a question about Zippto Night Owl:", value=presets[0])
    chosen = st.selectbox("Or pick a sample question:", ["(Use text above)"] + presets)
    query_text = q_input if chosen == "(Use text above)" else chosen

    def translate_question_to_sql(q: str):
        ql = q.lower()
        if "highest night gmv" in ql or ("city" in ql and "night" in ql and "gmv" in ql):
            return (
                "SELECT city, COUNT(*) AS night_orders, ROUND(SUM(net_gmv)::numeric, 2) AS night_net_gmv "
                "FROM v_delivered_orders_enriched WHERE is_since_launch = TRUE AND is_night = TRUE "
                "GROUP BY city ORDER BY night_net_gmv DESC;",
                "Ranks cities by post-launch night Net GMV.",
            )
        if "profitable hour" in ql or "hour" in ql:
            return (
                "SELECT order_hour_ist, COUNT(*) AS orders, "
                "ROUND(AVG(net_revenue - rider_cost_per_order - packaging_cost_per_order)::numeric, 2) AS avg_var_contrib_per_order "
                "FROM v_delivered_orders_enriched WHERE is_since_launch = TRUE "
                "GROUP BY order_hour_ist ORDER BY avg_var_contrib_per_order DESC;",
                "Ranks hours by average variable contribution per order (before fixed store-night cost).",
            )
        if "cost" in ql and "night" in ql:
            return (
                "SELECT ROUND(SUM(rider_cost_per_order)::numeric, 2) AS rider_cost, "
                "ROUND(SUM(packaging_cost_per_order)::numeric, 2) AS packaging_cost, "
                "(16 * 56 * 2300.00) AS fixed_night_store_cost "
                "FROM v_delivered_orders_enriched WHERE is_since_launch = TRUE AND is_night = TRUE;",
                "Shows total variable (rider + packaging) and fixed night store costs since launch.",
            )
        if "free delivery" in ql or "experiment" in ql:
            return (
                "SELECT experiment_group, COUNT(*) AS night_orders, "
                "ROUND(AVG(net_revenue - rider_cost_per_order - packaging_cost_per_order)::numeric, 2) AS avg_var_contrib_per_order "
                "FROM v_delivered_orders_enriched WHERE is_since_launch = TRUE AND is_night = TRUE "
                "GROUP BY experiment_group;",
                "Compares night order volume and variable contribution per order between free_delivery and control.",
            )
        return (
            "SELECT city, COUNT(*) AS delivered_orders, ROUND(SUM(net_gmv)::numeric, 2) AS net_gmv "
            "FROM v_delivered_orders_enriched WHERE is_since_launch = TRUE GROUP BY city ORDER BY net_gmv DESC;",
            "Default summary: post-launch delivered orders and Net GMV by city.",
        )

    sql_gen, expl = translate_question_to_sql(query_text)
    # Enforce read-only SELECT guard
    if not sql_gen.strip().upper().startswith("SELECT") or re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT)\b", sql_gen, re.I):
        st.error("Blocked: Only read-only SELECT queries are permitted.")
    else:
        st.code(sql_gen, language="sql")
        st.info(expl)
        with get_engine().connect() as conn:
            res_df = pd.read_sql(text(sql_gen), conn)
        st.dataframe(res_df, use_container_width=True)
