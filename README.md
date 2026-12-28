# Expense Tracker

A personal finance dashboard built with **Python, Streamlit, SQLite and Plotly**. Record expenses, track recurring bills and budgets, convert between US Dollars and Philippine Pesos, and see your spending as a Power BI-style report.

![Overview dashboard](docs/screenshots/overview.png)

---

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [How to use it](#how-to-use-it)
- [Project structure](#project-structure)
- [Tech stack](#tech-stack)
- [Data and privacy](#data-and-privacy)
- [More help](#more-help)

---

## Features

- **Expense tracking:** add, edit, and delete expenses with amount, currency, category, note, date, and time.
- **17 categories**, grouped into Housing, Utilities, Essentials, and Lifestyle. Includes rent, electricity, water, gas, Wi-Fi and internet, phone, groceries, transport, insurance, health, subscriptions, and more.
- **Recurring bills:** fixed bills post automatically on their due day, once per month. Variable bills (such as electricity) wait for you to enter each month's amount.
- **Budgets:** a monthly budget per category, compared with your latest month's spending.
- **Budget status:** green when spending is under 70% of take-home income, amber from 70% to 90%, red above 90%.
- **Two currencies:** US Dollar and Philippine Peso. Each expense keeps the exchange rate in effect when you entered it.
- **Forecast and analysis:** a trend forecast for next month, plus automatic observations such as the top category and the largest expense.
- **Filters and search:** narrow by month, category, minimum amount, or note text. Every chart and KPI updates.
- **Export:** monthly CSV report, filtered records as CSV, or filtered records as Excel.
- **Dark report design:** a Power BI-style layout with KPI cards, titled visuals, and a consistent colour scheme.

---

## Screenshots

All screenshots use **sample data**, not real records.

| Overview | Insights |
|---|---|
| ![Overview](docs/screenshots/overview.png) | ![Insights](docs/screenshots/insights.png) |
| The KPI cards, trend with forecast, category ranking, and budget group breakdown. | Budget status against income, category budgets with progress bars, the forecast, and automatic analysis. |

| Bills & Budgets | Records |
|---|---|
| ![Bills and budgets](docs/screenshots/bills.png) | ![Records](docs/screenshots/records.png) |
| Add recurring bills, post variable bills, and set monthly budgets. | Browse and edit expenses in the current view. |

| Export & Delete |
|---|
| ![Export and delete](docs/screenshots/export.png) |
| Download reports and remove an expense by ID. |

---

## Quick start

**Requirements:** Python 3.11 or newer.

### Option A: uv (recommended)

```bash
uv venv
uv pip install -r requirements.txt
uv run streamlit run app.py
```

### Option B: pip

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Then open **http://localhost:8501** in your browser. To stop the app, press **Ctrl+C** in the terminal.

---

## How to use it

### 1. Set up once

1. Open **Settings** in the sidebar.
2. Choose your **Display currency**.
3. Enter your **Take-home income per month**. This powers the budget status.
4. If you use both currencies, enter the **exchange rate** (for example, `56` for PHP per 1 USD).
5. Click **Save settings**.

### 2. Add your recurring bills

Go to the **Bills & Budgets** tab and fill in **Recurring Bills**:

- **Rent, Wi-Fi, phone, subscriptions:** enter the fixed amount and the due day. They post automatically.
- **Electricity, water, and other variable bills:** enter `0` as the amount. Each month, the bill appears under **Variable Bills to Enter** from its due day. Type the amount and click **Post Bill**.

### 3. Set category budgets

In **Bills & Budgets**, scroll to **Monthly Category Budgets**, type an amount beside each category, and click **Save Budgets**.

### 4. Record expenses as you go

In the sidebar, under **Add New Expense**, enter the amount, currency, category, and an optional note. Click **Add Expense**.

### 5. Review your spending

- **Overview:** trend, top categories, and the budget group breakdown.
- **Insights:** how this month compares with your income and budgets, plus the forecast.
- **Records:** every expense in the current view. Pick one under **Edit an Expense** to change it.

### 6. Export or clean up

- **Export & Delete:** download CSV or Excel reports, or delete an expense by its ID.

For a full walkthrough of every screen and option, see the **[User Manual](docs/USER_MANUAL.md)**.

---

## Project structure

```
PythonExpenseTracker/
├── app.py                  # The whole application
├── .streamlit/
│   └── config.toml         # Dark theme settings
├── docs/
│   ├── USER_MANUAL.md      # Step-by-step user guide
│   └── screenshots/        # Images used in this README
├── requirements.txt        # Python dependencies
├── pyproject.toml          # Project metadata
├── .gitignore
└── expenses.db             # Created automatically; your data (not committed)
```

---

## Tech stack

| Part | Library |
|------|---------|
| User interface | Streamlit |
| Storage | SQLite (built into Python) |
| Data processing | pandas, NumPy |
| Charts | Plotly |
| Excel export | openpyxl |

The dashboard needs **Streamlit 1.68 or newer** (pinned in `requirements.txt`).

---

## Data and privacy

- All data is stored locally in `expenses.db`, in the folder you run the app from.
- `expenses.db` is listed in `.gitignore`, so it is not committed to version control.
- To back up, stop the app and copy `expenses.db` somewhere safe.

---

## More help

- **[User Manual](docs/USER_MANUAL.md):** installation, every screen, troubleshooting, and backup.
- Settings and expense data are stored in the same database. Deleting `expenses.db` removes everything, so back it up first.
