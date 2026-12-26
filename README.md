# 🌙 Night Delivery Business Case & Analytics Dashboard

An end-to-end analytics project evaluating the unit economics, operational SLA performance, and experiment readout of a late-night delivery launch (**00:00–04:00 IST**) across four cities (**Bengaluru, Mumbai, Gurugram, Hyderabad**).

The project combines **Python** (data cleaning & EDA), **SQL** (metric validation & 12 business questions), and **Power BI** (star-schema data modeling, null-safe DAX measures, and an interactive 3-page executive dashboard).

---

## 📊 Key Findings

* **Unit Economics:** Night orders (00:00–04:00 IST) show a **−₹21.52** contribution margin per order (after allocating fixed night store costs of ₹2,300 × 16 night-enabled stores × 56 nights = **₹2.06M**), compared to **+₹97.17** for Day orders.
* **Retention & Repeat Usage:** Night delivery drives strong stickiness with an **85.72% Night Repeat Rate** (7,687 of 8,968 night customers placed 2+ night orders).
* **Free Delivery Experiment:** The `free_delivery` treatment group achieved a **+14.85% lift** in night orders per user versus `control`, though the lift shows a clear **novelty decay** across subsequent weeks.

---

## 🗂️ Data Sources

| File | Description |
| :--- | :--- |
| `orders.csv` | Transactional order logs (timestamps in UTC, GMV, discount, delivery fee, status, SLA minutes) |
| `customers.csv` | Customer dimension table with standardized city names |
| `stores.csv` | Store metadata including `night_enabled` flags (16 night-enabled stores) |
| `riders.csv` | Rider dimension table |
| `experiment_assignment.csv` | A/B test assignments (`free_delivery` vs. `control`) at the customer level |
| `cost_rider_by_hour.csv` | Tiered hourly rider cost per order |
| `cost_sheet.json` | Commission rates, packaging cost, and fixed night store cost parameters |

---

## 🧹 Data Cleaning & Transformation Rules

* **Timezone Conversion:** Converted `created_at` from UTC to **IST (+05:30)** (`created_at_ist`).
* **Helper Columns:**
  * `hour_ist`: Extracted hour (0–23) in IST.
  * `is_night`: Boolean flag for orders placed between **00:00 and 04:00 IST** (`hour_ist < 4`).
  * `week_start`: Monday of each order's week (`DATEVALUE` / `Date.StartOfWeek`).
  * `on_time`: Boolean comparing `delivered_minutes <= promised_minutes` (null-safe for cancelled/refunded orders).
  * `since_launch`: Flag identifying post-launch experiment window (56 nights).
* **Standardization:** Cleaned inconsistent city names (`Bangalore`/`BLR` → `Bengaluru`, `Bombay` → `Mumbai`, `Gurgaon` → `Gurugram`, `Hyd` → `Hyderabad`).
* **Filtering:** Deduplicated by `order_id` and removed test records (`is_test = FALSE`).

---

## 💰 Unit Economics & Cost Model

* **Net Revenue:** `0.22 * (GMV - Discount) + Delivery Fee`
* **Rider Cost (Tiered by IST Hour):**
  * **00:00–04:00 IST:** ₹58 / order
  * **04:00–06:00 & 22:00–24:00 IST:** ₹42 / order
  * **06:00–22:00 IST:** ₹34 / order
* **Packaging Cost:** ₹7 / delivered order
* **Fixed Night Store Cost:** ₹2,300 × 16 stores × 56 nights (allocated to 00:00–04:00 IST night orders, including zero-order store-nights)
* **Contribution Margin per Order:** `(Net Revenue - Rider Cost - Packaging Cost - Night Store Cost) / Delivered Orders`

---

## 🧱 Power BI Data Model & DAX

Built on a **star schema** connecting `orders` (fact table) to `customers`, `stores`, `riders`, and `experiment_assignment` (`1 → *` relationships).

All KPIs live inside a dedicated **`_Measures`** table and are written to be **null-safe** (`COALESCE`, `NOT ISBLANK`, `DIVIDE(..., ..., 0)`):
* `Delivered Orders`, `Night Orders`, `Day Orders`, `Assigned Users`
* `Gross GMV`, `Net GMV`, `AOV`, `Net Revenue`
* `Rider Cost`, `Packaging Cost`, `Night Store Cost`, `Contribution Margin per Order`
* `On-Time %`, `Refund Rate %`, `Night Repeat Rate %`, `Night Orders per User`

---

## 📈 Dashboard Structure (3 Pages)

1. **Executive Summary**
   * 6 KPI Cards (`Delivered Orders`, `Net GMV`, `AOV`, `Contribution Margin per Order`, `On-Time %`, `Night Repeat Rate %`)
   * **Clustered Column Chart:** `Contribution Margin per Order` by `city_clean` and `is_night`
   * **Breakdown Matrix:** Drill-down from `city_clean` → `is_night` with conditional formatting on margin
2. **Experiment Readout**
   * **Line Chart (Novelty Effect):** Weekly `Night Orders per User` by `experiment_group` (`week_start` on X-axis)
   * **Clustered Column Chart:** `AOV` and `Contribution Margin per Order` by `experiment_group` (Night & Since Launch)
3. **Store-Night Operations**
   * **Utilization Heatmap Matrix:** `stores[city]` → `stores[store_id]` × `Week/Day` showing `Night Orders`, with conditional formatting highlighting zero/low-order store-nights in red.

---

## 🚀 How to Run / View

1. **Power BI:** Open the `.pbix` file in **Power BI Desktop** → update the CSV folder path in **Home → Transform data → Data source settings** → click **Close & Apply**.
2. **Python:** Run the cleaning and EDA script (`python analyze_night_delivery.py`) to reproduce summary metrics and exported cleaned tables.
3. **SQL:** Execute the standalone SQL queries against your cleaned `orders` and dimension tables to verify the 12 business questions.


* **Power BI Desktop** (Power Query, Star-Schema Modeling, DAX)
* **Python** (pandas, numpy)
* **SQL** (CTEs, window functions, aggregations)
