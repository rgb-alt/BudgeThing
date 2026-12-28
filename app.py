import logging
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from io import BytesIO

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DB_NAME = "expenses.db"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
EXPENSE_COLUMNS = ["id", "amount", "currency", "category", "note", "created_at", "fx_rate"]
TABLE_COLUMNS = ["id", "amount", "currency", "category", "note", "created_at"]
INCOME_KEY = "monthly_income"
CURRENCY_KEY = "currency"
RATE_KEY = "php_per_usd"
BUDGET_PREFIX = "budget:"
DEFAULT_CURRENCY = "USD"  # used for expenses stored before currency support was added

# Currency code -> display symbol and label
CURRENCIES = {"USD": ("$", "US Dollar (USD)"), "PHP": ("₱", "Philippine Peso (PHP)")}

# Category -> budget group (Housing, Utilities, Essentials, Lifestyle)
CATEGORY_GROUPS = {
    "Rent": "Housing",
    "Electricity": "Utilities",
    "Water": "Utilities",
    "Gas": "Utilities",
    "Wi-Fi & Internet": "Utilities",
    "Phone": "Utilities",
    "Groceries": "Essentials",
    "Food": "Essentials",
    "Transport": "Essentials",
    "Health": "Essentials",
    "Insurance": "Essentials",
    "Travel": "Lifestyle",
    "Subscriptions": "Lifestyle",
    "Shopping": "Lifestyle",
    "Entertainment": "Lifestyle",
    "Education": "Lifestyle",
    "Other": "Lifestyle",
}
CATEGORIES = list(CATEGORY_GROUPS)
GROUP_ORDER = list(dict.fromkeys(CATEGORY_GROUPS.values()))

# Design system: Modern Industrial Dark
COLORS = {
    "navy": "#0B1220",
    "slate": "#111827",
    "slate_blue": "#1E293B",
    "border": "#334155",
    "text": "#E2E8F0",
    "muted": "#94A3B8",
    "cyan": "#06B6D4",
    "blue": "#3B82F6",
    "grey": "#64748B",
}
THEME_CSS = f"""
<style>
[data-testid="stMetric"] {{
    background: {COLORS["slate_blue"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 10px;
    padding: 16px 18px;
}}
[data-testid="stMetricLabel"] p {{
    color: {COLORS["muted"]}; font-size: 0.72rem; font-weight: 600;
    text-transform: uppercase; letter-spacing: 0.06em;
}}
[data-testid="stMetricValue"] {{ color: #F1F5F9; }}
[data-testid="stSidebar"] {{ border-right: 1px solid {COLORS["slate_blue"]}; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-color: {COLORS["border"]} !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color: {COLORS["cyan"]}; }}
.stTabs [aria-selected="true"] {{ color: {COLORS["cyan"]} !important; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
html, body, [class*="css"], .stApp {{ font-family: "Segoe UI", "Inter", system-ui, sans-serif; }}
.block-container {{ padding-top: 4rem; padding-bottom: 2rem; max-width: 1600px; }}
.report-header {{
    display: flex; justify-content: space-between; align-items: center;
    background: {COLORS["slate"]}; border: 1px solid {COLORS["border"]}; border-radius: 10px;
    padding: 16px 22px; margin: 0.5rem 0 16px 0;
}}
.report-title {{ font-size: 1.35rem; font-weight: 600; color: #F1F5F9; letter-spacing: -0.01em; }}
.report-sub {{ font-size: 0.8rem; color: {COLORS["muted"]}; margin-top: 2px; }}
.report-meta {{ font-size: 0.8rem; color: {COLORS["muted"]}; text-align: right; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 10px !important; }}
[data-testid="stMetric"] {{ border-left: 3px solid {COLORS["cyan"]}; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; border-bottom: 1px solid {COLORS["border"]}; }}
.stTabs button[role="tab"] {{ font-weight: 500; }}
.visual-title {{ font-size: 0.95rem; font-weight: 600; color: {COLORS["text"]}; }}
.visual-sub {{ font-size: 0.78rem; color: {COLORS["muted"]}; margin-bottom: 4px; }}
.chip {{
    display: inline-block; background: {COLORS["slate_blue"]}; border: 1px solid {COLORS["border"]};
    border-radius: 999px; padding: 2px 10px; margin: 0 6px 6px 0;
    font-size: 0.78rem; color: {COLORS["muted"]};
}}
</style>
"""

###### DB CONNECTION ######
def get_conn() -> sqlite3.Connection:
    return sqlite3.connect(DB_NAME, check_same_thread=False)


