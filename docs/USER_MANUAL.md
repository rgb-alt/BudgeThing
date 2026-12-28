# Expense Tracker Dashboard: User Manual

This manual explains how to install, run, and use the Expense Tracker Dashboard.

---

## 1. Getting Started

### Requirements

- Python 3.11 or newer
- The project folder (it contains `app.py` and `requirements.txt`)

### Install

From the project folder, using **uv** (recommended):

```bash
uv venv
uv pip install -r requirements.txt
```

Or using **pip**:

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### Run

```bash
uv run streamlit run app.py     # or: streamlit run app.py
```

Streamlit prints a local address, usually **http://localhost:8501**. Open it in your browser. Press **Ctrl+C** in the terminal to stop the app.

### Where your data is stored

Everything is saved in `expenses.db` in the folder you run the app from. The file is created automatically on first run. To back up your data, copy this file. Keep it private, because it contains your financial records.

---

## 2. Screen Layout

| Area | What it does |
|------|--------------|
| **Sidebar: Settings** | Display currency, take-home income, and exchange rate |
| **Sidebar: Add New Expense** | Record a new expense |
| **Header strip** | Shows the period covered, the currency, and the exchange rate in use |
| **Filters** | Narrow the data by month, category, minimum amount, or note text |
| **KPI cards** | Total spent, number of expenses, and average expense for the current view |
| **Tabs** | Overview, Insights, Bills & Budgets, Records, and Export & Delete |

Every visual and every number responds to the filters.

---

## 3. First-Time Setup

1. Open **Settings** in the sidebar.
2. Choose your **Display currency** (US Dollar or Philippine Peso).
3. Enter your **Take-home income per month**. This powers the budget status.
4. If you use both currencies, enter the **Exchange rate: PHP per 1 USD**, for example `56`.
5. Click **Save settings**.

With no expenses yet, the dashboard shows a prompt to add your first expense.

---

## 4. Adding an Expense

In the sidebar, under **Add New Expense**:

1. Enter the **Amount**. It must be greater than zero.
2. Choose the **Currency** the amount was paid in.
3. Choose a **Category**. Categories are grouped as follows:

   | Group | Categories |
   |-------|-----------|
   | Housing | Rent |
   | Utilities | Electricity, Water, Gas, Wi-Fi & Internet, Phone |
   | Essentials | Groceries, Food, Transport, Health, Insurance |
   | Lifestyle | Travel, Subscriptions, Shopping, Entertainment, Education, Other |

4. Optionally add a **Note**, such as "coffee with Sam".
5. Set the **Date** and **Time**.
6. Click **Add Expense**.

**Tip:** Each expense keeps the exchange rate that was current when you added it. Changing the rate later does not change the totals for past expenses.

---

## 5. Filters and Search

- **Month:** shows one month, or All.
- **Category:** shows one category, or All.
- **Minimum Amount:** hides expenses below this value.
- **Search Notes:** matches text in the note, without regard to case. For example, `coffee` finds "Coffee", "coffee beans", and "iced COFFEE".

If no expenses match, the dashboard says so instead of showing empty charts.

---

## 6. Overview Tab

- **Monthly Expense Trend:** spending per month. The dashed line is a forecast for the next month. The forecast needs at least 3 months of data.
- **Top Spending Categories:** the six largest categories.
- **Spending by Budget Group:** the share of spending in each group.
- **Group Breakdown:** the totals behind the donut chart.

Hover over any point or bar to see its exact value.

---

## 7. Insights Tab

- **Budget Status:** compares the latest month's spending with your take-home income.
  - **Green (On track):** under 70% of income
  - **Amber (Watch spending):** 70% to 90%
  - **Red (Over budget risk):** above 90%
- **Category Budgets:** for each category that has a budget, shows the budget, the amount spent in the latest month, the percentage used, and a status.
- **Forecast:** the predicted spending for next month, and the average monthly change.
- **Analysis:** average monthly spend, the latest month compared with the one before, the highest month, the top category, and the largest single expense.

Forecasts are simple trend estimates. Actual spending can differ.

---

## 8. Bills & Budgets Tab

### Recurring bills

Use this for rent, electricity, Wi-Fi, phone, subscriptions, and other regular costs.

1. Under **Recurring Bills**, enter the **Bill name**.
2. Enter the **Fixed amount**. Enter **0** for a variable bill (see below).
3. Choose the **Category**, the **Due day of month** (1 to 28), and the **Currency**.
4. Click **Add Bill**.

Fixed bills are posted automatically on their due day, once per month, and appear in Records. Reloading the app never creates duplicates.

**Variable bills** (for example, electricity):

1. Add the bill with an amount of **0**.
2. From its due day onward, the bill appears under **Variable Bills to Enter** until you post it.
3. Enter the month's amount and click **Post Bill**.

The tab label shows how many variable bills are waiting, for example "Bills & Budgets (1 to enter)".

**Removing a bill** stops future postings. Expenses already posted stay in Records.

### Category budgets

1. Under **Monthly Category Budgets**, type a monthly amount next to each category.
2. Leave a category at **0** to have no budget for it.
3. Click **Save Budgets**.

Budgets appear in the Insights tab, compared with the latest month's spending.

---

## 9. Records Tab

- The table lists the expenses in the current view. The **Entered In** column shows the currency each one was recorded in.
- **Edit an Expense:** choose an expense from the list, change any field, and click **Save Changes**. The list only shows expenses in the current filtered view.

**Note on currency edits:** if you change an expense's currency, it is converted at the current exchange rate. If you change only the amount, note, category, or date, its original rate is kept.

---

## 10. Export and Delete

### Export

- **Monthly Report (CSV):** totals per month.
- **Filtered Records (CSV):** the expenses in the current view.
- **Filtered Records (Excel):** the same expenses, plus a monthly sheet, in one workbook.

### Delete an expense

1. Find the expense's **ID** in the Records table.
2. Enter the ID under **Delete an Expense**.
3. Click **Delete Expense**.

Deleting an expense cannot be undone. If you delete a posted bill expense, the bill will not post again for that month.

---

## 11. Currency and Exchange Rates

- The **display currency** controls how all amounts are shown.
- Each expense is stored in the currency it was entered in.
- Amounts in the other currency are converted with the rate saved on each expense. Expenses without a stored rate use the current rate.
- If expenses in two currencies exist and no rate is set, the dashboard shows a warning and leaves those amounts unconverted. Enter the rate in Settings to fix this.
- Conversions are not updated automatically. Enter the rate you want to use.

---

## 12. Troubleshooting

| Problem | What to do |
|---------|-----------|
| The page says "No expenses recorded yet" | Add an expense from the sidebar. |
| The page says "No expenses match the current filters" | Set Month and Category to All, and reset Minimum Amount to 0. |
| The trend chart has no forecast | At least 3 months of data are needed in the current view. |
| Budget status says to set income | Enter your take-home income in Settings. |
| A warning says some expenses have no exchange rate | Enter the rate in Settings. |
| `streamlit` is not recognized | Activate your virtual environment, then run `pip install -r requirements.txt` again. |
| The app is not responding | Check that the terminal is still running, then reload the browser. |

---

## 13. Privacy and Backup

- All data stays on your computer in `expenses.db`.
- Do not commit `expenses.db` to a shared repository. The project's `.gitignore` excludes it.
- To back up, copy `expenses.db` to a safe location while the app is stopped.

