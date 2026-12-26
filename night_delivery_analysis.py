
import json
import numpy as np
import pandas as pd
from scipy import stats


def run_pipeline(data_dir=".", out_dir="powerbi/data"):
    import os
    os.makedirs(out_dir, exist_ok=True)

    # Load raw data
    orders_raw = pd.read_csv(f"{data_dir}/orders.csv")
    customers = pd.read_csv(f"{data_dir}/customers.csv")
    stores = pd.read_csv(f"{data_dir}/stores.csv")
    riders = pd.read_csv(f"{data_dir}/riders.csv")
    exp = pd.read_csv(f"{data_dir}/experiment_assignment.csv")
    rider_cost_df = pd.read_csv(f"{data_dir}/cost_rider_by_hour.csv")
    with open(f"{data_dir}/cost_sheet.json", "r") as fp:
        cost_sheet = json.load(fp)

    print("=== M1: DATA QUALITY AUDIT ===")
    print(f"Raw orders rows: {len(orders_raw):,}")

    # Issue 1: Mixed UTC and IST timestamps
    is_utc = orders_raw["created_at"].astype(str).str.endswith("Z")
    n_utc = int(is_utc.sum())
    df = orders_raw.copy()
    utc_ts = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    ist_ts = pd.to_datetime(df.loc[~is_utc, "created_at"])
    df["created_at_ist"] = pd.NaT
    df.loc[is_utc, "created_at_ist"] = utc_ts
    df.loc[~is_utc, "created_at_ist"] = ist_ts
    print(f"UTC timestamps converted to IST (legacy_pos): {n_utc:,}")

    # Issue 2: Non-standard city spellings (whitespace, case, aliases)
    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    non_std_city = int((~df["city"].isin(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])).sum())
    df["city_clean"] = df["city"].astype(str).str.strip().str.lower().map(city_map)
    assert df["city_clean"].isna().sum() == 0, "Unmapped city found!"
    print(f"Non-standard city spellings standardized: {non_std_city:,}")

    # Issue 3: Duplicate order_id rows
    n_dup_id = int(df.duplicated(subset=["order_id"], keep="first").sum())
    n_dup_full = int(df.duplicated(keep="first").sum())
    df = df.drop_duplicates(subset=["order_id"], keep="first").copy()
    print(f"Duplicate order_id rows removed: {n_dup_id:,} (exact full-row duplicates: {n_dup_full:,})")

    # Issue 4: Test orders
    n_test = int(df["is_test"].sum())
    df = df[~df["is_test"]].copy()
    print(f"Test orders removed: {n_test:,}")

    # Issue 5 & 6: Separate Refunds & remove Cancelled
    refunds = df[df["status"] == "REFUNDED"].copy()
    cancelled = df[df["status"] == "CANCELLED"].copy()
    delivered = df[df["status"] == "DELIVERED"].copy()
    print(f"Refund rows separated: {len(refunds):,}")
    print(f"Cancelled orders removed: {len(cancelled):,}")
    print(f"Final cleaned delivered orders (16 weeks): {len(delivered):,}")

    # Time & feature engineering
    launch_dt = pd.Timestamp("2026-09-28 00:00:00")
    for frame in (delivered, refunds):
        frame["hour_ist"] = frame["created_at_ist"].dt.hour
        frame["is_night"] = frame["hour_ist"].isin([0, 1, 2, 3])
        frame["hour_band"] = np.where(frame["is_night"], "Night (00-04 IST)", "Day (04-24 IST)")
        frame["date_ist"] = frame["created_at_ist"].dt.normalize()
        frame["since_launch"] = frame["created_at_ist"] >= launch_dt
        frame["week_start"] = frame["created_at_ist"].dt.to_period("W-SUN").dt.start_time

    # Join cost sheet, stores, experiment group
    delivered = delivered.merge(rider_cost_df.rename(columns={"hour": "hour_ist"}), on="hour_ist", how="left")
    delivered = delivered.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    delivered = delivered.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    gm = cost_sheet["gross_margin_on_goods"]
    pkg = cost_sheet["packaging_cost_per_order"]
    night_store_rate = cost_sheet["night_store_cost_per_store_per_night_inr"]

    delivered["net_revenue"] = gm * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    delivered["packaging_cost"] = pkg
    delivered["cm_before_store"] = delivered["net_revenue"] - delivered["rider_cost_per_order"] - delivered["packaging_cost"]
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    # Build store_nights table for fixed night store cost (including 0-order store-nights)
    sl = delivered[delivered["since_launch"]].copy()
    ref_sl = refunds[refunds["since_launch"]].copy()
    all_dates = pd.date_range(launch_dt, sl["date_ist"].max(), freq="D")
    night_stores = stores[stores["night_enabled"]][["store_id", "city"]].copy()
    store_nights = night_stores.assign(key=1).merge(
        pd.DataFrame({"date_ist": all_dates, "key": 1}), on="key"
    ).drop(columns=["key"])
    store_nights["night_store_cost"] = night_store_rate
    store_nights["week_start"] = store_nights["date_ist"].dt.to_period("W-SUN").dt.start_time

    # Save cleaned tables for Power BI
    delivered.to_csv(f"{out_dir}/fact_orders_delivered.csv", index=False)
    refunds.to_csv(f"{out_dir}/fact_refunds.csv", index=False)
    store_nights.to_csv(f"{out_dir}/fact_store_nights.csv", index=False)
    stores.to_csv(f"{out_dir}/dim_stores.csv", index=False)
    customers.to_csv(f"{out_dir}/dim_customers.csv", index=False)
    exp.to_csv(f"{out_dir}/dim_experiment.csv", index=False)
    print(f"\nExported Power BI datasets to {out_dir}/")


if __name__ == "__main__":
    run_pipeline()