def init_db() -> None:
    with closing(get_conn()) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS expenses(
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     amount REAL NOT NULL,
                     category TEXT NOT NULL,
                     note TEXT,
                     created_at TEXT NOT NULL,
                     currency TEXT NOT NULL DEFAULT 'USD',
                     fx_rate REAL
                     )""")
        # Upgrade databases created by earlier versions
        columns = [row[1] for row in conn.execute("PRAGMA table_info(expenses)")]
        if "currency" not in columns:
            conn.execute(f"ALTER TABLE expenses ADD COLUMN currency TEXT NOT NULL DEFAULT '{DEFAULT_CURRENCY}'")
        if "fx_rate" not in columns:
            conn.execute("ALTER TABLE expenses ADD COLUMN fx_rate REAL")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_expenses_created_at ON expenses(created_at)")
        conn.execute("""CREATE TABLE IF NOT EXISTS settings(
                     key TEXT PRIMARY KEY,
                     value TEXT NOT NULL
                     )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS recurring_bills(
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     name TEXT NOT NULL,
                     amount REAL NOT NULL,
                     category TEXT NOT NULL,
                     currency TEXT NOT NULL,
                     day_of_month INTEGER NOT NULL CHECK (day_of_month BETWEEN 1 AND 28),
                     start_month TEXT NOT NULL
                     )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS recurring_postings(
                     bill_id INTEGER NOT NULL,
                     month TEXT NOT NULL,
                     expense_id INTEGER,
                     PRIMARY KEY (bill_id, month)
                     )""")


@st.cache_resource
def setup_database() -> None:
    init_db()


###### EXPENSES ######
def insert_expense(amount: float, category: str, note: str, created_at: str, currency: str, fx_rate: float) -> None:
    with closing(get_conn()) as conn, conn:
        conn.execute(
            "INSERT INTO expenses (amount, category, note, created_at, currency, fx_rate) VALUES (?, ?, ?, ?, ?, ?)",
            (amount, category, note.strip(), created_at, currency, fx_rate if fx_rate > 0 else None),
        )


def update_expense(expense_id: int, amount: float, category: str, note: str, created_at: str,
                   currency: str, fx_rate: float) -> None:
    with closing(get_conn()) as conn, conn:
        conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, note = ?, created_at = ?, currency = ?, fx_rate = ? "
            "WHERE id = ?",
            (amount, category, note.strip(), created_at, currency, fx_rate if fx_rate > 0 else None, expense_id),
        )


def delete_expense(expense_id: int) -> bool:
    """Delete an expense; returns False when no row matches the ID."""
    with closing(get_conn()) as conn, conn:
        cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        return cursor.rowcount > 0


@st.cache_data(show_spinner="Loading expenses...")
def fetch_expenses() -> pd.DataFrame:
    """Raw expenses in their entered currency (cached; cleared after every change)."""
    with closing(get_conn()) as conn:
        df = pd.read_sql_query(
            f"SELECT {', '.join(EXPENSE_COLUMNS)} FROM expenses ORDER BY created_at DESC", conn
        )

    if df.empty:
        return df

    df["created_at"] = pd.to_datetime(df["created_at"])
    df["month"] = df["created_at"].dt.to_period("M").astype(str)
    df["group"] = df["category"].map(CATEGORY_GROUPS).fillna("Lifestyle")
    return df


###### SETTINGS ######
def get_setting(key: str, default: str) -> str:
    with closing(get_conn()) as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def save_setting(key: str, value: str) -> None:
    with closing(get_conn()) as conn, conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def get_budgets() -> dict[str, float]:
    with closing(get_conn()) as conn:
        rows = conn.execute("SELECT key, value FROM settings WHERE key LIKE ?", (BUDGET_PREFIX + "%",)).fetchall()
    return {key[len(BUDGET_PREFIX):]: float(value) for key, value in rows}


def save_budgets(budgets: dict[str, float]) -> None:
    """Replace all category budgets; categories with a budget of zero are removed."""
    with closing(get_conn()) as conn, conn:
        conn.execute("DELETE FROM settings WHERE key LIKE ?", (BUDGET_PREFIX + "%",))
        conn.executemany(
            "INSERT INTO settings (key, value) VALUES (?, ?)",
            [(BUDGET_PREFIX + cat, str(amount)) for cat, amount in budgets.items() if amount > 0],
        )


###### RECURRING BILLS ######
def add_bill(name: str, amount: float, category: str, currency: str, day_of_month: int, start_month: str) -> None:
    with closing(get_conn()) as conn, conn:
        conn.execute(
            "INSERT INTO recurring_bills (name, amount, category, currency, day_of_month, start_month) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (name.strip(), amount, category, currency, day_of_month, start_month),
        )


def delete_bill(bill_id: int) -> None:
    with closing(get_conn()) as conn, conn:
        conn.execute("DELETE FROM recurring_postings WHERE bill_id = ?", (bill_id,))
        conn.execute("DELETE FROM recurring_bills WHERE id = ?", (bill_id,))


def fetch_bills() -> pd.DataFrame:
    with closing(get_conn()) as conn:
        return pd.read_sql_query(
            "SELECT id, name, amount, currency, category, day_of_month, start_month "
            "FROM recurring_bills ORDER BY name",
            conn,
        )


def unposted_due_bills(today: date) -> list[dict]:
    """Bill occurrences that are due on or before today and have not been posted yet."""
    with closing(get_conn()) as conn:
        bills = conn.execute(
            "SELECT id, name, amount, category, currency, day_of_month, start_month FROM recurring_bills"
        ).fetchall()
        posted = set(conn.execute("SELECT bill_id, month FROM recurring_postings").fetchall())

    pending = []
    current = date(today.year, today.month, 1)
    for bill_id, name, amount, category, currency, day, start_month in bills:
        year, month = map(int, start_month.split("-"))
        month_start = date(year, month, 1)
        while month_start <= current:
            due = date(month_start.year, month_start.month, day)
            month_key = month_start.strftime("%Y-%m")
            if due <= today and (bill_id, month_key) not in posted:
                pending.append({
                    "bill_id": bill_id, "name": name, "amount": amount, "category": category,
                    "currency": currency, "due": due, "month": month_key,
                })
            month_start = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return pending


def post_bill(bill: dict, amount: float, fx_rate: float) -> None:
    """Record one bill occurrence as an expense and mark it posted."""
    with closing(get_conn()) as conn, conn:
        cursor = conn.execute(
            "INSERT INTO expenses (amount, category, note, created_at, currency, fx_rate) VALUES (?, ?, ?, ?, ?, ?)",
            (amount, bill["category"], f"Recurring: {bill['name']}", f"{bill['due']} 09:00:00",
             bill["currency"], fx_rate if fx_rate > 0 else None),
        )
        conn.execute(
            "INSERT INTO recurring_postings (bill_id, month, expense_id) VALUES (?, ?, ?)",
            (bill["bill_id"], bill["month"], cursor.lastrowid),
        )


def post_fixed_bills(today: date, fx_rate: float) -> int:
    """Post due bills that have a fixed amount. Variable bills (amount 0) wait for user input."""
    posted = 0
    for bill in unposted_due_bills(today):
        if bill["amount"] > 0:
            post_bill(bill, bill["amount"], fx_rate)
            posted += 1
    return posted


###### CURRENCY ######
def money(value: float, symbol: str) -> str:
    return f"{symbol}{value:,.2f}"


def convert_to_display(df: pd.DataFrame, display: str, current_rate: float) -> tuple[pd.DataFrame, int]:
    """Convert amounts to the display currency using each expense's own rate, falling back to the current rate.

    Returns the converted copy and the number of rows that could not be converted (no rate available).
    """
    out = df.copy()
    stored = pd.to_numeric(out["fx_rate"], errors="coerce").astype(float)
    rate = stored.where(stored > 0, current_rate)
    rate = rate.where(rate > 0)
    safe_rate = rate.fillna(1.0)
    amount = out["amount"].astype(float)
    if display == "PHP":
        mask = (out["currency"] == "USD") & rate.notna()
        out["amount"] = np.where(mask, amount * safe_rate, amount)
    else:
        mask = (out["currency"] == "PHP") & rate.notna()
        out["amount"] = np.where(mask, amount / safe_rate, amount)
    unconverted = int(((out["currency"] != display) & rate.isna()).sum())
    return out, unconverted


###### CHARTS & VISUALIZATIONS ######
def style_figure(fig: go.Figure) -> go.Figure:
    """Shared Power BI-style look: transparent background, subtle grid, titles live in the visual card header."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["muted"], size=12),
        margin=dict(l=8, r=8, t=8, b=8),
        legend=dict(orientation="h", y=-0.2, x=0),
        hoverlabel=dict(bgcolor=COLORS["slate_blue"], bordercolor=COLORS["border"]),
    )
    fig.update_xaxes(showgrid=False, linecolor=COLORS["border"])
    fig.update_yaxes(gridcolor=COLORS["slate_blue"], zerolinecolor=COLORS["border"], linecolor=COLORS["border"])
    return fig


