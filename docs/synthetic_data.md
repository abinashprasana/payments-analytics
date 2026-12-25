# How the synthetic data was made realistic

The old generator drew every value from a flat random range, and it showed: an audit found patterns no real ledger has. The new one was rebuilt in steps. It follows how card payments behave, it applies each incident as an event to the merchants its cause reaches instead of planting a batch of one category on one day, and it gives every day enough payments and an everyday mix of exceptions. That last step matters for the investigation: each close now has enough payments for every category to be read, and shows every kind of exception, not only the one the incident caused.

| What the audit counted | Old version | New version |
|---|---|---|
| Transactions per year | 0.3% / 6% / 94% over 2022 to 2024 | 43% / 57% over 2023 and 2024 |
| Share of all transactions in December 2024 | 36% | 6.9% |
| Purchase first digits against Benford's law (mean absolute deviation) | digits 1 to 4 at about 22% each, 5 to 9 at about 2%: fails | 0.0015 to 0.0021 in every currency: close conformity |
| Share of purchases by category | set by chance | Food & Beverage 20%, Entertainment 15%, Retail 15%, and about 10% each for Travel, Services, Electronics, Healthcare and Utilities |
| Median purchase by category | about 2,490 in every category | 17 (Entertainment) up to 107 (Electronics) |
| Share of purchases at the top tenth of merchants | 12% | 64% |
| Refunds with no earlier purchase behind them | 3,891 of 3,919 | 0 of 22,500: every refund links to the purchase it reverses |
| Settlements dated on a weekend, when banks don't pay out | 16,589 | 0: on-time settlements run on business days (only a delayed payout can land later) |
| Settlements stamped with the payment's own time instead of a batch time | 61,124 of 61,124 | 0: every settlement lands in the processor's 02:00 nightly batch |
| Fraud flags | the 2,500 largest transfers | five review rules, each 10% to 35% of flags; 3.0% of low-risk merchant payments, 12.0% of high-risk |
| Transactions dated before the account opened or after it closed | 4,238 | 0: all 600,000 happen while their account is open |
| Payments on the walkthrough's EUR close | 96 | 326 |
| Exception reasons present on the fee close | 2 of 6 | 6 of 6, on every scenario close |
| Categories with an exception on the fee close | 1 (48 of 48 in one category) | 8 of 8, from 2 (Food & Beverage) to 17 (Retail) |

Where the new column shows 0, the check counts a flaw a real ledger doesn't have, so 0 means the flaw is gone.

Version 6 then went through every categorical field and filled the gaps version 5 had left:

| Field | Version 5 | Version 6 |
|---|---|---|
| Review-flag reasons in use | 2 of 5, one holding 99.7% of flags | 5 of 5: card-not-present 35%, amount 25%, velocity 15%, country 15%, billing 10% |
| Review flags on transfers | 78% | 8.8% |
| Month, currency, category and exception reason combinations with no payment | 206 of 4,608 | 0 of 4,608 |
| Smallest merchant category, share of purchases | 7.9% | 9.8% |
| Merchant country and category pairs with no purchases | 1 (Italy, Travel) | 0 |
| Merchants at medium / high risk | 12% / 3.4% | 16% / 5% |
| Merchant accounts | 1.3% | 3.9% |
| Contract deadlines other than 3 days | 3.5% | 21% (4 and 5 days) |
| Contract fee | by risk tier only | by category, plus a risk uplift |
| Exceptions that break a second rule | 0.2% | 3.5% |
| Refunds settled late | 0 | 3% |

Some combinations stay empty because they can't happen: a transfer has no merchant and no card, and a merchant account makes no purchases.

How the new version gets there:

- Purchases pick a category first, then a merchant in that category by popularity. The order of the categories and their ticket sizes follow the [UK Finance card expenditure statistics](https://www.ukfinance.org.uk/system/files/2025-11/Card%20Expenditure%20Statistics%20Dashboard%20-%202025%20Q3.pdf), where food and drink is about 38% of card transactions and entertainment, which includes restaurants and pubs, about 22%. The shares describe one acquirer's merchant book rather than national spend, with a floor of about 10% so the smaller categories still show up on a single day's close.
- Amounts are lognormal per category, scaled by customer segment, with some prices snapped to .99 and .00. That spread is what makes first digits follow Benford's law.
- Volume follows each account's own activity rate, hour of day, weekday and a November and December peak. Merchant popularity follows a Pareto curve, and a customer's country decides their currency.
- Incidents are clustered anomalies with a cause. Each merchant has a settlement partner, an acquirer and a place in or out of a repricing campaign, drawn once with category weights. An incident hits whatever those merchants sold in its window, so it spreads the way its cause does. This follows how [AMLworld](https://arxiv.org/abs/2306.16424) embeds laundering patterns in a full synthetic economy, and the clustered-anomaly type in [ADBench](https://arxiv.org/abs/2206.09426).
- Every refund points to an earlier completed purchase from the same account and merchant through `parent_transaction_id`, and settles as a negative amount with no fee.
- Settlements land in a 02:00 batch on business days, inside each merchant's deadline. A payment made just before Christmas or New Year can still miss a calendar-day deadline.
- Ordinary days break too. Each completed purchase can get one everyday exception with a cause: a settlement held for a risk review (late, about 3%), a scheme or cross-border fee passed through (fee mismatch, 1.5%), a partial capture or tip adjustment (amount mismatch, 1.4%), a payout routed to the merchant's other-currency account (currency mismatch, 1.1%), a compliance hold not yet released (missing, 0.8%) and a chargeback (disputed, 0.7%). Timing, fee deductions, partial settlements and currency conversion are the usual sources of reconciliation breaks ([Optimus](https://optimus.tech/knowledge-base/payment-reconciliation), [ReconcileOS](https://reconcileos.com/blog/when-settlement-doesnt-match-practical-troubleshooting-guide)). Chargebacks are weighted by category, from restaurants at about 0.12% to travel at about 0.9% ([Chargeback.io, citing Sift](https://www.chargeback.io/blog/chargeback-statistics)). Each reason leans toward the payments where it really happens: cross-border merchants for fee and currency errors, riskier merchants for holds.
- These rates are set a little above a well-automated operation's, so that a single day shows every reason. Over the whole snapshot 9.0% of eligible payments carry an exception, incident spill-over included. A shop with good tooling would expect nearer 1 to 3%.
- Everyday exceptions are drawn per currency close by systematic sampling: each close gets its expected count of each reason, rounded up or down at random, then the payments are picked by weight. Independent coin flips left many small closes with none of a rare reason, which isn't how a steady queue looks from one day to the next.
- A rare reason in a small category can miss a month by chance. The generator then moves one exception of that reason, within the same close, to the empty category, so no daily or monthly rate changes. Filling chance zeros while leaving impossible ones alone is the usual practice in [synthetic tabular data](https://search.r-project.org/CRAN/refmans/synthpop/html/syn.ipf.html).
- Review flags come from five rules, each with its own share. Card-not-present leads because UK Finance counted 3.20 million remote purchase cases in 2025, against 449,000 lost or stolen cards and 103,000 card ID thefts ([Fraud Report 2026](https://www.ukfinance.org.uk/system/files/2026-06/UK%20Finance%20Fraud%20Report%202026.pdf)). No source publishes a split by alert rule, so the exact shares are an assumption. Velocity flags come from 1,100 short bursts of small payments, the way stolen cards are tested.
- Contract fees run from 1.2% to 1.9% for low-risk merchants, near the 1.5% to 2% the Reserve Bank of Australia found most small merchants pay ([2024 review](https://rba.gov.au/payments-and-infrastructure/review-of-retail-payments-regulation/2024/pdf/merchant-card-payment-costs-and-surcharging-oct-2024.pdf)).
- Closed and suspended accounts stop transacting, and failure rates rise with amount and merchant risk.

`python data/generate_data.py` prints these measurements on every run, including how each scenario close spreads across categories, and refuses to write a snapshot that misses its targets. The choices also draw on the [PaySim](https://www.msc-les.org/proceedings/emss/2016/EMSS2016_249.pdf) mobile money simulator, the [Sparkov](https://github.com/namebrandon/Sparkov_Data_Generation) card transaction generator, IBM's [synthetic credit card transactions](https://arxiv.org/abs/1910.03033), [Stripe's payout timing](https://support.stripe.com/questions/understanding-daily-automatic-and-manual-payout-schedules), published [card network dispute thresholds](https://solidgate.com/blog/monitoring-programs/), and Nigrini's mean absolute deviation bands for Benford conformity.
