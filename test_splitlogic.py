import splitlogic as sl

def test_equal_split_adds_up():
    s = sl.equal_split(10000, [1, 2, 3])
    assert sum(s.values()) == 10000 and sorted(s.values()) == [3333, 3333, 3334]

def test_exact_and_percent():
    assert sl.exact_split(9000, {1: 50, 2: 40}) == {1: 5000, 2: 4000}
    assert sum(sl.percent_split(10000, {1: 33.33, 2: 33.33, 3: 33.34}).values()) == 10000
    for bad in (lambda: sl.exact_split(9000, {1: 50}), lambda: sl.percent_split(9000, {1: 50})):
        try: bad(); assert False
        except ValueError: pass

def test_balances_and_settlement():
    # A pays 900 split A,B,C -> A +600, B -300, C -300
    bal = sl.compute_balances([1, 2, 3], [(1, 1, 90000)],
                              [(1, 1, 30000), (1, 2, 30000), (1, 3, 30000)], [])
    assert bal == {1: 60000, 2: -30000, 3: -30000} and sum(bal.values()) == 0
    plan = sl.simplify(bal)
    assert sorted(plan) == [(2, 1, 30000), (3, 1, 30000)]
    bal2 = sl.compute_balances([1, 2, 3], [(1, 1, 90000)],
                               [(1, 1, 30000), (1, 2, 30000), (1, 3, 30000)], [(2, 1, 30000), (3, 1, 30000)])
    assert all(v == 0 for v in bal2.values())

def test_categorize():
    assert sl.categorize("Dinner at Murugan Idli") == "Food"
    assert sl.categorize("Uber to airport") == "Travel"
    assert sl.categorize("misc") == "General"