def monthly_trend_chart(series: pd.Series, symbol: str, forecast: tuple[str, float, float] | None = None) -> go.Figure:
    labels = series.index.astype(str)
    fig = go.Figure(go.Scatter(
        x=labels, y=series.values, mode="lines+markers", name="Actual",
        fill="tozeroy", fillcolor="rgba(6, 182, 212, 0.10)",
        line=dict(color=COLORS["cyan"], width=2.5), marker=dict(size=7),
        hovertemplate="%{x}<br>" + symbol + "%{y:,.2f}<extra></extra>",
    ))
    if forecast:
        next_label, value, _ = forecast
        fig.add_trace(go.Scatter(
            x=[labels[-1], next_label], y=[series.iloc[-1], value], mode="lines+markers", name="Forecast",
            line=dict(color=COLORS["blue"], width=2.5, dash="dash"), marker=dict(size=7),
            hovertemplate="%{x} (forecast)<br>" + symbol + "%{y:,.2f}<extra></extra>",
        ))
    fig.update_yaxes(tickprefix=symbol)
    return style_figure(fig)


def category_bar_chart(category_totals: pd.DataFrame, symbol: str, top_n: int = 6) -> go.Figure:
    top = category_totals.head(top_n)
    fig = go.Figure(go.Bar(
        x=top["category"], y=top["amount"], marker_color=COLORS["blue"],
        text=top["amount"], texttemplate=symbol + "%{y:,.0f}", textposition="outside",
        textfont=dict(color=COLORS["text"], size=11), cliponaxis=False,
        hovertemplate="%{x}<br>" + symbol + "%{y:,.2f}<extra></extra>",
    ))
    fig.update_yaxes(tickprefix=symbol)
    return style_figure(fig)


