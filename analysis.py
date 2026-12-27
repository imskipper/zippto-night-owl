"""
Zippto Night Owl - India AI Open Round 2 (Data Analyst)
One script: clean the data, answer the 12 questions, build the margin model,
run the experiment readout, and write out every number the README, the
dashboard and the report use.

Run:  python3 analysis/analysis.py
Input: data/*.csv, data/cost_sheet.json  (dataset v1.1)
Output: build/results.json, build/tables/*.csv, build/charts/*.png
"""
import json, os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "build")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(OUT, "charts"), exist_ok=True)
os.makedirs(os.path.join(OUT, "tables"), exist_ok=True)

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")          # night delivery launched, week 9
IST = pd.Timedelta(hours=5, minutes=30)

log = {}                                              # data-quality audit trail

# ---------------------------------------------------------------- 1. load
orders = pd.read_csv(os.path.join(DATA, "orders.csv"))
customers = pd.read_csv(os.path.join(DATA, "customers.csv"))
stores = pd.read_csv(os.path.join(DATA, "stores.csv"))
riders = pd.read_csv(os.path.join(DATA, "riders.csv"))
exp = pd.read_csv(os.path.join(DATA, "experiment_assignment.csv"))
rider_cost = pd.read_csv(os.path.join(DATA, "cost_rider_by_hour.csv"))
cost = json.load(open(os.path.join(DATA, "cost_sheet.json")))

GM = cost["gross_margin_on_goods"]                     # 0.22
PACK = cost["packaging_cost_per_order"]                # 7.0
NIGHT_STORE = cost["night_store_cost_per_store_per_night_inr"]  # 2300.0

log["raw_rows"] = int(len(orders))

# ---------------------------------------------------------------- 2. timestamps
# Two source systems write the same clock differently: app rows are already IST,
# legacy_pos rows are UTC (trailing Z). A legacy row and its app twin are the same
# order with the same wall-clock moment, 5:30 apart, which proves the offset.
raw_ts = orders["created_at"].astype(str)
is_utc = raw_ts.str.endswith("Z")
log["raw_rows_utc"] = int(is_utc.sum())                # Q11
log["raw_rows_ist"] = int((~is_utc).sum())
log["utc_source_systems"] = sorted(orders.loc[is_utc, "source_system"].unique().tolist())

ts = pd.to_datetime(raw_ts.str.replace("Z", "", regex=False), errors="coerce", format="mixed")
ts = ts.where(~is_utc, ts + IST)                       # UTC -> IST
orders["ts_ist"] = ts
log["bad_timestamps"] = int(ts.isna().sum())
orders = orders[ts.notna()].copy()

