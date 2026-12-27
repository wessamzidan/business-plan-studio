#!/usr/bin/env python3
"""Known-answer tests for the Business Plan Studio scripts, and tests for the installer.

Run from the repository root:  python3 tests/test_scripts.py
Every expected value below was worked out independently of the code under test.
"""
import argparse
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(HERE, "..", "plugins", "business-plan-studio", "skills")
CANDIDATES = [os.path.join(HERE, "..", "shared", "scripts")] + [
    os.path.join(SKILLS, s, "scripts") for s in ("business-plan-coach", "business-plan-financials",
                                                 "business-plan-market-research", "business-plan-review")]
DIRS = [os.path.abspath(p) for p in CANDIDATES if os.path.isdir(p)]
for d in reversed(DIRS):
    sys.path.insert(0, d)


def script_path(name):
    """Each skill ships only the scripts it uses, so look in every skill."""
    return next(os.path.join(d, name) for d in DIRS if os.path.exists(os.path.join(d, name)))


import bizcalc  # noqa: E402
import check_plan  # noqa: E402
import fin_model  # noqa: E402
import market_size  # noqa: E402
import plan_catalog as cat  # noqa: E402
import plan_state  # noqa: E402
import score_plan  # noqa: E402


def ns(**kw):
    base = dict(fixed=None, hours=None, task_hours=None, direct=None, price=None, margin_pct=None, unit_cost=None,
                variable_pct=None, cost=None, markup_pct=None, days=None, arpu=None, gross_margin_pct=None,
                churn_pct=None, cac=None, monthly_margin=None, amount=None, rate=None, months=None, grace=None,
                low_point=None, buffer=None, start=None, end=None, capacity=None, demand=None, part=None,
                whole=None, inclusive=False, cash_available=None, debt_service=None)
    base.update(kw)
    return argparse.Namespace(**base)