def group_donut_chart(group_totals: pd.Series, symbol: str) -> go.Figure:
    fig = go.Figure(go.Pie(
        labels=group_totals.index, values=group_totals.values, hole=0.6, sort=False,
        marker=dict(colors=[COLORS["cyan"], COLORS["blue"], COLORS["grey"], COLORS["muted"]],
                    line=dict(color=COLORS["navy"], width=2)),
        textinfo="percent", hovertemplate="%{label}<br>" + symbol + "%{value:,.2f}<extra></extra>",
    ))
    fig.update_layout(legend=dict(orientation="v", x=1.02, y=0.5, font=dict(size=12)))
    fig.add_annotation(
        text=f"<b>{money(group_totals.sum(), symbol)}</b><br><span style='font-size:11px'>Total</span>",
        x=0.5, y=0.5, showarrow=False, font=dict(color=COLORS["text"], size=14),
    )
    return style_figure(fig)


###### ANALYSIS & PREDICTIONS ######
def monthly_series(data: pd.DataFrame) -> pd.Series:
    """Monthly totals indexed by month period, with months without expenses set to zero."""
    totals = data.groupby("month")["amount"].sum()
    totals.index = pd.PeriodIndex(totals.index, freq="M")
    full_range = pd.period_range(totals.index.min(), totals.index.max(), freq="M")
    return totals.reindex(full_range, fill_value=0.0)


def forecast_next_month(series: pd.Series) -> tuple[str, float, float] | None:
    """Fit a linear trend to monthly totals. Returns (next month, forecast, slope per month)."""
    if len(series) < 3:
        return None
    x = np.arange(len(series))
    slope, intercept = np.polyfit(x, series.to_numpy(dtype=float), 1)
    value = max(0.0, float(slope * len(series) + intercept))
    return str(series.index[-1] + 1), value, float(slope)


def build_insights(data: pd.DataFrame, series: pd.Series, symbol: str) -> list[str]:
    insights = [f"Average monthly spend across {len(series)} month(s): {money(series.mean(), symbol)}."]

    if len(series) >= 2 and series.iloc[-2] > 0:
        last, prev = series.iloc[-1], series.iloc[-2]
        change = (last - prev) / prev * 100
        direction = "up" if change >= 0 else "down"
        insights.append(
            f"{series.index[-1]} is {direction} {abs(change):.1f}% versus {series.index[-2]} "
            f"({money(last, symbol)} vs {money(prev, symbol)})."
        )

    insights.append(f"Highest spending month: {series.idxmax()} ({money(series.max(), symbol)}).")

    by_category = data.groupby("category")["amount"].sum()
    insights.append(
        f"Top category: {by_category.idxmax()} with {by_category.max() / by_category.sum():.0%} of total spend."
    )

    largest = data.loc[data["amount"].idxmax()]
    insights.append(
        f"Largest single expense: {money(largest['amount'], symbol)} on {largest['created_at']:%Y-%m-%d} "
        f"({largest['category']})."
    )
    return insights


def status_for_ratio(ratio: float) -> tuple[str, str]:
    """Shared traffic light: success < 70%, warning 70-90%, error > 90%."""
    if ratio < 0.7:
        return "success", "On track"
    if ratio <= 0.9:
        return "warning", "Watch"
    return "error", "Over"


def budget_status(spent: float, income: float, symbol: str) -> tuple[str, str] | None:
    if income <= 0:
        return None
    ratio = spent / income
    kind, label = status_for_ratio(ratio)
    detail = f"Spent {ratio:.0%} of income ({money(spent, symbol)} of {money(income, symbol)})."
    prefix = {"On track": "On track.", "Watch": "Watch spending.", "Over": "Over budget risk."}[label]
    return kind, f"{prefix} {detail}"


def category_budget_table(data: pd.DataFrame, budgets: dict[str, float]) -> pd.DataFrame:
    """Budget vs spending for the latest month, for categories with a budget set."""
    spent = data.groupby("category")["amount"].sum()
    rows = []
    for category, budget in budgets.items():
        used = float(spent.get(category, 0.0))
        ratio = used / budget if budget > 0 else 0.0
        rows.append({
            "Category": category,
            "Budget": budget,
            "Spent": used,
            "Used": min(ratio * 100, 100.0),
            "Status": status_for_ratio(ratio)[1],
        })
    return pd.DataFrame(rows)


