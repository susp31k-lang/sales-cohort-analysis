"""
Customer Cohort Analysis
Generates fake e-commerce data, runs cohort retention query in SQL,
exports a heatmap HTML report.
"""

import sqlite3
import random
import pandas as pd
from datetime import datetime, timedelta


# === DATA setup ===

# TODO: could load real data from csv instead of generating
def generate_data(n_customers=250, start_date='2024-01-01', months=12):
    """Generate synthetic customers and orders with realistic churn pattern."""
    random.seed(42)  # fix seed, otherwise data changes on every run

    start = datetime.strptime(start_date, '%Y-%m-%d')
    customers = []
    orders = []
    order_id = 1

    for customer_id in range(1, n_customers + 1):

        # customer signs up randomly within the period
        signup_offset_days = random.randint(0, months * 30)
        signup_date = start + timedelta(days=signup_offset_days)
        customers.append((customer_id, signup_date.strftime('%Y-%m-%d')))

        # generate orders: first order = signup date, then geometric decay
        # for retention realism: each next month has lower probability of order
        first_order = signup_date
        orders.append((order_id, customer_id, first_order.strftime('%Y-%m-%d'),
                      round(random.uniform(20, 200), 2)))
        order_id += 1

        # simulate activity month by month
        for month_offset in range(1, months):
            # probability decays geometrically, coefficients picked by feel
            prob = 0.6 * (0.7 ** month_offset)
            # prob = max(prob, 0.05)  
            # tried adding a floor, removed it
            if random.random() < prob:
                order_date = first_order + timedelta(days=month_offset * 30 +
                                                     random.randint(-10, 10))
                if order_date <= start + timedelta(days=months * 30):
                    orders.append((order_id, customer_id,
                                  order_date.strftime('%Y-%m-%d'),
                                  round(random.uniform(20, 200), 2)))
                    order_id += 1

    return customers, orders



# === DB ===

def setup_database(customers, orders):
    """Create in-memory SQLite db and load data."""
    conn = sqlite3.connect(':memory:')  # note: data is lost when connection closes
    cur = conn.cursor()

    cur.execute('''
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            signup_date TEXT
        )
    ''')
    cur.execute('''
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            order_date TEXT,
            amount REAL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )
    ''')

    cur.executemany('INSERT INTO customers VALUES (?, ?)', customers)
    cur.executemany('INSERT INTO orders VALUES (?, ?, ?, ?)', orders)

    conn.commit()
    # cur.execute('CREATE INDEX idx_orders_customer ON orders(customer_id)')  # barely helps on small data
    return conn


# === query ===

COHORT_QUERY = '''
WITH first_orders AS (
    -- For each order, find the earliest date for that customer via window function.
    -- Makes each row self-contained: we know the cohort right inside orders.
    SELECT
        order_id,
        customer_id,
        order_date,
        MIN(order_date) OVER (PARTITION BY customer_id) AS first_order_date
    FROM orders
),
activity AS (
    -- Convert dates to year-month and compute offset in months from first purchase.
    SELECT
        customer_id,
        strftime('%Y-%m', first_order_date) AS cohort_month,
        strftime('%Y-%m', order_date) AS activity_month,
        (CAST(strftime('%Y', order_date) AS INT) -
         CAST(strftime('%Y', first_order_date) AS INT)) * 12 +
        (CAST(strftime('%m', order_date) AS INT) -
         CAST(strftime('%m', first_order_date) AS INT)) AS months_offset
    FROM first_orders
),
cohort_size AS (
    -- Cohort size in month zero (used to calculate retention %).
    SELECT cohort_month, COUNT(DISTINCT customer_id) AS cohort_total
    FROM activity
    WHERE months_offset = 0
    GROUP BY cohort_month
)
SELECT
    a.cohort_month,
    a.months_offset,
    COUNT(DISTINCT a.customer_id) AS active_customers,
    cs.cohort_total,
    ROUND(COUNT(DISTINCT a.customer_id) * 100.0 / cs.cohort_total, 1) AS retention_pct
FROM activity a
JOIN cohort_size cs ON a.cohort_month = cs.cohort_month
GROUP BY a.cohort_month, a.months_offset, cs.cohort_total
ORDER BY a.cohort_month, a.months_offset;
'''


def run_cohort_analysis(conn):
    """Execute the cohort query and return as DataFrame."""
    return pd.read_sql_query(COHORT_QUERY, conn)


# === render ===

def build_heatmap_html(df, path='report.html'):
    """Pivot data and render as styled HTML heatmap."""

    pivot = df.pivot(index='cohort_month',
                     columns='months_offset',
                     values='retention_pct')
    pivot = pivot.sort_index()

    sizes = df[df['months_offset'] == 0].set_index('cohort_month')['cohort_total']

    # build table rows manually
    # df.to_html() doesnt give enough control over colors
    rows_html = ''
    for cohort in pivot.index:
        size = int(sizes.get(cohort, 0))
        cells = ''
        for offset in pivot.columns:
            val = pivot.loc[cohort, offset]
            if pd.isna(val):
                cells += '<td class="empty"></td>'
            else:
                color = retention_color(val)
                cells += f'<td style="background:{color}">{val:.0f}%</td>'
        rows_html += f'<tr><th>{cohort}</th><td class="size">{size}</td>{cells}</tr>'

    header_cells = ''.join(f'<th>M{int(o)}</th>' for o in pivot.columns)

    html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Cohort Analysis</title>
<style>
    body {{ font-family: Arial, sans-serif; background: #fff;
             color: #222; margin: 20px; }}
    h1 {{ font-size: 22px; margin-bottom: 2px; }}
    .subtitle {{ color: #888; font-size: 13px; margin-bottom: 20px; }}
    table {{ border-collapse: collapse; font-size: 13px; }}
    th {{ background: #eee; padding: 6px 10px; font-weight: bold;
          text-align: center; border: 1px solid #ccc; }}
    th:first-child {{ text-align: left; }}
    td {{ text-align: center; padding: 7px 8px; color: white;
          min-width: 46px; border: 1px solid rgba(0,0,0,0.08); }}
    td.size {{ background: #ddd; color: #333; }}
    td.empty {{ background: #f5f5f5; color: transparent; border-color: #e8e8e8; }}
    .legend {{ margin-top: 14px; font-size: 12px; color: #999; }}
</style></head><body>
    <h1>Cohort retention</h1>
    <div class="subtitle">generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</div>
    <table>
        <thead>
            <tr><th>Cohort</th><th>N</th>{header_cells}</tr>
        </thead>
        <tbody>{rows_html}</tbody>
    </table>
    <div class="legend">
        M0 = first purchase month (100%). After that &mdash; % who came back.
    </div>
</body></html>'''

    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)


# thresholds picked so that most cells aren't red
def retention_color(pct):
    if pct >= 80:
        return '#2d8a5e'
    elif pct >= 60:
        return '#3aaa78'
    elif pct >= 40:
        return '#93bf16'
    elif pct >= 25:
        return '#e6b800'
    elif pct >= 15:
        return '#e07820'
    else:
        return '#cc3333'




# === entry ===

def main():
    customers, orders = generate_data()
    print(f'customers: {len(customers)}, orders: {len(orders)}')

    conn = setup_database(customers, orders)
    df = run_cohort_analysis(conn)

    # print(df.head(20))

    build_heatmap_html(df, path='report.html')
    print('done -> report.html')


if __name__ == '__main__':
    main()