def wj(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def rj(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run(script, *args, cwd=None):
    return subprocess.run([sys.executable, script_path(script), *args], capture_output=True, text=True, cwd=cwd)


class Bizcalc(unittest.TestCase):
    def test_cost_per_hour_and_min_price(self):
        self.assertEqual(bizcalc.cost_per_hour(ns(fixed=48000, hours=400))["cost_per_hour"], 120.0)
        r = bizcalc.min_price(ns(fixed=48000, hours=400, task_hours=30, direct=1500, price=5000))
        self.assertEqual(r["minimum_price"], 5100)
        self.assertEqual(r["status"], "BELOW MINIMUM PRICE")
        r = bizcalc.min_price(ns(fixed=48000, hours=400, task_hours=30, direct=1500, margin_pct=25))
        self.assertEqual(r["price_for_margin"], 6800)  # 5100 / 0.75

    def test_unit_margin_and_markup(self):
        r = bizcalc.unit_margin(ns(price=120, unit_cost=70, variable_pct=3))
        self.assertEqual(r["contribution_per_unit"], 46.4)
        self.assertEqual(r["contribution_margin_pct"], 38.67)
        self.assertEqual(bizcalc.unit_margin(ns(price=10, unit_cost=12))["status"], "LOSS ON EVERY UNIT")
        r = bizcalc.markup_margin(ns(cost=100, markup_pct=50))
        self.assertEqual((r["price"], r["margin_pct"]), (150.0, 33.33))
        self.assertEqual(bizcalc.markup_margin(ns(cost=60, margin_pct=40))["price"], 100.0)

    def test_break_even(self):
        r = bizcalc.break_even(ns(fixed=60000, price=18, unit_cost=7, days=26))
        self.assertEqual(r["break_even_units_rounded_up"], 5455)
        self.assertEqual(r["break_even_units_per_day"], 209.79)
        self.assertEqual(bizcalc.break_even(ns(fixed=2700, price=0.8, unit_cost=0.35))["break_even_units_rounded_up"], 6000)
        with self.assertRaises(SystemExit):
            bizcalc.break_even(ns(fixed=100, price=5, unit_cost=6))

    def test_ltv_cac_loan_funding(self):
        r = bizcalc.ltv_cac(ns(arpu=49, gross_margin_pct=80, churn_pct=4, cac=245))
        self.assertEqual((r["ltv"], r["ltv_to_cac"], r["cac_payback_months"]), (980, 4.0, 6.25))
        r = bizcalc.loan(ns(amount=100000, rate=18, months=24, grace=3))
        self.assertEqual(r["grace_payment_interest_only"], 1500.0)
        self.assertEqual(r["instalment_after_grace"], 5586.55)
        self.assertEqual(r["schedule_extract"][-1]["balance"], 0.0)
        r = bizcalc.loan(ns(amount=12000, rate=0, months=12))
        self.assertEqual((r["instalment_after_grace"], r["total_interest"]), (1000.0, 0.0))
        self.assertEqual(bizcalc.funding_need(ns(low_point=-80000, buffer=60000))["funding_need"], 140000)
        self.assertEqual(bizcalc.funding_need(ns(low_point=90000, buffer=60000))["funding_need"], 0)

    def test_growth_capacity_vat_dscr(self):
        self.assertEqual(bizcalc.growth(ns(start=1, end=2, months=12))["monthly_growth_pct"], 5.95)
        self.assertEqual(bizcalc.growth(ns(start=100, rate=10, months=2))["end_value"], 121.0)
        self.assertEqual(bizcalc.capacity(ns(capacity=624, demand=470))["utilisation_pct"], 75.32)
        self.assertEqual(bizcalc.capacity(ns(capacity=480, demand=560))["status"], "OVER CAPACITY")
        self.assertEqual(bizcalc.vat(ns(amount=114, rate=14, inclusive=True))["net"], 100.0)
        self.assertEqual(bizcalc.vat(ns(amount=100, rate=15))["gross"], 115.0)
        self.assertEqual(bizcalc.dscr(ns(cash_available=9000, debt_service=6000))["dscr"], 1.5)

    def test_cli_and_errors(self):
        r = run("bizcalc.py", "pct", "--part", "20", "--whole", "80", "--json")
        self.assertEqual(json.loads(r.stdout)["pct"], 25.0)
        r = run("bizcalc.py", "cost-per-hour", "--fixed", "100", "--hours", "0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Input error", r.stderr)


BASE = {"currency": "EGP", "start": "2027-01", "months": 12, "opening_cash": 1000,
        "streams": [{"name": "Packs", "type": "units", "volume": 100, "price": 10, "unit_cost": 4}],
        "fixed_costs": [{"name": "Rent", "monthly": 200}]}


class FinModel(unittest.TestCase):
    def test_flat_units_model(self):
        r = fin_model.run_model(BASE)
        m = r["monthly"][0]
        self.assertEqual((m["revenue"], m["cost_of_sales"], m["ebitda"]), (1000, 400, 400))
        self.assertEqual(r["monthly"][-1]["cash_end"], 1000 + 12 * 400)
        self.assertEqual(r["years"][0]["gross_margin_pct"], 60.0)
        self.assertEqual(r["summary"]["break_even_month"], "2027-01")
        self.assertEqual(r["summary"]["cash_low_point"], 1400)

    def test_ramp_cap_seasonality_price_growth(self):
        s = copy.deepcopy(BASE)
        s["months"] = 24
        s["streams"][0].update({"volume": {"start": 100, "growth_pct": 10, "max": 121}, "price_growth_pct_yearly": 10,
                                "seasonality": [2] + [1] * 11})
        r = fin_model.run_model(s)
        rev = [round(m["revenue"], 2) for m in r["monthly"]]
        self.assertEqual(rev[0], 2000.0)      # 100 x 2 (January) x 10
        self.assertEqual(rev[1], 1100.0)      # 110 x 10
        self.assertEqual(rev[2], 1210.0)      # capped at 121
        self.assertEqual(rev[12], 2662.0)     # 121 x 2 x 11 (price +10% in year 2)

    def test_subscription_and_budget_cac(self):
        s = {"currency": "USD", "start": "2027-01", "months": 12,
             "streams": [{"name": "Plan", "type": "subscription", "customers_start": 100, "new": {"start": 20},
                          "churn_pct": 5, "price": 10}]}
        d = fin_model.run_model(s)["streams"][0]["driver"]
        self.assertAlmostEqual(d[0], 115.0)
        self.assertAlmostEqual(d[1], 129.25)
        s["streams"][0]["new"] = {"from_budget": 1000, "cac": 100}
        r = fin_model.run_model(s)
        self.assertAlmostEqual(r["streams"][0]["driver"][0], 105.0)   # 95 + 10 new
        self.assertEqual(r["monthly"][0]["fixed_costs"], 1000)        # the budget is a cost
        down = fin_model.run_model(fin_model.apply_mods(s, {"volume_pct": -50}))
        self.assertAlmostEqual(down["streams"][0]["driver"][0], 100.0)  # same budget buys 5, not 10
        self.assertEqual(down["monthly"][0]["fixed_costs"], 1000)

    def test_hours_gmv_rental_schedule(self):
        s = {"currency": "USD", "start": "2027-01", "months": 12, "streams": [
            {"name": "Consulting", "type": "hours", "capacity_hours": 160, "utilisation_pct": {"start": 50, "growth_pts": 10, "max": 90}, "rate": 40},
            {"name": "Market", "type": "gmv", "gmv": 10000, "take_rate_pct": 10, "cost_pct": 20},
            {"name": "Desks", "type": "rental", "units_available": 10, "occupancy_pct": {"start": 40, "growth_pts": 20, "max": 100}, "price": 100},
            {"name": "Grant work", "type": "schedule", "amounts": {"2027-03": 5000}}]}
        r = fin_model.run_model(s)
        by = {x["name"]: x for x in r["streams"]}
        self.assertEqual(by["Consulting"]["revenue"][0], 3200)     # 160 x 50% x 40
        self.assertEqual(by["Consulting"]["revenue"][5], 5760)     # capped at 90%
        self.assertEqual((by["Market"]["revenue"][0], by["Market"]["cogs"][0]), (1000, 200))
        self.assertEqual([by["Desks"]["revenue"][k] for k in (0, 3, 4)], [400, 1000, 1000])
        self.assertEqual((by["Grant work"]["revenue"][1], by["Grant work"]["revenue"][2]), (0, 5000))

    def test_cash_timing(self):
        s = copy.deepcopy(BASE)
        s["fixed_costs"] = []
        s["streams"][0]["collection_days"] = 30
        s["payment_days"] = 60
        r = fin_model.run_model(s)
        self.assertEqual(r["monthly"][0]["cash_in_sales"], 0)
        self.assertEqual(r["monthly"][1]["cash_in_sales"], 1000)
        self.assertEqual(r["monthly"][1]["cash_out_cost_of_sales"], 0)
        self.assertEqual(r["monthly"][2]["cash_out_cost_of_sales"], 400)
        self.assertEqual(r["summary"]["receivables_at_end"], 1000)
        self.assertEqual(r["summary"]["payables_at_end"], 800)
        s["payment_days"] = 0
        s["inventory_days"] = 30            # stock bought a month before it is sold
        r = fin_model.run_model(s)
        self.assertEqual(r["monthly"][0]["cash_out_cost_of_sales"], 800)   # months 1 and 2 both land in month 1
        self.assertEqual(r["summary"]["payables_at_end"], 0)

    def test_team_capex_loan_tax(self):
        s = copy.deepcopy(BASE)
        s["team"] = [{"role": "Baker", "count": 2, "monthly_salary": 100, "start": "2027-03"}]
        s["employer_oncost_pct"] = 20
        s["capex"] = [{"name": "Oven", "amount": 1200, "month": "2027-01", "life_months": 12}]
        s["financing"] = [{"type": "loan", "amount": 100000, "month": "2027-01", "rate_pct": 18, "term_months": 24, "grace_months": 3},
                          {"type": "equity", "amount": 500, "month": "2027-02"}, {"type": "grant", "amount": 300, "month": "2027-02"}]
        s["tax"] = {"basis": "turnover", "rate_pct": 1}
        r = fin_model.run_model(s)
        m = r["monthly"]
        self.assertEqual((m[1]["payroll"], m[2]["payroll"]), (0, 240))
        self.assertEqual((m[0]["capex"], m[0]["depreciation"]), (1200, 100))
        self.assertEqual((m[0]["loan_in"], m[0]["interest"]), (100000, 0))
        self.assertEqual(m[1]["interest"], 1500)
        self.assertEqual(m[3]["loan_principal"], 0)                       # third grace month
        self.assertAlmostEqual(m[4]["interest"] + m[4]["loan_principal"], 5586.55, places=2)
        self.assertEqual((m[1]["equity_in"], m[1]["grants_in"]), (500, 300))
        self.assertEqual(m[0]["tax"], 10)
        s["tax"] = {"basis": "profit", "rate_pct": 10}
        s["financing"] = []
        r = fin_model.run_model(s)
        pbt = sum(x["ebitda"] - x["depreciation"] - x["interest"] for x in r["monthly"])
        self.assertAlmostEqual(r["monthly"][11]["tax"], pbt * 0.1)
        self.assertEqual(sum(x["tax"] for x in r["monthly"][:11]), 0)

    def test_funding_need_scenarios_sensitivity_export(self):
        s = copy.deepcopy(BASE)
        s["opening_cash"] = 0
        s["min_cash_buffer"] = 1000
        s["fixed_costs"] = [{"name": "Rent", "monthly": 900}]
        s["streams"][0]["capacity"] = 90
        s["financing"] = [{"type": "equity", "amount": 5000, "month": "2027-01"}]
        s["scenarios"] = {"downside": {"volume_pct": -50, "cost_pct": 10}}
        s["sensitivity"] = ["price"]
        r = fin_model.run_all(s)
        # base: 600 gross - 900 rent = -300 a month; with 5000 equity the low point is 1400 in month 12
        self.assertEqual(r["summary"]["cash_low_point"], 1400)
        self.assertEqual(r["summary"]["funding_need"], 0)
        self.assertEqual(r["summary"]["funding_need_without_financing"], 4600)   # buffer 1000 - (-3600)
        self.assertEqual(r["summary"]["break_even_month"], None)
        self.assertTrue(any("capacity" in w for w in r["warnings"]))
        # downside: 50 x (10 - 4.4) = 280 gross; rent 990
        self.assertAlmostEqual(r["scenarios"]["downside"]["years"][0]["ebitda"], 12 * (280 - 990))
        self.assertEqual(len(r["sensitivity"]), 4)
        self.assertAlmostEqual(r["sensitivity"][0]["year1_net_profit"], 12 * (100 * (8 - 4) - 900))
        ex = fin_model.state_export(r)
        self.assertEqual(ex["forecast.revenue_y1"], 12000)
        self.assertEqual(ex["offer.packs.price"], 10)
        self.assertEqual((ex["capacity.packs"], ex["demand.packs"]), (90, 100))
        self.assertEqual(ex["funding.need_without_financing"], 4600)

    def test_example_and_bad_input(self):
        self.assertTrue(fin_model.run_all(fin_model.EXAMPLE)["monthly"])
        for bad in ({"currency": "EGP", "start": "2027-13", "streams": [{}]},
                    {"start": "2027-01", "streams": [{"type": "units"}]},
                    {"currency": "EGP", "start": "2027-01", "streams": []},
                    {"currency": "EGP", "start": "2027-01", "streams": [{"type": "magic"}]}):
            with self.assertRaises(fin_model.ModelError):
                fin_model.run_model(bad)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.json")
            wj(p, fin_model.EXAMPLE)
            r = run("fin_model.py", p, "--state-export", os.path.join(d, "n.json"), "--out", os.path.join(d, "m.md"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("forecast.revenue_y1", rj(os.path.join(d, "n.json")))


def results(numbers, check, **settings):
    """Rows of one check for a plan that holds only these numbers."""
    st = plan_state.new_state()
    st["settings"].update(settings)
    for k, v in numbers.items():
        st["numbers"][k] = v if isinstance(v, dict) else {"value": v, "label": "Estimate"}
    return [x for x in check_plan.checks(st) if x["check"] == check]


def product(**kw):
    """The flat 12-month model with its one product changed."""
    s = copy.deepcopy(BASE)
    s["streams"][0].update(kw)
    return s


class PriceCoversEveryCost(unittest.TestCase):
    def c01(self, spec):
        return [x["status"] for x in results(fin_model.state_export(fin_model.run_all(spec)), "C01")]

    def test_fees_turn_a_margin_into_a_loss(self):
        # 100 - 80 - 25% of 100 = -5 on every sale
        self.assertEqual(self.c01(product(price=100, unit_cost=80, variable_pct=25)), ["blocking"])

    def test_cost_given_as_share_of_price(self):
        s = product(price=100, cost_pct=90, variable_pct=15)      # 100 - 90 - 15 = -5
        del s["streams"][0]["unit_cost"]
        self.assertEqual(self.c01(s), ["blocking"])

    def test_profitable_sale_still_passes(self):
        self.assertEqual(self.c01(product(price=100, unit_cost=60, variable_pct=10)), ["pass"])

    def test_model_warns_about_a_loss_on_every_sale(self):
        w = fin_model.run_model(product(price=100, unit_cost=80, variable_pct=25))["warnings"]
        self.assertTrue(any("loses 5" in x for x in w), w)


def two_products(name_a, name_b):
    """Product A is sold at 50 and costs 70; product B is healthy."""
    s = copy.deepcopy(BASE)
    s["streams"] = [{"name": name_a, "type": "units", "volume": 100, "price": 50, "unit_cost": 70},
                    {"name": name_b, "type": "units", "volume": 100, "price": 100, "unit_cost": 40}]
    return s


class ProductNames(unittest.TestCase):
    def test_arabic_products_are_checked_separately(self):
        ex = fin_model.state_export(fin_model.run_all(two_products("تمور للخليج", "مخللات")))
        self.assertEqual(sorted(x["status"] for x in results(ex, "C01")), ["blocking", "pass"])
        self.assertIn("offer.تمور_للخليج.price", ex)

    def test_arabic_vowel_marks_do_not_split_a_name(self):
        ex = fin_model.state_export(fin_model.run_all(two_products("تمور مُعبَّأة", "مخللات")))
        self.assertIn("offer.تمور_معبأة.price", ex)

    def test_latin_names_keep_their_keys(self):
        ex = fin_model.state_export(fin_model.run_all(two_products("Bottled olive oil (FOB)", "Café 2.0")))
        self.assertEqual((ex["offer.bottled_olive_oil_fob.price"], ex["offer.café_2_0.price"]), (50, 100))

    def test_names_that_would_share_a_key_are_refused(self):
        for pair in (("Dates", "Dates"), ("Dates & figs", "dates figs"), ("!!!", "Dates")):
            with self.assertRaises(fin_model.ModelError, msg=pair):
                fin_model.run_model(two_products(*pair))


class UnreadableInputs(unittest.TestCase):
    """The model must stop on an input it cannot use, never ignore it."""

    def refuses(self, spec, *words):
        with self.assertRaises(fin_model.ModelError) as e:
            fin_model.run_all(spec)
        for w in words:
            self.assertIn(w, str(e.exception))

    def test_misspelt_stream_field(self):
        self.refuses(product(colection_days=90), "colection_days", "collection_days")

    def test_misspelt_field_elsewhere(self):
        for key, value, typo in (("team", [{"role": "Baker", "monthly_salary": 9000, "strat": "2027-02"}], "strat"),
                                 ("fixed_costs", [{"name": "Rent", "monthly": 200, "growth": 5}], "growth"),
                                 ("capex", [{"name": "Oven", "amount": 1, "life": 60}], "life"),
                                 ("financing", [{"type": "loan", "amount": 1, "rate_pct": 1, "term_months": 12, "grace": 2}], "grace"),
                                 ("tax", {"basis": "profit", "rate": 20}, "rate"),
                                 ("scenarios", {"downside": {"volume": -30}}, "volume"),
                                 ("oncost_pct", 18, "oncost_pct")):
            s = copy.deepcopy(BASE)
            s[key] = value
            self.refuses(s, typo)

    def test_field_of_another_stream_type(self):
        s = copy.deepcopy(BASE)
        s["streams"] = [{"name": "Market", "type": "gmv", "gmv": 10000, "take_rate_pct": 10, "unit_cost": 5}]
        self.refuses(s, "unit_cost", "gmv")

    def test_misspelt_growth_inside_a_ramp(self):
        self.refuses(product(volume={"start": 100, "growth": 5}), "growth_pct")

    def test_second_currency(self):
        self.refuses(product(currency="USD"), "USD", "EGP", "rate")
        self.assertTrue(fin_model.run_model(product(currency="EGP")))   # the plan's own currency is fine

    def test_unit_cost_and_cost_pct_together(self):
        self.refuses(product(unit_cost=4, cost_pct=40), "unit_cost", "cost_pct")

    def test_number_written_as_text(self):
        self.refuses(product(price="12,5"), "price")
        self.refuses(product(collection_days="30"), "collection_days")

    def test_text_inside_a_monthly_list(self):
        self.refuses(product(volume={"schedule": [100, "110"]}), "schedule")

    def test_every_documented_model_is_accepted(self):
        found = 0
        for folder in (os.path.join(HERE, "..", "plugin", "skills"), SKILLS):
            for d, _dirs, files in os.walk(folder):
                for f in (x for x in files if x.endswith(".md")):
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        for block in re.findall(r"```json\n(.*?)```", fh.read(), re.S):
                            if '"streams"' in block and '"currency"' in block:
                                with self.subTest(file=f):
                                    self.assertTrue(fin_model.run_all(json.loads(block))["monthly"])
                                found += 1
        self.assertGreaterEqual(found, 11)     # ten business types and the financials reference

    def test_notes_are_allowed(self):
        self.assertTrue(fin_model.run_model(product(label="Estimate", source="POS export", note="peak in summer")))


class CashTiming(unittest.TestCase):
    def test_volume_scenario_also_moves_the_sales_cap(self):
        s = product(volume={"start": 1000, "growth_pct": 10, "max": 1500})
        s["months"] = 24
        down = fin_model.run_model(fin_model.apply_mods(s, {"volume_pct": -30}))
        self.assertAlmostEqual(down["streams"][0]["driver"][23], 1050)       # 1500 less 30%
        self.assertAlmostEqual(down["years"][1]["revenue"], 0.7 * fin_model.run_model(s)["years"][1]["revenue"])

    def test_stock_for_sales_after_the_last_month_is_paid_for(self):
        s = product(price=100, unit_cost=60)
        s["inventory_days"] = 60
        r = fin_model.run_model(s)
        self.assertEqual([m["cash_out_cost_of_sales"] for m in r["monthly"][-2:]], [6000, 6000])
        self.assertEqual(r["summary"]["stock_paid_ahead_at_end"], 12000)

    def test_cash_does_not_depend_on_how_long_the_model_runs(self):
        for timing in ({"inventory_days": 60}, {"inventory_days": 75, "payment_days": 30}, {"payment_days": 60}):
            for collect in (0, 45, -30):
                s = product(price=100, unit_cost=60, collection_days=collect, volume={"start": 100, "growth_pct": 3},
                            seasonality=[1, 1, 2, 1, 1, 1, 1, .5, 1, 1, 1, 2])
                s.update(timing)
                long = dict(s, months=36)
                with self.subTest(timing=timing, collect=collect):
                    self.assertAlmostEqual(fin_model.run_model(s)["monthly"][-1]["cash_end"],
                                           fin_model.run_model(long)["monthly"][11]["cash_end"])

    def test_loan_taken_before_the_plan_starts(self):
        s = product()
        s["months"] = 24
        s["financing"] = [{"type": "loan", "amount": 120000, "month": "2026-01", "rate_pct": 12, "term_months": 24}]
        r = fin_model.run_all(s)
        m = r["monthly"]
        # payment 5648.82 a month; after 11 payments 68541.27 is left, so January 2027 carries 685.41 of interest
        self.assertAlmostEqual(m[0]["interest"], 685.41, places=2)
        self.assertAlmostEqual(sum(x["loan_principal"] for x in m), 68541.27, places=2)
        self.assertEqual((sum(x["loan_in"] for x in m), m[13]["interest"]), (0, 0))
        self.assertEqual(r["summary"]["financing_in_model"], 0)            # no new money arrives in the plan

    def test_need_before_new_money_still_pays_the_old_loan(self):
        s = product()
        s["min_cash_buffer"] = 0
        s["opening_cash"] = 0
        old = {"type": "loan", "amount": 120000, "month": "2026-01", "rate_pct": 0, "term_months": 24}   # 5000 a month
        s["financing"] = [old, {"type": "equity", "amount": 100000, "month": "2027-01"}]
        # 400 earned less 5000 repaid is -4600 a month for 12 months
        self.assertAlmostEqual(fin_model.run_all(s)["summary"]["funding_need_without_financing"], 55200)


def loan_model(**kw):
    """400 a month of EBITDA (4800 a year) and an interest-free loan of 12000 over 24 months: 500 a month."""
    s = copy.deepcopy(BASE)
    s.update({"months": 24, "opening_cash": 20000,
              "financing": [{"type": "loan", "amount": 12000, "month": "2027-01", "rate_pct": 0, "term_months": 24}]})
    s.update(kw)
    return s


def exported(spec):
    return fin_model.state_export(fin_model.run_all(spec))


class LoanCover(unittest.TestCase):
    def test_cover_is_reported_for_every_year(self):
        ex = exported(loan_model())
        # year 1 has 11 payments (February to December) = 5500; year 2 has 12 = 6000
        self.assertEqual((ex["debt.service_y1"], ex["debt.service_y2"]), (5500, 6000))
        self.assertEqual((ex["debt.cover_y1"], ex["debt.cover_y2"]), (0.87, 0.8))
        self.assertIn("0.87", fin_model.to_markdown(fin_model.run_all(loan_model())))

    def test_loan_never_covered_is_blocking(self):
        self.assertEqual(results(exported(loan_model()), "C16")[0]["status"], "blocking")

    def test_weak_first_year_is_named(self):
        row = results({"debt.cover_y1": 0.27, "debt.cover_y2": 4.08}, "C16")[0]
        self.assertIn("year 2 4.08", row["detail"])          # every year is shown, not only the weak one
        self.assertEqual(row["status"], "advisory")
        self.assertIn("year 1", row["detail"])
        self.assertIn("0.27", row["detail"])

    def test_one_weak_year_alone_asks_for_a_longer_model(self):
        # a 12-month plan cannot show whether earnings grow into the loan, so it is a question, not a verdict
        row = results({"debt.cover_y1": -0.4}, "C16")[0]
        self.assertEqual(row["status"], "advisory")
        self.assertIn("24 or 36 months", row["fix"])

    def test_covered_every_year_passes(self):
        self.assertEqual(results({"debt.cover_y1": 1.3, "debt.cover_y2": 2}, "C16")[0]["status"], "pass")

    def test_no_loan_is_not_applicable(self):
        self.assertEqual(results(exported(BASE), "C16")[0]["status"], "n/a")


class DownsideCase(unittest.TestCase):
    def test_worst_weaker_scenario_is_exported(self):
        s = loan_model(opening_cash=0, financing=[], scenarios={
            "upside": {"volume_pct": 20}, "slow": {"volume_pct": -20}, "very slow": {"volume_pct": -90}})
        ex = exported(s)
        # 10 units x 6 = 60 less rent 200 = -140 a month for 24 months
        self.assertEqual((ex["downside.name"], ex["downside.cash_low_point"]), ("very slow", -3360))
        self.assertEqual(ex["downside.cash_low_month"], "2028-12")

    def test_upside_alone_is_not_a_downside(self):
        self.assertNotIn("downside.cash_low_point", exported(product() | {"scenarios": {"upside": {"volume_pct": 20}}}))

    def test_cash_below_zero_in_the_downside(self):
        nums = {"cash.low_point": 155119, "downside.cash_low_point": -181779, "downside.cash_low_month": "2028-05"}
        self.assertEqual(results(nums, "C15", audience="bank")[0]["status"], "blocking")
        self.assertEqual(results(nums, "C15", audience="incubator")[0]["status"], "advisory")
        self.assertIn("2028-05", results(nums, "C15", audience="bank")[0]["detail"])

    def test_planned_response_must_be_large_enough(self):
        nums = {"cash.low_point": 155119, "downside.cash_low_point": -181779}
        for response, status in ((100000, "blocking"), (200000, "advisory")):
            got = results({**nums, "downside.response_cash": response}, "C15", audience="bank")[0]["status"]
            self.assertEqual(got, status, response)

    def test_missing_downside(self):
        nums = {"cash.low_point": 155119}
        self.assertEqual(results(nums, "C15", audience="bank")[0]["status"], "blocking")
        self.assertEqual(results(nums, "C15", audience="investor")[0]["status"], "advisory")
        self.assertEqual(results({}, "C15", audience="bank")[0]["status"], "n/a")

    def test_downside_that_stays_positive_passes(self):
        nums = {"cash.low_point": 155119, "downside.cash_low_point": 20000}
        self.assertEqual(results(nums, "C15", audience="bank")[0]["status"], "pass")


class MixedCurrencies(unittest.TestCase):
    def money(self, value, unit):
        return {"value": value, "unit": unit, "label": "Verified"}

    def test_market_in_another_currency_is_not_compared(self):
        nums = {"market.som": self.money(1000000, "USD"), "forecast.revenue_y1": 3000000}
        row = results(nums, "C03", currency="EGP")[0]
        self.assertEqual(row["status"], "blocking")
        self.assertIn("USD", row["detail"])
        self.assertNotIn("above the SOM", row["detail"])

    def test_same_currency_and_plain_units_are_compared(self):
        for unit in ("EGP", "EGP a year", None):
            nums = {"market.som": self.money(4000000, unit), "forecast.revenue_y1": 1000000}
            self.assertEqual(results(nums, "C03", currency="EGP")[0]["status"], "pass", unit)

    def test_ask_in_another_currency(self):
        nums = {"funding.ask": self.money(20000, "USD"), "funding.need": 900000}
        self.assertIn("USD", results(nums, "C07", currency="EGP")[0]["detail"])

    def test_model_built_in_another_currency(self):
        nums = {**exported(BASE), "market.som": self.money(1000000, "USD")}      # the model is in EGP
        row = results(nums, "C03", currency="USD")[0]
        self.assertEqual(row["status"], "blocking")
        self.assertIn("EGP", row["detail"])


class StateAndChecks(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.f = os.path.join(self.dir.name, "plan_state.json")

    def tearDown(self):
        self.dir.cleanup()

    def ps(self, *args):
        return run("plan_state.py", "--file", self.f, *args)

    def checks(self):
        r = run("check_plan.py", "--file", self.f, "--json")
        return {(c["check"], c["status"]) for c in json.loads(r.stdout)}

    def test_lifecycle(self):
        self.assertEqual(self.ps("init", "--name", "Test Co", "--type", "services", "--audience", "bank",
                                 "--currency", "EGP", "--language", "es").returncode, 0)
        self.assertNotEqual(self.ps("init", "--name", "Again").returncode, 0)          # no silent overwrite
        self.assertEqual(self.ps("set", "customer.segments", "--text", "Cafes; offices", "--label", "estimate").returncode, 0)
        self.assertNotEqual(self.ps("set", "customer.nope", "--text", "x").returncode, 0)
        self.assertNotEqual(self.ps("label", "customer.segments", "Maybe").returncode, 0)
        self.ps("set", "customer.segments", "--text", "Cafes; offices; hotels", "--status", "done")
        self.ps("assume", "Cafes reorder weekly", "--validate", "8 weeks of orders")
        self.ps("question", "VAT threshold?", "--for", "accountant")
        self.ps("lesson", "Break-even point")
        self.ps("resolve", "Q1", "--answer", "Not yet required")
        st = rj(self.f)
        sec = st["sections"]["customer.segments"]
        self.assertEqual((sec["label"], sec["status"], len(sec["history"])), ("Estimate", "done", 1))
        self.assertEqual(st["questions"][0]["status"], "closed")
        self.assertEqual(st["lists"]["lessons_taught"], ["Break-even point"])
        self.assertEqual(st["settings"]["language"], "es")
        self.assertIn("Bank or lender", self.ps("map").stdout)
        self.assertIn("State file is valid", self.ps("validate").stdout)
        for flag in ("--plan", "--one-pager", "--deck-outline", "--registers"):
            self.assertEqual(run("render_plan.py", "--file", self.f, flag).returncode, 0)
        self.assertIn("Cafes; offices; hotels", run("render_plan.py", "--file", self.f, "--plan").stdout)

    def test_import_sections(self):
        self.ps("init", "--name", "T")
        good = os.path.join(self.dir.name, "draft.json")
        wj(good, {"customer.problem": {"text": "Cafes run out of bread", "label": "Estimate"},
                  "offer.description": "Fresh loaves delivered daily", "market.size": {"text": ""}})
        self.assertEqual(self.ps("import-sections", good).returncode, 0)
        st = rj(self.f)
        self.assertEqual(st["sections"]["customer.problem"]["status"], "draft")
        self.assertEqual(st["sections"]["customer.problem"]["label"], "Estimate")
        self.assertEqual(st["sections"]["offer.description"]["text"], "Fresh loaves delivered daily")
        self.assertNotIn("market.size", st["sections"])            # empty text is skipped
        bad = os.path.join(self.dir.name, "bad.json")
        wj(bad, {"customer.problem": "new text", "customer.nope": "x"})
        self.assertNotEqual(self.ps("import-sections", bad).returncode, 0)
        self.assertEqual(rj(self.f)["sections"]["customer.problem"]["text"], "Cafes run out of bread")  # nothing saved

    def test_every_section_and_audience_is_consistent(self):
        ids = set(cat.section_index())
        self.assertEqual(len(ids), 63)
        for order in cat.AUDIENCES.values():
            self.assertEqual(sorted(order), sorted(cat.module_ids()))
        self.assertEqual(set(cat.AUDIENCES), set(cat.AUDIENCE_NAMES), set(cat.AUDIENCE_NAMES_AR))
        self.assertEqual(sum(m[3] for m in cat.MODULES), 180)   # minutes: "about 3 hours"

    def test_checks(self):
        self.ps("init", "--name", "T")
        nums = {"offer.a.price": 12000, "offer.a.min_price": 14000, "capacity.hours": 480, "demand.hours": 560,
                "market.som": 900000, "forecast.revenue_y1": 1152000, "cash.low_point": -192000, "cash.buffer": 0,
                "funding.ask": 100000, "funding.need": 192000, "use_of_funds.x": 60000, "use_of_funds.y": 30000,
                "unit.ltv": 500, "unit.cac": 600, "assumption.growth_pct_monthly": 20,
                "model.gross_margin_pct_y1": -5, "team.headcount": 4, "model.headcount_peak": 3,
                "target.2027-06": 100, "forecast.revenue.2027-06": 50}
        for k, v in nums.items():
            self.ps("num", k, str(v), "--label", "Estimate")
        self.ps("action", "Call the bank")
        got = self.checks()
        for c in ("C01", "C02", "C03", "C06", "C07", "C08", "C09", "C11"):
            self.assertIn((c, "blocking"), got, c)
        for c in ("C04", "C05", "C10", "C13"):
            self.assertIn((c, "advisory"), got, c)
        self.assertIn(("C12", "pass"), got)
        fixes = {"offer.a.price": 16000, "demand.hours": 400, "forecast.revenue_y1": 300000, "cash.low_point": 50000,
                 "funding.need": 90000, "funding.ask": 90000, "unit.ltv": 2400, "assumption.growth_pct_monthly": 5,
                 "model.gross_margin_pct_y1": 40, "model.headcount_peak": 4, "target.2027-06": 52}
        for k, v in fixes.items():
            self.ps("num", k, str(v), "--label", "Estimate")
        got = self.checks()
        for c in ("C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09", "C10", "C11"):
            self.assertIn((c, "pass"), got, c)

    def import_model(self, spec):
        p = os.path.join(self.dir.name, "numbers.json")
        wj(p, exported(spec))
        return self.ps("import-numbers", p).stdout

    def number(self, key):
        return rj(self.f)["numbers"].get(key)

    def test_import_keeps_the_founders_proof(self):
        self.ps("init", "--name", "T")
        self.ps("num", "offer.packs.price", "10", "--label", "Verified", "--source", "invoices", "--unit", "EGP")
        self.import_model(BASE)                                               # the model uses the same price
        n = self.number("offer.packs.price")
        self.assertEqual((n["value"], n["label"], n["source"], n["unit"]), (10, "Verified", "invoices", "EGP"))
        self.assertEqual(self.number("offer.packs.unit_cost")["label"], "Estimate")

    def test_import_says_when_the_model_disagrees_with_a_saved_number(self):
        self.ps("init", "--name", "T")
        self.ps("num", "offer.packs.price", "12", "--label", "Verified")
        out = self.import_model(BASE)
        n = self.number("offer.packs.price")
        self.assertEqual((n["value"], n["label"]), (10, "Estimate"))          # 10 is not what was verified
        self.assertIn("offer.packs.price", out)
        self.assertIn("12", out)

    def test_import_clears_numbers_of_the_previous_model(self):
        self.ps("init", "--name", "T")
        self.ps("num", "funding.ask", "5000")
        self.ps("num", "offer.repairs.price", "90", "--label", "Verified")    # not part of any model
        self.import_model(product(name="Old name") | {"months": 24})
        self.import_model(product(name="New name"))
        nums = rj(self.f)["numbers"]
        self.assertNotIn("offer.old_name.price", nums)
        self.assertNotIn("forecast.revenue.2028-06", nums)
        self.assertIn("offer.new_name.price", nums)
        self.assertEqual((nums["funding.ask"]["value"], nums["offer.repairs.price"]["value"]), (5000, 90))

    def test_importing_a_few_numbers_leaves_the_model_alone(self):
        self.ps("init", "--name", "T")
        self.import_model(BASE)
        p = os.path.join(self.dir.name, "few.json")
        wj(p, {"funding.ask": 5000})
        self.ps("import-numbers", p)
        self.assertIsNotNone(self.number("cash.low_point"))

    def test_unset_removes_numbers_and_reports_a_miss(self):
        self.ps("init", "--name", "T")
        for k in ("offer.old.price", "offer.old.unit_cost", "offer.older.price", "market.som"):
            self.ps("num", k, "5")
        self.assertEqual(self.ps("unset", "market.som", "offer.old.*").returncode, 0)
        self.assertEqual(list(rj(self.f)["numbers"]), ["offer.older.price"])
        self.assertNotEqual(self.ps("unset", "market.sam").returncode, 0)

    def test_clear_number_formats_are_read(self):
        self.ps("init", "--name", "T")
        for text, value in (("1200", 1200), ("1,200", 1200), ("1,234,567.5", 1234567.5), ("0.125", 0.125), ("17.5", 17.5),
                            ("-181779", -181779), ("١٢٠٠", 1200), ("١٬٢٠٠", 1200), ("١٧٫٥", 17.5), ("2028-05", "2028-05")):
            r = self.ps("num", "k", "--", text)
            self.assertEqual((r.returncode, self.number("k")["value"]), (0, value), text)

    def test_unclear_number_formats_are_refused(self):
        self.ps("init", "--name", "T")
        for text in ("1.200,50", "12,5", "1.200", "1 200", "1.200.000", "12,34,567", "nan"):
            r = self.ps("num", "k", "--", text)
            self.assertNotEqual(r.returncode, 0, text)
            self.assertIn("digits", r.stderr)
        self.assertIsNone(self.number("k"))

    def test_a_number_with_words_is_flagged(self):
        self.ps("init", "--name", "T")
        self.assertIn("saved as text", self.ps("num", "k", "100 EGP").stdout)
        self.assertNotIn("saved as text", self.ps("num", "k", "2028-05").stdout)

    def test_skipped_sections_do_not_hold_back_progress(self):
        self.ps("init", "--name", "T", "--audience", "bank")
        done = os.path.join(self.dir.name, "done.json")
        skip = ("strategy.impact", "strategy.vision_mission", "risks.register")
        wj(done, {s: {"text": "x", "status": "done"} for s in cat.section_index() if s not in skip})
        self.ps("status", "strategy.impact", "skipped")
        self.assertIn("not started (~10 min), 1 skipped", self.ps("map").stdout)
        self.ps("import-sections", done)
        self.ps("status", "strategy.vision_mission", "skipped")
        self.ps("status", "risks.register", "later")
        self.assertIn("plan 98% complete", self.ps("map").stdout)             # 60 of 61: a parked section still counts
        self.ps("status", "risks.register", "skipped")
        out = self.ps("map").stdout
        self.assertIn("plan 100% complete", out)
        self.assertIn("| Risks | `##########` 100% | skipped |", out)
        self.assertIn("2 skipped", out)

    def test_paste_pack(self):
        self.ps("init", "--name", "T")
        self.ps("set", "financials.forecast", "--text", "Year 1 revenue 1,826,143 EGP")
        form = os.path.join(self.dir.name, "form.json")
        wj(form, {"form": "Demo", "number_format": "digits only", "fields": [
            {"id": "a", "label": "Revenue", "limit_chars": 10, "maps_to": ["financials.forecast"]},
            {"id": "b", "label": "Total", "calculated_by_portal": True, "maps_to": []}]})
        out = run("render_plan.py", "--file", self.f, "--paste-pack", form).stdout
        self.assertIn("1826143", out)
        self.assertIn("OVER LIMIT", out)
        self.assertNotIn("## Total", out)


class MarketAndScore(unittest.TestCase):
    def test_market_size(self):
        sp = {"currency": "MAD", "year": 2027,
              "top_down": {"start": {"label": "Households", "value": 600000, "source": "census"},
                           "tam_filters": [{"label": "pay for laundry", "pct": 20, "source": "survey"}],
                           "sam_filters": [{"label": "in zone", "pct": 25}],
                           "annual_value_per_customer": {"value": 1800, "source": "survey"}},
              "bottom_up": {"reachable_customers": {"value": 6000, "source": "vans"},
                            "conversion_pct": {"value": 5, "source": "pilot"},
                            "annual_value_per_customer": {"value": 1800, "source": "survey"}},
              "year1_forecast_revenue": 410000}
        o = market_size.run(sp)
        self.assertEqual((o["tam"], o["sam"], o["som"]), (216000000, 54000000, 540000))
        self.assertEqual(o["c03"][0], "advisory")
        self.assertEqual(o["missing_sources"], ["in zone"])
        sp["bottom_up"]["capacity_cap"] = {"value": 300000, "source": "capacity"}
        self.assertEqual(market_size.run(sp)["c03"][0], "blocking")

    def test_score_and_verdicts(self):
        for row in score_plan.WEIGHTS.values():
            self.assertEqual(sum(row), 100)
        full = {d: 5 for d in score_plan.DIMENSIONS[:-1]}
        self.assertEqual(score_plan.run({"audience": "bank", "ratings": full})["verdict"], "Ready")
        r = score_plan.run({"audience": "bank", "ratings": full, "findings": [{"severity": "blocking"}]})
        self.assertEqual((r["score"], r["verdict"]), (100, "Needs work"))
        r = score_plan.run({"audience": "bank", "ratings": full, "findings": [{"severity": "blocking", "quick_fix": True}]})
        self.assertEqual(r["verdict"], "Nearly ready")
        bank = dict(zip(score_plan.DIMENSIONS, [3, 3, 2, 3, 4, 3, 4, 3, 2, 2]))
        self.assertEqual(score_plan.run({"audience": "bank", "ratings": bank})["score"], 57)
        low = {d: 1 for d in score_plan.DIMENSIONS[:-1]}
        self.assertEqual(score_plan.run({"audience": "investor", "ratings": low})["verdict"], "Not ready")
        with self.assertRaises(ValueError):
            score_plan.run({"audience": "bank", "ratings": {"market": 9}})


    def test_partly_scored_review_gets_no_verdict(self):
        r = score_plan.run({"audience": "bank", "ratings": {"market": 5}})
        self.assertEqual((r["verdict"], r["rated_weight"]), ("Not enough rated", 6))
        most = {d: 5 for d in score_plan.DIMENSIONS[:-1] if d != "operations_team"}      # 86 of 100
        self.assertEqual(score_plan.run({"audience": "bank", "ratings": most})["verdict"], "Ready")
        no_money = {d: 5 for d in score_plan.DIMENSIONS[:-1] if d != "financials"}       # 74 of 100
        self.assertEqual(score_plan.run({"audience": "bank", "ratings": no_money})["verdict"], "Not enough rated")


WORK = os.path.join(HERE, "..", "..", "work")            # only in the private source repository


@unittest.skipUnless(os.path.isfile(os.path.join(WORK, "nour_v3.json")) and os.path.isdir(os.path.join(HERE, "..", "plugin")), "the worked case's model files are kept in the source repository only")
class WorkedCase(unittest.TestCase):
    """The published example must match its model, and must be a plan we would stand behind."""

    def setUp(self):
        self.first, self.final = (fin_model.run_all(rj(os.path.join(WORK, f))) for f in ("nour.json", "nour_v3.json"))

    def published(self, *path):
        with open(os.path.join(HERE, "..", "plugin", "skills", *path), encoding="utf-8") as fh:
            return fh.read().replace("\u2212", "-")

    def test_everyone_is_paid_the_legal_minimum(self):
        for f in ("nour.json", "nour_v2.json", "nour_v3.json"):
            for person in rj(os.path.join(WORK, f))["team"]:
                self.assertGreaterEqual(person["monthly_salary"], 8500, (f, person["role"]))   # Egypt, January 2027

    def test_published_figures_come_from_the_model(self):
        text = self.published("business-plan-coach", "references", "worked-case.md")
        s, down = self.final["summary"], self.final["scenarios"][self.final["downside"]]
        figures = [s["cash_low_point"], s["funding_need_without_financing"], down["summary"]["cash_low_point"],
                   down["years"][0]["revenue"], self.first["summary"]["cash_low_point"], self.first["summary"]["funding_need"]]
        for y in self.final["years"]:
            figures += [y["revenue"], y["ebitda"], y["net_profit"], y["cash_end"], y["debt_service"]]
            self.assertIn(f"{y['debt_cover']:.2f}", text)
        for x in figures:
            self.assertRegex(text, rf"(?<!\d){round(x)}(?!\d)")
        guide = self.published("business-plan-financials", "references", "modelling-guide.md")
        for x in (s["cash_low_point"], down["summary"]["cash_low_point"]):
            self.assertIn(str(round(x)), guide)

    def test_final_case_has_no_blocking_check_for_a_bank(self):
        nums = {**fin_model.state_export(self.final), "market.som": 5227200, "funding.ask": 650000,
                "use_of_funds.oven": 250000, "use_of_funds.machine": 120000, "use_of_funds.working_capital": 280000,
                "downside.response_cash": 200000}
        st = plan_state.new_state()
        st["settings"].update(audience="bank", currency="EGP")
        st["numbers"] = {k: {"value": v, "label": "Estimate"} for k, v in nums.items()}
        got = {x["check"]: x["status"] for x in check_plan.checks(st)}
        self.assertNotIn("blocking", got.values(), got)
        self.assertEqual((got["C15"], got["C16"]), ("advisory", "advisory"))     # both are shown, not hidden


INSTALLER = os.path.abspath(os.path.join(HERE, "..", "install.py"))
SKILL_NAMES = ["business-plan-coach", "business-plan-financials", "business-plan-market-research",
               "business-plan-review"]


@unittest.skipUnless(os.path.isfile(INSTALLER) and os.path.isdir(SKILLS), "install.py sits beside a built tree only")
class Installer(unittest.TestCase):
    def run_installer(self, *args, home=None):
        env = dict(os.environ)
        if home:
            env.update(HOME=home, USERPROFILE=home)
        return subprocess.run([sys.executable, INSTALLER, *args], capture_output=True, text=True, env=env)

    def test_install_update_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "skills")
            r = self.run_installer("--dest", dest, "--dry-run")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertFalse(os.path.exists(dest))  # a dry run changes nothing
            r = self.run_installer("--dest", dest)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(sorted(os.listdir(dest)), SKILL_NAMES)
            for n in SKILL_NAMES:
                self.assertTrue(os.path.isfile(os.path.join(dest, n, "SKILL.md")))
                self.assertTrue(os.path.isfile(os.path.join(dest, n, "scripts", "plan_state.py")))
                self.assertFalse(os.path.exists(os.path.join(dest, n, "evals")))  # test cases are not installed
            self.assertIn("Calculators: OK", r.stdout)
            r = self.run_installer("--dest", dest)  # running it again updates in place
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.count("replaces"), 4)
            r = self.run_installer("--dest", dest, "--uninstall")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(os.listdir(dest), [])

    def test_never_touches_a_folder_that_is_not_ours(self):
        with tempfile.TemporaryDirectory() as tmp:
            other = os.path.join(tmp, "business-plan-coach")
            os.makedirs(other)
            note = os.path.join(other, "notes.txt")
            with open(note, "w") as fh:
                fh.write("mine")
            r = self.run_installer("--dest", tmp)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(os.listdir(tmp), ["business-plan-coach"])  # nothing was copied at all
            self.assertTrue(os.path.isfile(note))
            r = self.run_installer("--dest", tmp, "--uninstall")
            self.assertEqual(r.returncode, 0)
            self.assertTrue(os.path.isfile(note))

    def test_each_agent_gets_its_documented_folder(self):
        user = {"claude-code": ".claude/skills", "codex": ".agents/skills", "opencode": ".config/opencode/skills",
                "antigravity": ".gemini/config/skills", "hermes": ".hermes/skills", "agents": ".agents/skills"}
        project = {"claude-code": ".claude/skills", "codex": ".agents/skills", "opencode": ".opencode/skills",
                   "antigravity": ".agents/skills", "hermes": ".hermes/skills", "agents": ".agents/skills"}
        for agent in user:
            with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as proj:
                r = self.run_installer("--agent", agent, home=home)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                folder = os.path.join(home, *user[agent].split("/"))
                self.assertEqual(sorted(os.listdir(folder)), SKILL_NAMES, agent)
                r = self.run_installer("--agent", agent, "--project", proj, home=home)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                folder = os.path.join(proj, *project[agent].split("/"))
                self.assertEqual(sorted(os.listdir(folder)), SKILL_NAMES, agent)


if __name__ == "__main__":
    unittest.main(verbosity=1)