###### EXPORT HELPERS ######
def to_excel_bytes(frames: dict[str, pd.DataFrame]) -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, frame in frames.items():
            frame.to_excel(writer, sheet_name=sheet_name, index=False)
    return buffer.getvalue()


###### STREAMLIT UI ######
def queue_message(kind: str, text: str) -> None:
    """Store a notification that is shown after the next rerun."""
    st.session_state["flash"] = (kind, text)


def visual_header(title: str, subtitle: str = "") -> None:
    """Power BI-style title line shown above each visual card."""
    sub = f"<div class='visual-sub'>{subtitle}</div>" if subtitle else ""
    st.markdown(f"<div class='visual-title'>{title}</div>{sub}", unsafe_allow_html=True)


def index_or_first(options: list[str], value: str) -> int:
    return options.index(value) if value in options else 0


st.set_page_config(page_title="Expense Tracker Dashboard", page_icon="💰", layout="wide")
st.markdown(THEME_CSS, unsafe_allow_html=True)
setup_database()

st.markdown(
    "<div class='report-header'>"
    "<div><div class='report-title'>Expense Tracker</div>"
    "<div class='report-sub'>Personal finance report · Python, SQLite and Streamlit</div></div>"
    f"<div class='report-meta'>{date.today():%A, %d %B %Y}</div>"
    "</div>",
    unsafe_allow_html=True,
)

flash = st.session_state.pop("flash", None)
if flash:
    kind, text = flash
    getattr(st, kind)(text)

# Settings
income = float(get_setting(INCOME_KEY, "0"))
currency = get_setting(CURRENCY_KEY, DEFAULT_CURRENCY)
if currency not in CURRENCIES:
    currency = DEFAULT_CURRENCY
php_per_usd = float(get_setting(RATE_KEY, "0"))
symbol = CURRENCIES[currency][0]

# Post fixed-amount recurring bills that fell due (each bill posts once per month)
today = date.today()
posted_bills = post_fixed_bills(today, php_per_usd)
if posted_bills:
    fetch_expenses.clear()
    st.toast(f"Posted {posted_bills} recurring bill(s).")
pending_variable = [b for b in unposted_due_bills(today) if b["amount"] <= 0]

## Sidebar - Settings and Add Expense
with st.sidebar:
    with st.expander("Settings", expanded=income <= 0):
        with st.form("settings_form"):
            currency_choice = st.selectbox(
                "Display currency", list(CURRENCIES), index=index_or_first(list(CURRENCIES), currency),
                format_func=lambda code: CURRENCIES[code][1],
            )
            new_income = st.number_input(
                "Take-home income per month", min_value=0.0, step=100.0, value=income, format="%.2f",
                help="Used for budget status, in the display currency.",
            )
            new_rate = st.number_input(
                "Exchange rate: PHP per 1 USD", min_value=0.0, step=0.5, value=php_per_usd, format="%.2f",
                help="Saved with each new expense, so past expenses keep the rate they were entered with. "
                     "Set to 0 to disable conversion.",
            )
            if st.form_submit_button("Save settings", width="stretch"):
                save_setting(INCOME_KEY, str(new_income))
                save_setting(CURRENCY_KEY, currency_choice)
                save_setting(RATE_KEY, str(new_rate))
                queue_message("success", "Settings saved.")
                st.rerun()

    st.header("Add New Expense")
    with st.form("add_expense", clear_on_submit=True):
        amount = st.number_input("Amount", min_value=0.0, step=10.0, format="%.2f", key="expense_amount")
        entry_currency = st.selectbox(
            "Currency", list(CURRENCIES), index=index_or_first(list(CURRENCIES), currency),
            format_func=lambda code: CURRENCIES[code][1],
        )
        category = st.selectbox("Category", CATEGORIES)
        note = st.text_input("Note (Optional)")
        expense_date = st.date_input("Date")
        expense_time = st.time_input("Time")
        submitted = st.form_submit_button("Add Expense", type="primary", width="stretch")

    if submitted:
        if amount <= 0:
            st.error("Amount must be greater than zero.")
        else:
            created_at = datetime.combine(expense_date, expense_time).strftime(DATE_FORMAT)
            try:
                insert_expense(amount, category, note, created_at, entry_currency, php_per_usd)
            except sqlite3.Error:
                logger.exception("Failed to insert expense")
                st.error("Could not save the expense. Please try again.")
            else:
                fetch_expenses.clear()
                queue_message("success", "Expense added successfully!")
                st.rerun()

    st.markdown("---")
    st.caption("Tip: add a few expenses to see visualizations.")

# Main Data
raw_df = fetch_expenses()

if raw_df.empty:
    st.info("No expenses recorded yet. Add your first expense from the sidebar.")
    st.stop()

