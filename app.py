"""
Zippto Night Owl - Streamlit dashboard.
Reads the pre-aggregated tables produced by analysis/analysis.py (app_data/*.csv, results.json),
so the app stays fast on Streamlit Community Cloud and every number matches the report.
"""
import json, os
import pandas as pd
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = HERE

st.set_page_config(page_title="Zippto Night Owl - does night delivery make money?",
                   page_icon="🌙", layout="wide")

@st.cache_data
def load():
    cube = pd.read_csv(os.path.join(DATA, "cube.csv"))
    hours = pd.read_csv(os.path.join(DATA, "hour_city.csv"))
    trend = pd.read_json(os.path.join(DATA, "trend.json"))
    res = json.load(open(os.path.join(HERE, "results.json")))
    return cube, hours, trend, res

cube, hours, trend, res = load()
A = res["answers"]

st.title("Zippto Night Owl — does midnight–4 AM delivery make money?")
st.caption("India AI Open, Round 2 · Data Analyst track · 316,981 cleaned delivered orders, 3 Aug – 22 Nov 2026")

st.error(
    f"**Answer: no, not as it runs today.** A night order loses **₹{abs(A['q6_cm_per_order']['night']['cm_per_order'])}** "
    f"of contribution margin while a day order makes **₹{A['q6_cm_per_order']['day']['cm_per_order']}**. "
    f"Night is only **{A['q3_night_share_pct']}%** of orders and **{A['q8_night_repeat']['repeat_rate_pct']}%** of night "
    "customers come back, so this is a cost problem, not a demand problem. Free delivery lifts night orders by "
    f"**{A['q12_experiment']['lift_pct']}%**, but the lift is gone by week 8 and the subsidised arm loses more per order."
)

c1, c2, c3, c4 = st.columns(4)
c1.selectbox("City", ["All"] + sorted(cube["city"].unique().tolist()), key="city")
c2.selectbox("Hour band", ["All"] + sorted(cube["band"].unique().tolist()), key="band",
             index=1 + sorted(cube["band"].unique().tolist()).index("Night (00-04)"))
weeks = sorted(cube["week_no"].unique().tolist())
c3.selectbox("Week", ["All"] + weeks, key="week",
             format_func=lambda w: w if w == "All" else (f"Week {w}" if w > 0 else f"Pre-launch {w}"))
c4.selectbox("Experiment group", ["All"] + sorted(cube["group"].unique().tolist()), key="group",
             format_func=lambda g: g if g == "All" else g.replace("_", " "))

f = cube.copy()
if st.session_state.city != "All":
    f = f[f.city == st.session_state.city]
if st.session_state.band != "All":
    f = f[f.band == st.session_state.band]
if st.session_state.week != "All":
    f = f[f.week_no == st.session_state.week]
if st.session_state.group != "All":
    f = f[f.group == st.session_state.group]

orders = int(f["orders"].sum())
gmv = float(f["gmv"].sum())
cm = float(f["cm_total"].sum())
aov = gmv / orders if orders else 0
cmo = cm / orders if orders else 0
ontime = (f["on_time_pct"] * f["orders"]).sum() / orders if orders else 0
night_share = 100 * f["night_orders"].sum() / orders if orders else 0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Orders", f"{orders:,}")
k2.metric("GMV", f"₹{gmv:,.0f}")
k3.metric("AOV", f"₹{aov:,.0f}")
k4.metric("CM / order", f"₹{cmo:,.2f}", delta=f"{'loss' if cmo < 0 else 'profit'} per order", delta_color="inverse")
k5.metric("CM total", f"₹{cm:,.0f}")
k6.metric("On-time", f"{ontime:.2f}%")

st.divider()
left, right = st.columns(2)

with left:
    st.subheader("Contribution margin per order by city")
    by_city = (f.groupby("city").apply(lambda d: d["cm_total"].sum() / max(d["orders"].sum(), 1))
               .rename("CM per order").sort_values())
    st.bar_chart(by_city, color="#FF5A5F", height=260)
    st.caption("Night orders only unless the hour band filter is changed. Negative bars are losses.")

with right:
    st.subheader("Contribution margin per order by week")
    by_week = (f.groupby("week_no").apply(lambda d: d["cm_total"].sum() / max(d["orders"].sum(), 1))
               .rename("CM per order"))
    st.bar_chart(by_week, color="#C7F53F", height=260)
    st.caption("Week 1 is the first week after the 28 September launch; weeks ≤ 0 are pre-launch.")

st.divider()
st.subheader("Trend since launch: night margin against day margin, week by week")
t = trend.copy()
t["label"] = t["week"].map(lambda w: f"W{w}")
st.line_chart(t.set_index("label")[["night_cm", "day_cm"]], height=280,
              color=["#FF5A5F", "#3DDC97"])
st.caption("Night margin never crosses zero and gets slightly worse; day margin is flat. This is a trend, not one bad week.")

l1, l2 = st.columns(2)
with l1:
    st.subheader("Free-delivery lift, week by week")
    st.bar_chart(t.set_index("label")[["lift"]], height=240, color="#C7F53F")
    st.caption("Night orders per assigned user, free delivery over control, in percent.")
with l2:
    st.subheader("Cumulative night loss")
    t["cumulative"] = (t["night_cm"] * t["night_orders"]).cumsum()
    st.line_chart(t.set_index("label")[["cumulative"]], height=240, color="#FF5A5F")
    st.caption("Contribution margin lost by night delivery since launch, added up week by week.")

st.divider()
st.subheader("Orders and margin by hour of day")
h = hours if st.session_state.city == "All" else hours[hours.city == st.session_state.city]
h = (h.groupby("hour").apply(lambda d: pd.Series({
        "orders": d["orders"].sum(),
        "CM per order": d["cm_total"].sum() / max(d["orders"].sum(), 1)})))
st.bar_chart(h[["orders"]], height=240, color="#4C6FFF")
st.line_chart(h[["CM per order"]], height=200, color="#FF5A5F")
st.caption("Bars are orders; the line is contribution margin per order. Night is 00:00–03:59 IST.")

st.divider()
st.subheader("Detail table")
detail = (f.assign(slice=f["city"] + " · " + f["band"])
          .groupby("slice")
          .apply(lambda d: pd.Series({
              "Orders": d["orders"].sum(),
              "GMV": round(d["gmv"].sum()),
              "AOV": round(d["gmv"].sum() / max(d["orders"].sum(), 1)),
              "CM / order": round(d["cm_total"].sum() / max(d["orders"].sum(), 1), 2),
              "CM total": round(d["cm_total"].sum()),
              "On-time %": round((d["on_time_pct"] * d["orders"]).sum() / max(d["orders"].sum(), 1), 2)}))
          .sort_values("CM / order"))
st.dataframe(detail, use_container_width=True)

st.caption("Source: Zippto Night Owl dataset v1.1. Margin = 22% of (GMV − discount) + delivery fee, minus rider cost "
           "for that hour, ₹7 packaging and the ₹2,300 store-night charge. Full method and the 12 answers: "
           "README.md, answers.md and report.pdf in the repository.")