# ---------------------------------------------------------------- 3. city spellings
CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
before_cities = orders["city"].nunique()
orders["city_raw"] = orders["city"]
orders["city"] = orders["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
log["city_spellings_raw"] = int(before_cities)
log["city_spellings_clean"] = int(orders["city"].nunique())
log["city_spelling_counts"] = {k: int(v) for k, v in
                               orders["city_raw"].astype(str).str.strip().value_counts().items()}
log["unknown_city_rows"] = int(orders["city"].isna().sum())
orders = orders[orders["city"].notna()].copy()

# ---------------------------------------------------------------- 4. test orders
log["test_order_rows"] = int(orders["is_test"].sum())
orders = orders[~orders["is_test"]].copy()

# ---------------------------------------------------------------- 5. duplicates
# A duplicate is the same order_id delivered twice by the two source systems
# (the UTC row and the IST row). After the timestamp fix the pair is identical
# apart from city spelling, so we keep the first row per order_id.
log["rows_after_test_removal"] = int(len(orders))
dupe_mask = orders.duplicated(subset=["order_id"], keep="first")
log["duplicate_order_rows_removed"] = int(dupe_mask.sum())   # Q10
orders = orders[~dupe_mask].copy()
log["exact_full_row_dupes"] = int(orders.duplicated().sum())
log["rows_after_dedupe"] = int(len(orders))

# ---------------------------------------------------------------- 6. refunds
# Refunds are separate negative rows with their own order_id ("O...-R") pointing
# back at the delivered order. Keep them aside; they are not "orders".
orders["is_refund"] = orders["status"].eq("REFUNDED") | orders["order_id"].astype(str).str.endswith("-R")
orders["base_order_id"] = orders["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
refunds = orders[orders["is_refund"]].copy()
orders = orders[~orders["is_refund"]].copy()

log["refund_rows"] = int(len(refunds))
log["refund_gmv_total"] = float(refunds["gmv"].sum())
log["refund_rows_without_parent"] = int((~refunds["base_order_id"].isin(orders["order_id"])).sum())
refunds["hour"] = refunds["ts_ist"].dt.hour
refunds["is_night"] = refunds["hour"].between(0, 3)
refunds["since_launch"] = refunds["ts_ist"] >= LAUNCH

# statuses left: DELIVERED / CANCELLED
log["status_counts_after_clean"] = {k: int(v) for k, v in orders["status"].value_counts().items()}
orders = orders[orders["status"].eq("DELIVERED")].copy()
log["delivered_orders_all16w"] = int(len(orders))            # Q1

# ---------------------------------------------------------------- 7. flags
orders["hour"] = orders["ts_ist"].dt.hour
orders["date"] = orders["ts_ist"].dt.normalize()
orders["is_night"] = orders["hour"].between(0, 3)            # 00:00-03:59 IST
orders["since_launch"] = orders["ts_ist"] >= LAUNCH
orders["on_time"] = orders["delivered_minutes"] <= orders["promised_minutes"]
orders["net_gmv"] = orders["gmv"] - orders["discount"] * 0   # placeholder, see below
orders["band"] = np.where(orders["is_night"], "Night (00-04)", "Day (04-24)")
orders["week"] = ((orders["ts_ist"] - LAUNCH).dt.days // 7 + 1).where(orders["since_launch"], 0)
# weeks before launch are numbered negative so the chart reads left to right
orders["week_no"] = np.where(
    orders["since_launch"],
    ((orders["ts_ist"] - LAUNCH).dt.days // 7 + 1),
    ((orders["ts_ist"] - pd.Timestamp("2026-08-03 00:00:00")).dt.days // 7) - 8,
)

# ---------------------------------------------------------------- 8. margin
# net revenue = 22% of (GMV - discount) + delivery fee
orders["net_revenue"] = GM * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
orders["rider_cost"] = orders["hour"].map(rider_cost.set_index("hour")["rider_cost_per_order"])
orders["packaging_cost"] = PACK
orders["store_night_cost"] = 0.0

# night store cost: every night-enabled store costs 2300 for every night since
# launch, whether or not that store-night has orders. Each store-night's 2300 is
# spread over the orders that store actually took that night; a store-night with
# no orders still costs its 2300 and is spread over that city's night orders.
night_stores = int(stores["night_enabled"].sum())
launch_night_dates = pd.date_range(LAUNCH.normalize(), orders["date"].max(), freq="D")
store_nights = night_stores * len(launch_night_dates)
night_orders_mask = orders["since_launch"] & orders["is_night"]
n_night_orders = int(night_orders_mask.sum())
night_cost_total = NIGHT_STORE * store_nights

night_orders = orders[night_orders_mask].copy()
night_orders["n"] = night_orders.groupby(["store_id", "date"])["order_id"].transform("size")
night_orders["store_night_cost"] = NIGHT_STORE / night_orders["n"]
orders.loc[night_orders.index, "store_night_cost"] = night_orders["store_night_cost"]

# store-nights with no orders at all: cost with no order to carry it
seen = set(map(tuple, night_orders[["store_id", "date"]].drop_duplicates().values))
enabled = stores.loc[stores["night_enabled"], ["store_id", "city"]]
empty = [(sid, city, d) for sid, city in enabled.values for d in launch_night_dates
         if (sid, d) not in seen]
empty_cost = NIGHT_STORE * len(empty)
if empty:
    empty_by_city = pd.Series([c for _, c, _ in empty]).value_counts()
    night_city_orders = night_orders.groupby("city").size()
    for city, k in empty_by_city.items():
        add = NIGHT_STORE * k / max(int(night_city_orders.get(city, 0)), 1)
        m = night_orders["city"].eq(city)
        orders.loc[night_orders.index[m], "store_night_cost"] += add
per_night_order_store_cost = float(night_orders["store_night_cost"].mean())

orders["contribution_margin"] = (orders["net_revenue"] - orders["rider_cost"]
                                 - orders["packaging_cost"] - orders["store_night_cost"])

log["night_enabled_stores"] = night_stores
log["launch_nights"] = int(len(launch_night_dates))
log["store_nights"] = int(store_nights)
log["night_store_cost_total"] = float(night_cost_total)
log["store_cost_per_night_order"] = float(per_night_order_store_cost)

# store-nights with zero orders (pure cost, no order to carry it)
night_orders = orders[night_orders_mask]
observed = night_orders.groupby(["store_id", "date"]).size()
log["store_nights_with_zero_orders"] = int(len(empty))
log["empty_store_night_cost"] = float(empty_cost)

sl = orders[orders["since_launch"]].copy()            # everything "since launch"

def r2(x, n=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)

res = {"log": log}

# ---------------------------------------------------------------- 9. the 12 answers
q = {}

# Q2 net GMV by city since launch (GMV minus refunds)
gmv_city = sl.groupby("city")["gmv"].sum()
ref_city = refunds[refunds["ts_ist"] >= LAUNCH].groupby("city")["gmv"].sum()
net_city = (gmv_city.add(ref_city, fill_value=0)).sort_values(ascending=False)
q["q2_net_gmv_by_city"] = [{"city": c, "net_gmv": r2(net_city[c]), "gmv": r2(gmv_city.get(c, 0)),
                            "refunds": r2(ref_city.get(c, 0))} for c in net_city.index]

# Q3 night share of orders since launch
q["q3_night_share_pct"] = r2(100 * sl["is_night"].mean())

# Q4 AOV night vs day since launch
q["q4_aov"] = {b: r2(g.loc[g["is_night"], "gmv"].mean() if b == "night" else g.loc[~g["is_night"], "gmv"].mean())
               for b, g in [("night", sl), ("day", sl)]}

# Q5 on-time %
q["q5_on_time_pct"] = {"night": r2(100 * sl.loc[sl["is_night"], "on_time"].mean()),
                       "day": r2(100 * sl.loc[~sl["is_night"], "on_time"].mean())}

# Q6 contribution margin per order
cm = sl.groupby("band")["contribution_margin"].agg(["mean", "count", "sum"])
q["q6_cm_per_order"] = {("night" if "Night" in i else "day"): {
    "cm_per_order": r2(row["mean"]), "orders": int(row["count"]), "total_cm": r2(row["sum"])}
    for i, row in cm.iterrows()}

# margin build-up (waterfall numbers) night vs day
def buildup(df):
    return {
        "orders": int(len(df)),
        "gmv_per_order": r2(df["gmv"].mean()),
        "discount_per_order": r2(df["discount"].mean()),
        "net_revenue_per_order": r2(df["net_revenue"].mean()),
        "rider_per_order": r2(df["rider_cost"].mean()),
        "packaging_per_order": r2(df["packaging_cost"].mean()),
        "store_night_per_order": r2(df["store_night_cost"].mean()),
        "cm_per_order": r2(df["contribution_margin"].mean()),
    }
q["q6_margin_buildup"] = {"night": buildup(sl[sl["is_night"]]), "day": buildup(sl[~sl["is_night"]])}

# Q7 city with most negative CM per night order
night_city = sl[sl["is_night"]].groupby("city")["contribution_margin"].agg(["mean", "count"])
night_city = night_city.sort_values("mean")
q["q7_city_cm_per_night_order"] = [{"city": c, "cm_per_night_order": r2(r["mean"]), "night_orders": int(r["count"])}
                                   for c, r in night_city.iterrows()]
q["q7_worst_city"] = night_city.index[0]

# Q8 night repeat rate
night_cust = sl[sl["is_night"]].groupby("customer_id").size()
q["q8_night_repeat"] = {"night_customers": int(len(night_cust)),
                        "repeat_customers_2plus": int((night_cust >= 2).sum()),
                        "repeat_rate_pct": r2(100 * (night_cust >= 2).mean())}

# Q9 refund rate
ref_sl = refunds[refunds["since_launch"]]
def refund_rate(is_night_flag):
    g = sl.loc[sl["is_night"].eq(is_night_flag), "gmv"].sum()
    r = -ref_sl.loc[ref_sl["is_night"].eq(is_night_flag), "gmv"].sum()
    return r2(100 * r / g), r2(g), r2(r)
n_rate, n_gmv, n_ref = refund_rate(True)
d_rate, d_gmv, d_ref = refund_rate(False)
q["q9_refund_rate_pct"] = {"night": n_rate, "day": d_rate,
                           "night_gmv": n_gmv, "night_refunded_gmv": n_ref,
                           "day_gmv": d_gmv, "day_refunded_gmv": d_ref}

# Q10 / Q11
q["q10_duplicate_rows_removed"] = log["duplicate_order_rows_removed"]
q["q11_raw_rows_utc"] = log["raw_rows_utc"]
q["q1_delivered_orders"] = log["delivered_orders_all16w"]

# Q12 experiment
sl2 = sl.merge(exp, on="customer_id", how="left")
assigned = exp["experiment_group"].value_counts().to_dict()
grp = sl2.dropna(subset=["experiment_group"])
night_by_grp = grp[grp["is_night"]].groupby("experiment_group").size().to_dict()
per_user = {g: night_by_grp.get(g, 0) / assigned[g] for g in assigned}
lift = 100 * (per_user["free_delivery"] / per_user["control"] - 1)
q["q12_experiment"] = {
    "assigned_users": {k: int(v) for k, v in assigned.items()},
    "night_orders": {k: int(v) for k, v in night_by_grp.items()},
    "night_orders_per_user": {k: r2(v, 3) for k, v in per_user.items()},
    "lift_pct": r2(lift),
}

res["answers"] = q

# ---------------------------------------------------------------- 10. tables for the dashboard
def agg_table(df, keys):
    g = df.groupby(keys).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        net_gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        cm_per_order=("contribution_margin", "mean"),
        cm_total=("contribution_margin", "sum"),
        on_time_pct=("on_time", lambda s: 100 * s.mean()),
        night_share_pct=("is_night", lambda s: 100 * s.mean()),
    ).reset_index()
    for c in ["gmv", "net_gmv", "aov", "cm_per_order", "cm_total", "on_time_pct", "night_share_pct"]:
        g[c] = g[c].round(2)
    return g

city_band = agg_table(sl, ["city", "band"])
week_band = agg_table(sl, ["week_no", "band"])
hour_tab = sl.groupby("hour").agg(orders=("order_id", "count"), gmv=("gmv", "sum"),
                                  cm_per_order=("contribution_margin", "mean"),
                                  aov=("gmv", "mean")).reset_index()
hour_tab = hour_tab.round(2)
city_tab = agg_table(sl, ["city"]).sort_values("cm_total")
exp_tab = (sl2.dropna(subset=["experiment_group"]).groupby(["experiment_group", "band"])
           .agg(users=("customer_id", "nunique"), orders=("order_id", "count"),
                orders_per_user=("order_id", lambda s: len(s)),
                aov=("gmv", "mean"), cm_per_order=("contribution_margin", "mean"),
                on_time_pct=("on_time", lambda s: 100 * s.mean())).reset_index().round(2))

# cube for the dashboard filters: city x band x week x experiment group
cube = (sl2.assign(group=sl2["experiment_group"].fillna("unassigned"))
        .groupby(["city", "band", "week_no", "group"])
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
             cm_per_order=("contribution_margin", "mean"), cm_total=("contribution_margin", "sum"),
             on_time_pct=("on_time", lambda s: 100 * s.mean()),
             night_orders=("is_night", "sum"))
        .reset_index().round(2))
cube.to_csv(os.path.join(OUT, "tables", "cube.csv"), index=False)
hour_city = (sl.groupby(["hour", "city"]).agg(orders=("order_id","count"), gmv=("gmv","sum"),
             cm_total=("contribution_margin","sum"), aov=("gmv","mean")).reset_index().round(2))
hour_city.to_csv(os.path.join(OUT, "tables", "hour_city.csv"), index=False)

for name, df in [("city_band", city_band), ("week_band", week_band), ("hour", hour_tab),
                 ("city", city_tab), ("experiment", exp_tab)]:
    df.to_csv(os.path.join(OUT, "tables", name + ".csv"), index=False)

# ---------------------------------------------------------------- 11. experiment deep dive
# randomisation check, effect on conversion / frequency / AOV / margin, novelty
pre = orders[orders["ts_ist"] < LAUNCH].merge(exp, on="customer_id", how="left").dropna(subset=["experiment_group"])
post = sl2.dropna(subset=["experiment_group"])

def ratio_ci(num_df):
    """difference in means of per-user night orders, with a 95% CI"""
    a = num_df[num_df["experiment_group"] == "free_delivery"]
    b = num_df[num_df["experiment_group"] == "control"]
    na, nb = assigned["free_delivery"], assigned["control"]
    ma, mb = len(a) / na, len(b) / nb
    se = np.sqrt(ma / na + mb / nb)                       # Poisson-ish approximation
    return ma, mb, 100 * (ma / mb - 1), 100 * (1.96 * se / mb)

ma, mb, lift_pct, ci = ratio_ci(post[post["is_night"]])
conv = {
    "free_delivery_night_orders_per_user": r2(ma, 3),
    "control_night_orders_per_user": r2(mb, 3),
    "lift_pct": r2(lift_pct),
    "ci95_pct_points": r2(ci),
}

# randomisation check: pre-launch behaviour should be identical between groups
pre_night = pre[pre["hour"].between(0, 3)]
pre_aov = pre["gmv"].mean()
pre_aov_by = pre.groupby("experiment_group")["gmv"].mean().to_dict()
pre_night_rate = {g: 100 * d["hour"].between(0, 3).mean() for g, d in pre.groupby("experiment_group")}

# novelty: week-by-week lift in night orders per user
novelty = []
for w, d in post[post["is_night"]].groupby("week_no"):
    if w < 1:
        continue
    a = len(d[d["experiment_group"] == "free_delivery"]) / assigned["free_delivery"]
    b = len(d[d["experiment_group"] == "control"]) / assigned["control"]
    novelty.append({"week": int(w), "free_delivery": r2(a, 3), "control": r2(b, 3),
                    "lift_pct": r2(100 * (a / b - 1))})

# margin of the experiment arm
exp_margin = post.groupby(["experiment_group", "band"])["contribution_margin"].mean().round(2).to_dict()
exp_margin = {f"{g}|{b}": v for (g, b), v in exp_margin.items()}
# delivery fee actually waived?
fee = post.groupby(["experiment_group", "band"])["delivery_fee"].mean().round(2).to_dict()
fee = {f"{g}|{b}": v for (g, b), v in fee.items()}

res["experiment_detail"] = {
    "conversion": conv, "pre_aov_by_group": {k: r2(v) for k, v in pre_aov_by.items()},
    "pre_night_rate_pct_by_group": {k: r2(v) for k, v in pre_night_rate.items()},
    "novelty": novelty, "cm_per_order": exp_margin, "delivery_fee_mean": fee,
}

# ---------------------------------------------------------------- 12. data quality table
dq = [
    ("Raw rows in orders.csv", log["raw_rows"], "every row, as delivered"),
    ("Test orders removed", log["test_order_rows"], "is_test = True"),
    ("Duplicate order rows removed", log["duplicate_order_rows_removed"], "same order_id from both source systems"),
    ("Refund rows separated", log["refund_rows"], "status REFUNDED, negative GMV, own -R id"),
    ("Cancelled orders excluded", log["status_counts_after_clean"].get("CANCELLED", 0), "status CANCELLED"),
    ("City spellings collapsed", log["city_spellings_raw"], f"{log['city_spellings_raw']} spellings -> {log['city_spellings_clean']} cities"),
    ("Rows stamped in UTC", log["raw_rows_utc"], "legacy_pos, +5:30 applied"),
    ("Delivered orders kept", log["delivered_orders_all16w"], "the working table"),
]
res["data_quality"] = [{"issue": a, "rows": int(b), "note": c} for a, b, c in dq]

# ---------------------------------------------------------------- 13. save
with open(os.path.join(OUT, "results.json"), "w") as f:
    json.dump(res, f, indent=2)

print(json.dumps({"answers": res["answers"], "log": {k: log[k] for k in
      ["raw_rows", "duplicate_order_rows_removed", "raw_rows_utc", "delivered_orders_all16w",
       "store_nights", "store_cost_per_night_order", "store_nights_with_zero_orders"]}},
      indent=2))
print("\nexperiment:", json.dumps(res["experiment_detail"], indent=2))