df, unconverted_rows = convert_to_display(raw_df, currency, php_per_usd)
if unconverted_rows:
    st.warning(
        f"{unconverted_rows} expense(s) are in another currency and have no exchange rate, "
        "so they are shown unconverted. Set the rate in Settings."
    )

# Filters
with st.container(border=True):
    visual_header("Filters", "Narrow the view. Every visual and KPI updates.")
    c1, c2, c3, c4 = st.columns(4)
    month_filter = c1.selectbox("Month", ["All"] + sorted(df["month"].unique().tolist()))
    category_filter = c2.selectbox("Category", ["All"] + sorted(df["category"].unique().tolist()))
    min_amount = c3.number_input(f"Minimum Amount ({symbol})", min_value=0.0, step=10.0, format="%.2f", value=0.0)
    search = c4.text_input("Search Notes", placeholder="e.g. coffee")

filtered_df = df
if month_filter != "All":
    filtered_df = filtered_df[filtered_df["month"] == month_filter]
if category_filter != "All":
    filtered_df = filtered_df[filtered_df["category"] == category_filter]
filtered_df = filtered_df[filtered_df["amount"] >= min_amount]
if search.strip():
    filtered_df = filtered_df[filtered_df["note"].fillna("").str.contains(search.strip(), case=False, regex=False)]

if filtered_df.empty:
    st.info("No expenses match the current filters.")
    st.stop()

# Header strip: period, currency, and exchange rate in use
rate_label = f"PHP per USD {php_per_usd:,.2f}" if php_per_usd > 0 else "No exchange rate"
st.markdown(
    f"<span class='chip'>Period {df['created_at'].min():%b %Y} – {df['created_at'].max():%b %Y}</span>"
    f"<span class='chip'>Currency {currency}</span>"
    f"<span class='chip'>{rate_label}</span>",
    unsafe_allow_html=True,
)

# KPI cards
k1, k2, k3 = st.columns(3)
k1.metric("Total Spent", money(filtered_df["amount"].sum(), symbol))
k2.metric("Number of Expenses", f"{len(filtered_df):,}")
k3.metric("Average Expense", money(filtered_df["amount"].mean(), symbol))

# Aggregations
category_totals = (
    filtered_df.groupby("category")["amount"].sum().reset_index().sort_values("amount", ascending=False)
)
group_totals = filtered_df.groupby("group")["amount"].sum().reindex(GROUP_ORDER, fill_value=0.0)
group_totals = group_totals[group_totals > 0]

series = monthly_series(filtered_df)
forecast = forecast_next_month(series)
budgets = get_budgets()

bills_label = f"Bills & Budgets ({len(pending_variable)} to enter)" if pending_variable else "Bills & Budgets"
tab_charts, tab_insights, tab_bills, tab_records, tab_manage = st.tabs(
    ["Overview", "Insights", bills_label, "Records", "Export & Delete"]
)

with tab_charts:
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        visual_header("Monthly Expense Trend", "Actual spending with a linear forecast (dashed)")
        st.plotly_chart(monthly_trend_chart(series, symbol, forecast), width="stretch",
                        config={"displayModeBar": False})
    with c2, st.container(border=True):
        visual_header("Top Spending Categories", "Largest six categories in the current view")
        st.plotly_chart(category_bar_chart(category_totals, symbol), width="stretch",
                        config={"displayModeBar": False})

    c3, c4 = st.columns([3, 2])
    with c3, st.container(border=True):
        visual_header("Spending by Budget Group", "Share of spend across budget groups")
        st.plotly_chart(group_donut_chart(group_totals, symbol), width="stretch",
                        config={"displayModeBar": False})
    with c4, st.container(border=True):
        visual_header("Group Breakdown", "Totals per budget group")
        st.dataframe(
            group_totals.rename("Total").reset_index().rename(columns={"group": "Group"}),
            width="stretch", hide_index=True,
            column_config={"Total": st.column_config.NumberColumn(format=f"{symbol}%.2f")},
        )

with tab_insights:
    latest_month = df["month"].max()
    latest_data = df[df["month"] == latest_month]
    latest_spent = latest_data["amount"].sum()
    st.subheader(f"Budget Status: {latest_month}")
    status = budget_status(latest_spent, income, symbol)
    if status:
        kind, text = status
        getattr(st, kind)(text)
        st.caption("Green: under 70% of income. Amber: 70–90%. Red: above 90%.")
    else:
        st.info("Set your monthly take-home income in Settings to see budget status.")

    if budgets:
        st.subheader("Category Budgets")
        budget_table = category_budget_table(latest_data, budgets)
        st.dataframe(
            budget_table, width="stretch", hide_index=True,
            column_config={
                "Budget": st.column_config.NumberColumn(format=f"{symbol}%.2f"),
                "Spent": st.column_config.NumberColumn(format=f"{symbol}%.2f"),
                "Used": st.column_config.ProgressColumn(format="%d%%", min_value=0, max_value=100),
            },
        )
        st.caption(f"Budgets are compared with spending in {latest_month}.")

    if forecast:
        next_label, value, slope = forecast
        f1, f2 = st.columns(2)
        f1.metric(f"Forecast for {next_label}", money(value, symbol),
                  help="Linear trend fitted to the monthly totals in the current view.")
        f2.metric("Monthly Trend", f"{'+' if slope >= 0 else '-'}{money(abs(slope), symbol)} per month",
                  help="Average change in monthly spending implied by the fitted trend.")
        direction = "rising" if slope > 0 else "falling"
        st.caption(
            f"Spending is {direction} by about {money(abs(slope), symbol)} per month. "
            "This is a simple trend estimate, so actual spending can differ."
        )
    else:
        st.info("Forecasts need at least 3 months of data in the current view.")

    st.subheader("Analysis")
    for line in build_insights(filtered_df, series, symbol):
        st.markdown(f"- {line}")

