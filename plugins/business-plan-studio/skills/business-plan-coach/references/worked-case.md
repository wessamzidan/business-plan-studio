# Worked case: Nour Bites (fictional), from first answer to bank-ready plan

A complete fictional example that shows how a plan improves through coaching. Use it when a founder asks "what does a good plan look like?", or quote one section as an example. All names and numbers are invented; the financial figures were produced with `scripts/fin_model.py` and the calculators, so they agree with each other.

## Contents
- The business and the reader
- How the coaching went (four moments)
- Key sections as finally written
- The financial plan: version 1 versus final
- Checks and how they were resolved
- What this case teaches

## The business and the reader

Nour Bites (fictional) bakes healthy packed snacks (date bars, oat bites) in Cairo and sells them to independent cafés and through an online shop. Business type: manufacturing with an ecommerce-d2c line (hybrid). Stage: building, with a pilot. Reader: a bank, for an equipment and working-capital loan. Currency: EGP. Founders: two, full-time.

## How the coaching went (four moments)

1. **Customer.** The founder first wrote "our customers are health-conscious people". The coach asked who pays first and how they buy. After two follow-ups the priority segment became "independent cafés in Maadi, Zamalek and New Cairo with 20–60 seats that already sell packaged snacks", backed by 12 café owners who signed letters of intent to stock the bars for three months [Verified: signed letters].
2. **Pricing.** The founder planned to match a competitor at 20 EGP a pack. The coach ran `bizcalc.py unit-margin` (unit cost 9 EGP) and a shelf check: cafés resell at about 35 EGP, so a 22 EGP wholesale price leaves the café a fair margin and gives Nour Bites 13 EGP per pack (59.1%). The price moved to 22 EGP [Planned], with the cost build-up labelled Estimate.
3. **Numbers check.** Version 1 of the model (below) showed cash falling to −509472 EGP even after the 300000 EGP loan the founder planned: checks C06 and C07 were blocking. The coach showed three levers; the founder chose to start with two bakers, delay the packaging machine to October, ask for a larger loan with a year of grace, and add family equity.
4. **Downside.** A bank asks "what if sales are slower?". The downside case (20% less volume, slower growth, 5% higher costs) runs out of cash in 2028, so check C15 was blocking for a bank. The founder planned a 200000 EGP overdraft line and wrote triggers into the risk register instead of hiding the case.

## Key sections as finally written

**offer.value_proposition:** "For independent cafés in Cairo whose customers ask for healthier snacks, Nour Bites supplies packed date bars and oat bites delivered twice a week, with no added sugar and a 45-day shelf life, unlike imported bars that cost cafés twice as much. 12 cafés signed letters of intent after a two-week tasting [Verified]."

**market.size (method summary):** "Cafés we can reach with one van: about 400 in three districts [To confirm: maps count, March 2027]. 15% conversion from our pilot visits gives 60 cafés, each buying about 330 packs a month (the average in our two-week tasting, about 13 a day): 60 × 330 × 22 × 12 = 5227200 EGP a year (SOM, cafés only) [Estimate]. The 12 signed cafés alone account for about 4000 packs a month."

**model.unit_economics:** "Café pack: price 22, unit cost 9, contribution 13 EGP (59.1%). Online bundle: price 45, unit cost 14, delivery and payment fees 15% (6.75), contribution 24.25 EGP (53.9%) [Estimate: recipe costing and courier quote]."

**financials.break_even:** "Monthly fixed costs including founder pay and employer charges are about 87681 EGP at launch, so we break even at about 6745 café packs a month (about 259 a day over 26 days) [Estimate]. The model reaches EBITDA break-even in September 2027."

**risks.register (top line):** "Café orders 20% below plan for two months (likelihood 2, impact 3) → trigger: delay the third baker and halve online marketing; draw no new debt."

## The financial plan: version 1 versus final

| | Version 1 (first draft) | Final plan |
|---|---|---|
| Café packs, first month | 3000 (a guess) | 4000 (12 signed cafés × about 330 packs) |
| Bakers at launch | 3 | 2, third from July 2027 |
| Founder pay, year 1 | 10000 each | 8500 each, rising 20% in year 2 |
| Packaging machine | June 2027 | October 2027 |
| Money in | loan 300000 | loan 400000 + family equity 250000 |
| Cash low point | −509472 (February 2028) | 157712 (November 2027) |
| Months below zero | 21 | 0 |
| Funding need after that money (buffer 150000) | 659472 | 0 |

Bakers and the driver earn 8500 EGP a month: Egypt's private-sector minimum wage from January 2027 (as of December 2026; check the current figure).

Final plan results (base case, EGP):

| Period | Revenue | Gross margin | EBITDA | Net profit | Cash at end |
|---|---|---|---|---|---|
| Year 1 (2027) | 1826143 | 60.9% | −51677 | −192320 | 162344 |
| Year 2 (2028) | 3525443 | 65.2% | 870042 | 695540 | 771011 |

Loan: 400000 EGP at 22% over 48 months with 12 months' grace: interest-only 7333 a month, then 15276 a month; total interest 237943 EGP (`bizcalc.py loan`).

| Loan cover | EBITDA | Loan payments | Cover |
|---|---|---|---|
| Year 1 (2027) | −51677 | 80667 | −0.64 |
| Year 2 (2028) | 870042 | 175371 | 4.96 |

In year 1 the business does not earn its loan payments. The plan says so in one line: "The 80667 EGP of interest in 2027 is paid from the owners' equity and opening cash, not from sales; from 2028 earnings cover the loan about five times."

Downside case: year-1 revenue 1378159 EGP; cash low point −184248 in May 2028. The founders will open a 200000 EGP overdraft line before launch [Planned], which keeps cash just above zero; the triggers above come on top. Until the bank confirms the line, this stays the plan's weakest point.

## Checks and how they were resolved

| Check | Version 1 | Final | What changed |
|---|---|---|---|
| C01 price vs cost | pass | pass | — |
| C03 SOM vs year-1 revenue | — | pass: café revenue in year 1 (1484555) is 28% of the café SOM (5227200) | SOM rebuilt bottom-up from reachable cafés and tasting volumes |
| C06 cash floor | blocking | pass | phasing, smaller team at launch, more funding |
| C07 ask vs need | blocking | pass | the 650000 asked covers the 574317 the model needs before any financing (cash low point plus the 150000 buffer) |
| C08 use of funds | — | pass | oven and mixer 250000, packaging machine 120000, working capital and buffer 280000 = 650000 = loan + equity |
| C12 labels | advisory | pass | every number labelled |
| C15 downside case | blocking | advisory: covered by a planned overdraft | the response is saved as `downside.response_cash` 200000; it becomes safe only when the bank confirms it |
| C16 loan cover | advisory | advisory: −0.64 in year 1 | a year of grace; the weak year is stated, with the cash that pays for it |

## What this case teaches

1. A specific, evidenced customer (signed letters) changes the numbers, not just the words.
2. Price is set from cost and the reseller's margin, then checked against the shelf.
3. The funding ask comes from the cash low point plus a buffer, never from a round number.
4. Profit and cash are different: break-even is in September, but the cash low point is in November because of the machine bought in October and 30-day café payments.
5. A downside case with triggers builds a bank's trust more than an optimistic single case.
6. A weak year is shown, not hidden: a bank will work out year-1 loan cover itself, and trusts a plan that names it first.
