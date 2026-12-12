# SplitPay – Expense Sharing (Python + Flask + SQLite)

A Google Pay-style expense sharing app. Add shared expenses, split them equally or with custom amounts/percentages, track each user's transaction history, and see who owes whom.

## Features
- Add expenses with description, amount and payer
- **Equal split** and **custom split** (exact amounts or percentages) with server-side validation
- **Transaction history per user** (shows each person's balance impact per transaction)
- Automatic calculation of shared amounts and a **balance summary** between users
- Minimal settlement plan ("who pays whom") and recording of settlements
- Keyword-based auto-categorisation (Food, Travel, Stay, Fun, Groceries, Bills)
- **SQLite database** (tables: users, expenses, splits, settlements). Money is stored as integer paise, so there are no rounding errors.

## Tech stack
Python 3.9+, Flask, SQLite (built-in `sqlite3`), Jinja2 template, plain CSS/JS.

## Setup
```bash
git clone https://github.com/shanmugaprathika-prog/Splitpay.git
cd Splitpay
python -m venv venv
venv\Scripts\activate        # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. The database file `splitpay.db` is created automatically on first run.

## Usage
1. Add friends in **Balances**.
2. Fill **Add an expense**, choose Equal / Exact / Percent, tick who is involved, submit.
3. See **Balances** and **Settle up**; click **Pay** to record a settlement.
4. Use **Transaction history** to filter by user.

## Project structure
```
app.py             Flask routes + SQLite database
splitlogic.py      Split, balance and settlement algorithms (pure Python)
templates/         index.html
test_splitlogic.py Unit tests  (run: pytest)
```

## How it works
- Balance = amount paid − own share (+ settlements). Positive = gets back, negative = owes.
- Settlement plan: greedy matching of largest debtor with largest creditor (at most n−1 payments).
- Equal splits distribute leftover paise so shares always add up exactly.

## Limitations / future work
- No login (single shared group); add authentication and groups.
- Categorisation is rule-based; a trained text classifier would be the ML extension.

## Screenshots
_Add screenshots here._