with tab_bills:
    if pending_variable:
        st.subheader("Variable Bills to Enter")
        st.caption("These bills have no fixed amount. Enter this month's amount and post it.")
        for bill in pending_variable:
            key = f"{bill['bill_id']}_{bill['month']}"
            p1, p2, p3 = st.columns([2, 1, 1], vertical_alignment="bottom")
            p1.markdown(f"**{bill['name']}** · due {bill['due']:%b %d} · {CURRENCIES[bill['currency']][0]}")
            value = p2.number_input("Amount", min_value=0.0, step=1.0, format="%.2f", key=f"var_{key}")
            if p3.button("Post Bill", key=f"post_{key}", width="stretch", type="primary"):
                if value <= 0:
                    st.error(f"Enter the amount for {bill['name']}.")
                else:
                    post_bill(bill, value, php_per_usd)
                    fetch_expenses.clear()
                    queue_message("success", f"Posted {bill['name']} for {value:,.2f}.")
                    st.rerun()
        st.markdown("---")

    st.subheader("Recurring Bills")
    st.caption("Fixed bills post automatically on their due day. Enter 0 as the amount for variable bills.")
    with st.form("add_bill", clear_on_submit=True):
        b1, b2, b3 = st.columns([2, 1, 1])
        bill_name = b1.text_input("Bill name", placeholder="e.g. Apartment rent")
        bill_amount = b2.number_input("Fixed amount (0 = variable)", min_value=0.0, step=10.0, format="%.2f",
                                      key="bill_amount")
        bill_category = b3.selectbox("Category", CATEGORIES, key="bill_category")
        b4, b5, b6 = st.columns([1, 1, 1], vertical_alignment="bottom")
        bill_day = b4.number_input("Due day of month", min_value=1, max_value=28, value=1, step=1)
        bill_currency = b5.selectbox("Currency", list(CURRENCIES), index=index_or_first(list(CURRENCIES), currency),
                                     format_func=lambda code: CURRENCIES[code][1], key="bill_currency")
        add_bill_submitted = b6.form_submit_button("Add Bill", type="primary", width="stretch")
    if add_bill_submitted:
        if not bill_name.strip():
            st.error("Enter a bill name.")
        else:
            add_bill(bill_name, bill_amount, bill_category, bill_currency, int(bill_day), today.strftime("%Y-%m"))
            queue_message("success", f"Bill '{bill_name.strip()}' added. It posts on day {int(bill_day)} each month.")
            st.rerun()

    bills = fetch_bills()
    if bills.empty:
        st.info("No recurring bills yet. Add rent, utilities, Wi-Fi, phone, or subscriptions above.")
    else:
        bills_view = bills.assign(Type=np.where(bills["amount"] > 0, "Fixed", "Variable"))
        st.dataframe(
            bills_view.rename(columns={"id": "ID", "name": "Bill", "amount": "Amount", "currency": "Currency",
                                       "category": "Category", "day_of_month": "Due Day",
                                       "start_month": "Since"}),
            width="stretch", hide_index=True,
            column_config={"Amount": st.column_config.NumberColumn(format="%.2f")},
        )
        r1, r2 = st.columns([3, 1], vertical_alignment="bottom")
        bill_options = {f"{row.name} (ID {row.id})": int(row.id) for row in bills.itertuples()}
        bill_choice = r1.selectbox("Remove a bill", list(bill_options))
        if r2.button("Remove Bill", width="stretch"):
            delete_bill(bill_options[bill_choice])
            queue_message("success", "Bill removed. Expenses already posted are kept.")
            st.rerun()

    st.subheader("Monthly Category Budgets")
    st.caption(f"Set a monthly budget per category in {symbol}. Set 0 to remove a budget.")
    budget_df = pd.DataFrame({
        "Category": CATEGORIES,
        "Monthly budget": [budgets.get(cat, 0.0) for cat in CATEGORIES],
    })
    edited_budgets = st.data_editor(
        budget_df,
        hide_index=True,
        width="stretch",
        key="budget_editor",
        column_config={
            "Category": st.column_config.TextColumn(disabled=True),
            "Monthly budget": st.column_config.NumberColumn(min_value=0.0, step=10.0, format=f"{symbol}%.2f"),
        },
    )
    if st.button("Save Budgets", type="primary"):
        save_budgets(dict(zip(edited_budgets["Category"], edited_budgets["Monthly budget"].astype(float))))
        queue_message("success", "Budgets saved.")
        st.rerun()

