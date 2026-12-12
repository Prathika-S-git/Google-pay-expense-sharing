"""Pure split / balance logic (no Flask, no database) so it is easy to test.
All money is handled in paise (integers) to avoid floating point errors."""
import re


def to_paise(x):
    return int(round(float(x) * 100))


def fmt(paise):
    return f"{paise / 100:,.2f}"


def equal_split(total, user_ids):
    """Split `total` paise equally; leftover paise go to the first people."""
    base, rem = divmod(total, len(user_ids))
    return {u: base + (1 if i < rem else 0) for i, u in enumerate(user_ids)}


def exact_split(total, amounts):
    """amounts: {user_id: rupees}. Must add up to the total."""
    shares = {u: to_paise(a) for u, a in amounts.items()}
    if sum(shares.values()) != total:
        raise ValueError(f"Amounts must add up to {fmt(total)} (got {fmt(sum(shares.values()))})")
    return shares


def percent_split(total, percents):
    """percents: {user_id: percent}. Must add up to 100."""
    if abs(sum(percents.values()) - 100) > 0.01:
        raise ValueError(f"Percentages must add up to 100 (got {sum(percents.values()):g})")
    ids = list(percents)
    shares = {u: int(round(total * percents[u] / 100)) for u in ids}
    shares[ids[0]] += total - sum(shares.values())  # put rounding difference on first person
    return shares


def compute_balances(user_ids, expenses, splits, settlements):
    """Net balance per user in paise. Positive = gets back, negative = owes.
    expenses: iterable of (id, payer_id, amount); splits: (expense_id, user_id, share);
    settlements: (from_id, to_id, amount)."""
    bal = {u: 0 for u in user_ids}
    for _id, payer, amount in expenses:
        bal[payer] += amount
    for _eid, uid, share in splits:
        bal[uid] -= share
    for frm, to, amount in settlements:
        bal[frm] += amount
        bal[to] -= amount
    return bal


def simplify(balances):
    """Greedy settlement plan: largest debtor pays largest creditor.
    Returns [(from_id, to_id, paise)] with at most n-1 payments."""
    cred = sorted([[u, b] for u, b in balances.items() if b > 0], key=lambda x: -x[1])
    debt = sorted([[u, -b] for u, b in balances.items() if b < 0], key=lambda x: -x[1])
    plan, i, j = [], 0, 0
    while i < len(cred) and j < len(debt):
        m = min(cred[i][1], debt[j][1])
        plan.append((debt[j][0], cred[i][0], m))
        cred[i][1] -= m
        debt[j][1] -= m
        if cred[i][1] == 0:
            i += 1
        if debt[j][1] == 0:
            j += 1
    return plan


CATEGORIES = [
    (r"food|dinner|lunch|breakfast|pizza|biryani|idli|dosa|cafe|coffee|restaurant|snack", "Food"),
    (r"cab|uber|ola|taxi|fuel|petrol|diesel|auto|bus|train|flight", "Travel"),
    (r"hotel|stay|room|resort|airbnb", "Stay"),
    (r"movie|ticket|show|game|concert", "Fun"),
    (r"grocer|milk|veg|mart|bigbasket|swiggy|zepto", "Groceries"),
    (r"rent|bill|wifi|electric|water|gas|recharge", "Bills"),
]


def categorize(description):
    for pattern, name in CATEGORIES:
        if re.search(pattern, description, re.I):
            return name
    return "General"
