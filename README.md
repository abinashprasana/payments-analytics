<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/public/brand/settlement-gap-mark-animated.svg">
  <img src="site/public/brand/settlement-gap-mark-animated-light.svg" alt="The Settlement Gap logo" width="112">
</picture>

# The Settlement Gap

*Why do completed payments still fail to match the money that arrives? One SQL investigation, a live workbench, and a Claude connection, all reading from the same rules.*

<br/>

[![Walkthrough](https://img.shields.io/badge/Read-The%20walkthrough-14161D?style=for-the-badge&logo=githubpages&logoColor=white)](https://abinashprasana.github.io/payments-analytics/)
[![Workbench](https://img.shields.io/badge/Open-The%20workbench-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://abinashprasana-payments-analytics-dashboardapp-mrsz1m.streamlit.app/?view=close&scenario=stale_electronics_eur_fee)
[![Ask Claude](https://img.shields.io/badge/Ask-Claude%20via%20MCP-D97757?style=for-the-badge&logo=claude&logoColor=white)](#-ask-claude-mcp)

[![CI](https://img.shields.io/github/actions/workflow/status/abinashprasana/payments-analytics/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/abinashprasana/payments-analytics/actions/workflows/ci.yml)
[![Pages](https://img.shields.io/github/actions/workflow/status/abinashprasana/payments-analytics/pages.yml?branch=main&style=for-the-badge&logo=github&logoColor=white&label=Pages)](https://github.com/abinashprasana/payments-analytics/actions/workflows/pages.yml)
[![Last commit](https://img.shields.io/github/last-commit/abinashprasana/payments-analytics?style=for-the-badge&logo=git&logoColor=white&label=Updated)](https://github.com/abinashprasana/payments-analytics/commits/main)

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![DuckDB](https://img.shields.io/badge/DuckDB-1.4-FFF000?style=for-the-badge&logo=duckdb&logoColor=black)](https://duckdb.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://postgresql.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.67-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![Playwright](https://img.shields.io/badge/Tested%20with-Playwright-2EAD33?style=for-the-badge)](https://playwright.dev)

<br/>

<a href="https://abinashprasana.github.io/payments-analytics/"><img src="docs/images/walkthrough.webp" alt="The walkthrough opening: two halves of a wooden tally stick close, and the fee cuts turn red because they don't line up" width="860"></a>

*The workbench runs on a free tier and sleeps when nobody uses it. Press the wake button and give it a minute.*

</div>

---

## 🧾 What this is

- 💸 **The problem:** a purchase marked complete can still fail the daily close, because the settlement money is late, missing, or carries the wrong fee.
- 🎯 **Who it's for:** the settlement analyst who has to sign off that close.
- 👀 **What status reports miss:** they stop at "the customer paid." Reconciliation compares two things, what the merchant's contract says should arrive and what actually did.
- 🔎 **What I found:** on 12 Nov 2024, 319 of 326 EUR payments had the right amount and currency, so the day looked fine. But 62 had broken a rule, and 45 of those had the wrong fee. Most belonged to merchants whose new rate never reached the processor's fee table. The day after the table was fixed, the share of payments with a problem fell from 17.8% to 8.3%.
- 🏗️ **What I built:** one SQL model chain, a generator for realistic data, the walkthrough, the workbench, an MCP server for Claude, and a test of how well a model uses it.

SQL is the source of truth. Every rule is defined once in [`sql/models`](sql/models) and gives the same result on DuckDB, which the live apps use, and PostgreSQL, which CI checks on every push. The apps only show rows that SQL already worked out.

> All of the data is generated. No real payment, merchant or incident is in it.

---

## 📊 Dataset snapshot

| Metric | Value |
|---|---:|
| Customers | 30,000 |
| Accounts | 36,000 |
| Merchants | 2,500, across 8 categories |
| Transactions | 600,000 |
| Eligible purchases (completed, with a merchant) | 449,907 |
| Settlement records | 468,723 |
| Currencies | EUR, GBP, AUD, CAD, never added together |
| Transaction dates | 1 Jan 2023 to 31 Dec 2024 |
| Dataset version | `settlement-gap-v6.0.0`, from a fixed seed |

Four days are scripted in [`data/scenarios.json`](data/scenarios.json). Each bad day has a cause, and it hits whichever merchants that cause reaches.

| Day | What happened | Payments | Broke a rule |
|---|---|---:|---:|
| 17 Sep 2024, EUR | An ordinary day | 255 | 20 |
| 10 Oct 2024, GBP | A settlement partner stops for three days, so payments arrive late | 199 | 45 |
| 12 Nov 2024, EUR | Merchants on a new contract are still charged the old fee | 326 | 62 |
| 3 Dec 2024, CAD | One acquirer's settlement file never arrives | 232 | 56 |

Amounts, categories, timing and error rates follow published card payment statistics. [How the data was made realistic](docs/synthetic_data.md) lists the sources, the checks and what is still an assumption.

---

## 🗺️ What runs where

| Surface | What it does | Runs on |
|---|---|---|
| 📖 [Walkthrough](https://abinashprasana.github.io/payments-analytics/) | Tells the investigation, with the SQL behind every number | GitHub Pages, with a [copy on Vercel](https://payments-analytics-kappa.vercel.app/) |
| 🧭 [Workbench](https://abinashprasana-payments-analytics-dashboardapp-mrsz1m.streamlit.app/) | Lets you triage any of the four days and trace a payment | Streamlit Community Cloud, in-memory DuckDB |
| 🤖 Ask Claude (MCP) | Answers plain-English questions through the same queries | Render's free plan, or your own machine |
| ✅ Engine check | Proves DuckDB and PostgreSQL agree | GitHub Actions, on every push |

The GitHub Pages site and the workbench both show their dataset version and build, so you can see they come from the same release.

---

## 🔍 The reconciliation rule, and what it flags

A payment matches when a settlement exists, the currency is the same, and `ABS(gross - settled_amount - processing_fee) <= 0.01`. Six separate rules look for problems: missing, currency mismatch, amount mismatch, fee mismatch, late and disputed. A payment can break several, and it keeps every flag. The order only decides where it sits in the queue.

```text
typed staging models
  -> int_expected_settlements        (what should arrive, and when)
  -> int_settlement_reconciliation   (compared with what did, every flag)
     |-> mart_daily_close            (each day, one currency at a time)
     |-> mart_exception_queue        (payments to work through, in order)
     |-> mart_merchant_health        (is one merchant to blame?)
     |-> mart_payment_trace          (everything about one payment)
     `-> mart_category_health        (is one category to blame?)
```

The exact definitions are in [`docs/metric_catalog.md`](docs/metric_catalog.md), and the tests hold the code to them. Every read goes through [`AnalyticsEngine.query`](scripts/analytics_engine.py), which only accepts registered queries. Nothing public can run its own SQL.

---

## 📖 The walkthrough

The design borrows the **split tally stick**. For centuries the English Exchequer cut a payment into a stick, split it, and later fitted the halves together to prove they agreed. Here the upper half is what the contract expects, the lower half is what was recorded, and the cuts are the digits of the amounts.

<img src="docs/images/investigation.webp" alt="All 326 payments from one day as counters, sorted by what went wrong. Fee mismatch is the largest pile, with 45" width="860">

| Chapter | What it shows |
|---|---|
| **Answer** | Two halves that almost match, then the question and the short answer |
| **Contract** | Seven payments to fit together by drag, button or keyboard, and the four numbers to check every day |
| **Data** | Which tables make each half, and the four scripted days |
| **Investigation** | All 326 payments as counters that turn over and regroup as you read, ending with one payment traced |
| **Proof** | The finding, the fix, the day it landed, the SQL chain and 12 of 12 quality checks |
| **Use it** | The workbench, the Claude connection, and how a model does with and without these queries |

Every number comes from the SQL output. It works by keyboard and touch, and shows a still version if motion or scripts are off. In local mobile Lighthouse runs it scores 93 to 99 for performance and 100 for accessibility.

---

## 🧭 The workbench

<img src="docs/images/workbench.webp" alt="The workbench tracing payment 536087: the two halves, the six rules, and the fee that doesn't match" width="860">

| View | What it does |
|---|---|
| **Daily close** | Says whether the day needs work, is clean, or is too early to call. Shows every payment as a counter |
| **Exceptions** | The queue. Filter by reason, search, sort, and export it as CSV |
| **Payment trace** | One payment: its two halves, the six rules, its deadline, and expected against recorded |
| **Metric catalog** | What each number means, which model it comes from, and the quality checks |

Every view has its own link (`?view=&scenario=&payment_id=`), so the walkthrough can open an exact payment.

---

## 🤖 Ask Claude (MCP)

The same queries are available to Claude through a read-only [MCP](https://modelcontextprotocol.io) server at this address:

```text
https://settlement-gap-mcp.onrender.com/mcp
```

In Claude, open Settings, Connectors, Add custom connector, and paste it. In Claude Code:

```bash
claude mcp add --transport http settlement-gap https://settlement-gap-mcp.onrender.com/mcp
```

This runs on a free server that sleeps when nobody uses it, so the first call can take up to a minute. If connecting fails, open the address in your browser, wait for the page to load, then connect again.

To run it on your own machine instead, use [uv](https://docs.astral.sh/uv/) from the repository root:

```bash
claude mcp add settlement-gap -- uv --directory ./mcp_server run settlement-gap-mcp
```

Then ask something like *"why was payment 562175 flagged?"*

<img src="docs/images/ask-claude.webp" alt="Claude answering why payment 562175 was flagged. It used the trace payment tool and found that the settlement is missing: CAD 199.04 was due on 6 December 2024 and was 35 days overdue on 10 January 2025" width="760">

*A real answer from Claude, using the public server.*

| Tool | What it does |
|---|---|
| `list_queries` | Lists the queries and what each one accepts |
| `run_query` | Runs one of them and returns up to 200 rows |
| `trace_payment` | Explains one payment: its contract, its settlement and each rule |

Claude can't write SQL here or change anything. Unknown queries and extra arguments are refused, every call is logged, and a test pins the tool definitions so they can't change unnoticed.

<details>
<summary>Claude Desktop with a local copy, and running it over HTTP</summary>

<br/>

To use a local copy in Claude Desktop, add it to `claude_desktop_config.json` with an absolute path (on Windows, escape the backslashes, as in `D:\\path\\to\\payments-analytics\\mcp_server`):

```json
{
  "mcpServers": {
    "settlement-gap": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/payments-analytics/mcp_server", "run", "settlement-gap-mcp"]
    }
  }
}
```

`uv run settlement-gap-mcp-http` serves the same tools over HTTP on `http://127.0.0.1:8000/mcp`. [`docs/deployment.md`](docs/deployment.md) covers how the public copy is hosted and its limits.

</details>

---

## 🧪 MCP evaluation

Can a model pick the right query on its own? I asked `openai/gpt-oss-120b` the same 15 questions both ways:

| | Right answers |
|---|---:|
| Using these queries | **12 of 15** |
| Writing its own SQL | **0 of 15** |

It also refused or safely rewrote 12 of 16 unsafe or impossible requests, including all three prompt injections. The samples are small, and the run used the previous dataset, `settlement-gap-v5.0.0`. The [full evaluation](docs/mcp_evaluation.md) has the method, the intervals, the misses and how to run it.

---

## 🗂️ Schema

```mermaid
erDiagram
    customers ||--o{ accounts : "has"
    accounts ||--o{ transactions : "performs"
    merchants ||--o{ transactions : "receives"
    merchants ||--o{ merchant_terms : "has, over time"
    transactions ||--o| settlements : "settled via"
    transactions ||--o| fraud_flags : "reviewed as"

    customers {
        int customer_id PK
        varchar full_name
        varchar email
        varchar country
        date join_date
        varchar segment
        boolean is_active
    }

    accounts {
        int account_id PK
        int customer_id FK
        varchar account_type
        varchar currency
        date opened_date
        varchar status
    }

    merchants {
        int merchant_id PK
        varchar merchant_name
        varchar category
        varchar country
        date registration_date
        varchar risk_tier
    }

    merchant_terms {
        int merchant_id FK
        date valid_from
        date valid_to
        int fee_rate_bps
        int settlement_sla_days
    }

    transactions {
        int transaction_id PK
        int account_id FK
        int merchant_id FK
        numeric amount
        varchar currency
        timestamp transaction_date
        varchar transaction_type
        varchar status
        int parent_transaction_id FK
    }

    settlements {
        int settlement_id PK
        int transaction_id FK
        timestamp settlement_date
        varchar currency
        numeric settled_amount
        numeric processing_fee
        varchar status
    }

    fraud_flags {
        int flag_id PK
        int transaction_id FK
        timestamp flagged_date
        varchar flag_reason
        boolean is_resolved
        timestamp resolved_date
    }
```

`merchant_terms` holds each merchant's fee rate and deadline over time. Every payment uses the contract that was in force on its own date, and that is where most of the interesting problems come from.

<details>
<summary>Constraints worth knowing about</summary>

<br/>

**`transactions`**: `amount` must be positive. `transaction_type` is `purchase`, `refund`, or `transfer`; a `transfer` is never merchant-attributed, and a `purchase`/`refund` always is. `status` is `completed`, `pending`, or `failed`; only completed, merchant-attributed purchases enter the reconciliation population. `parent_transaction_id` is set exactly when the row is a refund, and points to the earlier completed purchase it reverses.

**`merchant_terms`**: primary key is `(merchant_id, valid_from)`. `valid_to` is nullable, meaning the term is still open-ended.

**`settlements`**: `transaction_id` is unique, so a completed purchase or refund has at most one settlement record. `processing_fee` is non-negative. `settled_amount` is negative for a refund, which is debited from the merchant's payout.

**`fraud_flags`**: `resolved_date` must be null unless `is_resolved` is true, and set to a date on or after `flagged_date` when it is.

</details>

---

## 📁 Project structure

```text
payments-analytics/
├── data/            # the generator, the four scripted days, and seven source CSVs
├── schema/          # PostgreSQL tables and indexes
├── sql/models/      # staging -> intermediate -> mart: every rule lives here
├── scripts/         # the query engine, the site's data export, the engine check
├── dashboard/       # the Streamlit workbench
├── site/            # the Next.js walkthrough
├── mcp_server/      # the read-only MCP server
├── mcp_eval/        # questions, refusal cases, scoring and results
├── tests/           # data, SQL, engine and interface tests
├── docs/            # metrics, data notes, evaluation, deployment
└── archive/         # retired first version, including the Power BI report
```

---

## 🚀 Run locally

You need Python 3.12 and Node.js 24. PostgreSQL 15 or later is only for the engine check.

**The workbench**

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows
source .venv/bin/activate           # macOS or Linux

python -m pip install -r requirements-dev.txt
streamlit run dashboard/app.py
```

**The walkthrough**

```bash
cd site
npm ci
npm run dev                         # http://localhost:3000/payments-analytics/
```

**The tests**

```bash
python -m unittest discover -s tests -p "test_*.py"
python scripts/generate_artifacts.py --check
python scripts/check_sql_parity.py  # needs PostgreSQL details in .env

cd mcp_server && uv run pytest
cd site && npm run build && npm run test:e2e
```

[`docs/deployment.md`](docs/deployment.md) covers publishing and rolling back.

---

## 🛡️ Guardrails

- The four days show a technique. They aren't real incidents and don't support a business claim.
- A flag means a payment needs a look. It isn't a fraud or compliance finding.
- Money is only compared within its own currency. Nothing is converted or added across them.
- Notes in the workbench stay in your browser session and never touch the data.
- The anomaly score and statistical screens are experiments. The workbench only uses the control limit.

---

## 👋 Author

**Abinash Prasana Selvanathan**