with tab_records:
    st.dataframe(
        filtered_df[TABLE_COLUMNS],
        width="stretch",
        hide_index=True,
        column_config={
            "id": st.column_config.NumberColumn("ID"),
            "amount": st.column_config.NumberColumn(f"Amount ({symbol})", format=f"{symbol}%.2f"),
            "currency": st.column_config.TextColumn("Entered In"),
            "category": "Category",
            "note": "Note",
            "created_at": st.column_config.DatetimeColumn("Date", format="YYYY-MM-DD HH:mm"),
        },
    )

    st.subheader("Edit an Expense")
    edit_source = raw_df[raw_df["id"].isin(filtered_df["id"])]
    edit_options = {
        f"#{int(r.id)} · {r.created_at:%Y-%m-%d} · {r.category} · {r.amount:,.2f} {r.currency}": int(r.id)
        for r in edit_source.itertuples()
    }
    edit_choice = st.selectbox("Choose an expense to edit", list(edit_options), index=None,
                               placeholder="Select an expense from the current view")
    if edit_choice:
        edit_id = edit_options[edit_choice]
        row = raw_df.loc[raw_df["id"] == edit_id].iloc[0]
        with st.form(f"edit_form_{edit_id}"):
            e1, e2, e3 = st.columns(3)
            e_amount = e1.number_input("Amount", min_value=0.01, step=10.0, format="%.2f",
                                       value=float(row["amount"]))
            e_currency = e2.selectbox("Currency", list(CURRENCIES),
                                      index=index_or_first(list(CURRENCIES), row["currency"]),
                                      format_func=lambda code: CURRENCIES[code][1])
            e_category = e3.selectbox("Category", CATEGORIES, index=index_or_first(CATEGORIES, row["category"]))
            e4, e5, e6 = st.columns([2, 1, 1], vertical_alignment="bottom")
            e_note = e4.text_input("Note", value=row["note"] if pd.notna(row["note"]) else "")
            e_date = e5.date_input("Date", value=row["created_at"].date())
            e_time = e6.time_input("Time", value=row["created_at"].time())
            if st.form_submit_button("Save Changes", type="primary"):
                # Keep the stored rate unless the currency changed; then use the current rate
                if e_currency == row["currency"] and pd.notna(row["fx_rate"]):
                    e_rate = float(row["fx_rate"])
                else:
                    e_rate = php_per_usd
                try:
                    update_expense(edit_id, e_amount, e_category, e_note,
                                   datetime.combine(e_date, e_time).strftime(DATE_FORMAT),
                                   e_currency, e_rate)
                except sqlite3.Error:
                    logger.exception("Failed to update expense %s", edit_id)
                    st.error("Could not save changes. Please try again.")
                else:
                    fetch_expenses.clear()
                    queue_message("success", f"Expense #{edit_id} updated.")
                    st.rerun()

with tab_manage:
    st.subheader("Export")
    monthly_totals = series.reset_index()
    monthly_totals.columns = ["month", "amount"]
    monthly_totals["month"] = monthly_totals["month"].astype(str)
    e1, e2, e3 = st.columns(3)
    e1.download_button(
        label="Monthly Report (CSV)",
        data=monthly_totals.to_csv(index=False).encode("utf-8"),
        file_name="monthly_expense_report.csv",
        mime="text/csv",
        width="stretch",
    )
    e2.download_button(
        label="Filtered Records (CSV)",
        data=filtered_df[TABLE_COLUMNS].to_csv(index=False).encode("utf-8"),
        file_name="expense_records.csv",
        mime="text/csv",
        width="stretch",
    )
    e3.download_button(
        label="Filtered Records (Excel)",
        data=to_excel_bytes({"Records": filtered_df[TABLE_COLUMNS], "Monthly": monthly_totals}),
        file_name="expense_records.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )

    st.subheader("Delete an Expense")
    d1, d2 = st.columns([3, 1], vertical_alignment="bottom")
    delete_id = d1.number_input("Expense ID (see the ID column in Records)", min_value=1, step=1)
    if d2.button("Delete Expense", type="secondary", width="stretch"):
        try:
            deleted = delete_expense(int(delete_id))
        except sqlite3.Error:
            logger.exception("Failed to delete expense %s", delete_id)
            st.error("Could not delete the expense. Please try again.")
        else:
            if deleted:
                fetch_expenses.clear()
                queue_message("success", f"Expense with ID {int(delete_id)} deleted successfully!")
                st.rerun()
            else:
                st.warning(f"No expense found with ID {int(delete_id)}.")
