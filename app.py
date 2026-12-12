"""SplitPay - Google Pay style expense sharing (Python + Flask + SQLite)."""
import os
import sqlite3

from flask import Flask, flash, g, redirect, render_template, request, url_for

import splitlogic as sl

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SPLITPAY_DB", os.path.join(BASE, "splitpay.db"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.jinja_env.filters["money"] = sl.fmt

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS expenses(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  description TEXT NOT NULL,
  category TEXT NOT NULL,
  amount INTEGER NOT NULL CHECK(amount > 0),      -- paise
  payer_id INTEGER NOT NULL REFERENCES users(id),
  split_type TEXT NOT NULL,                        -- equal | exact | percent
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS splits(
  expense_id INTEGER NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id),
  share INTEGER NOT NULL,                          -- paise
  PRIMARY KEY(expense_id, user_id));
CREATE TABLE IF NOT EXISTS settlements(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  from_id INTEGER NOT NULL REFERENCES users(id),
  to_id INTEGER NOT NULL REFERENCES users(id),
  amount INTEGER NOT NULL CHECK(amount > 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.executemany("INSERT INTO users(name) VALUES(?)",
                         [("You",), ("Priya",), ("Arjun",), ("Meena",)])
    conn.commit()
    conn.close()


def get_balances():
    c = db()
    users = c.execute("SELECT id, name FROM users ORDER BY id").fetchall()
    bal = sl.compute_balances(
        [u["id"] for u in users],
        [tuple(r) for r in c.execute("SELECT id, payer_id, amount FROM expenses")],
        [tuple(r) for r in c.execute("SELECT expense_id, user_id, share FROM splits")],
        [tuple(r) for r in c.execute("SELECT from_id, to_id, amount FROM settlements")],
    )
    return users, bal


def history_for(user_id):
    """All transactions involving user_id (or everyone if None), newest first."""
    c = db()
    names = {u["id"]: u["name"] for u in c.execute("SELECT id, name FROM users")}
    events = []
    for e in c.execute("SELECT * FROM expenses"):
        sh = {r["user_id"]: r["share"] for r in
              c.execute("SELECT user_id, share FROM splits WHERE expense_id=?", (e["id"],))}
        if user_id and e["payer_id"] != user_id and user_id not in sh:
            continue
        effect = None
        if user_id:
            effect = (e["amount"] if e["payer_id"] == user_id else 0) - sh.get(user_id, 0)
        events.append(dict(kind="expense", id=e["id"], when=e["created_at"], title=e["description"],
                           category=e["category"], amount=e["amount"], effect=effect,
                           detail=f'{names[e["payer_id"]]} paid · {e["split_type"]} split · ' +
                                  ", ".join(f"{names[u]} {sl.fmt(s)}" for u, s in sh.items())))
    for s in c.execute("SELECT * FROM settlements"):
        if user_id and user_id not in (s["from_id"], s["to_id"]):
            continue
        effect = None
        if user_id:
            effect = s["amount"] if s["from_id"] == user_id else -s["amount"]
        events.append(dict(kind="settlement", id=s["id"], when=s["created_at"],
                           title=f'{names[s["from_id"]]} paid {names[s["to_id"]]}',
                           category="Settlement", amount=s["amount"], effect=effect, detail=""))
    events.sort(key=lambda e: (e["when"], e["id"]), reverse=True)
    return events


@app.route("/")
def index():
    users, bal = get_balances()
    names = {u["id"]: u["name"] for u in users}
    plan = [(f, t, a) for f, t, a in sl.simplify(bal)]
    sel = request.args.get("user", type=int)
    total = db().execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0]
    return render_template("index.html", users=users, names=names, bal=bal, plan=plan,
                           selected=sel, history=history_for(sel), total=total)


@app.post("/users")
def add_user():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Enter a name.")
    else:
        try:
            db().execute("INSERT INTO users(name) VALUES(?)", (name,))
            db().commit()
        except sqlite3.IntegrityError:
            flash(f"{name} is already in the group.")
    return redirect(url_for("index"))


@app.post("/expenses")
def add_expense():
    f = request.form
    desc = f.get("description", "").strip()
    try:
        total = sl.to_paise(f.get("amount", ""))
    except ValueError:
        total = 0
    payer = f.get("payer", type=int)
    split_type = f.get("split_type", "equal")
    people = f.getlist("participant", type=int)
    if not desc or total <= 0 or not payer or not people:
        flash("Enter a description, an amount above 0, a payer and at least one person.")
        return redirect(url_for("index"))
    try:
        if split_type == "equal":
            shares = sl.equal_split(total, people)
        else:
            vals = {u: float(f.get(f"value_{u}") or 0) for u in people}
            shares = (sl.exact_split(total, vals) if split_type == "exact"
                      else sl.percent_split(total, vals))
    except ValueError as err:
        flash(str(err))
        return redirect(url_for("index"))
    c = db()
    cur = c.execute("INSERT INTO expenses(description, category, amount, payer_id, split_type) "
                    "VALUES(?,?,?,?,?)", (desc, sl.categorize(desc), total, payer, split_type))
    c.executemany("INSERT INTO splits(expense_id, user_id, share) VALUES(?,?,?)",
                  [(cur.lastrowid, u, s) for u, s in shares.items()])
    c.commit()
    flash("Expense added.")
    return redirect(url_for("index"))


@app.post("/settle")
def settle():
    f = request.form
    db().execute("INSERT INTO settlements(from_id, to_id, amount) VALUES(?,?,?)",
                 (f.get("from_id", type=int), f.get("to_id", type=int), f.get("amount", type=int)))
    db().commit()
    flash("Settlement recorded.")
    return redirect(url_for("index"))


@app.post("/delete/<kind>/<int:item_id>")
def delete(kind, item_id):
    table = {"expense": "expenses", "settlement": "settlements"}.get(kind)
    if table:
        db().execute(f"DELETE FROM {table} WHERE id=?", (item_id,))
        db().commit()
    return redirect(request.referrer or url_for("index"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
