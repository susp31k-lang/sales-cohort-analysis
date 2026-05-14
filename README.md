# Customer cohort analysis tool

A Python + SQL project that analyzes customer retention using cohort analysis.
Generates synthetic e-commerce data, runs cohort retention query with SQL window functions, and exports an interactive heatmap as HTML.

Built as a personal project to practice the type of analytical workflow common in sales operations and revenue analytics: identifying patterns in customer behavior beyond aggregate metrics.

## What it does

- Generates synthetic e-commerce data (250 customers, ~1000 orders over 12 months) with realistic geometric retention decay
- Loads data into in-memory SQLite
- Runs a cohort analysis SQL query using window functions (`MIN(order_date) OVER (PARTITION BY customer_id)`)
- Calculates monthly cohort retention as percentage
- Pivots results and exports as a styled HTML heatmap with color gradient

## Sample output

![Cohort Heatmap](report_screenshot.png)

Each row is a monthly cohort (customers grouped by their signup month). Each column is the number of months since signup. Color shows the percentage of the original cohort active in that month.

## Tech stack

- Python 3.10+
- SQLite (in-memory via built-in `sqlite3`)
- pandas for data manipulation and pivoting
- Vanilla HTML/CSS for output

## How to run

```bash
pip install -r requirements.txt
python main.py
```

Open `report.html` in your browser.

## Key concepts demonstrated

- **Window functions**: using `MIN(order_date) OVER (PARTITION BY customer_id)` to identify each customer's signup cohort without a self-join
- **CTEs**: breaking the query into logical steps (`first_orders`, `activity`, `cohort_size`)
- **Date arithmetic in SQLite**: using `strftime` for year-month extraction since SQLite lacks native `DATE_TRUNC`
- **Cohort visualization**: pivoting time-series data into a heatmap for visual pattern detection

## What I'd add next

- Apply the same logic to sales lead data (cohort by month of MQL, retention through stages)
- Add revenue cohorts in addition to active customer cohorts
- Add data extraction from CSV/Sheets instead of making up datasets
- Switch to another db, like DuckDB or PostgreSQL for larger datasets
