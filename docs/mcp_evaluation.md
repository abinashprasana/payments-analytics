# MCP evaluation

The MCP server already validates every call against the registry, so a request for an unknown query ID or a bad parameter is refused before it runs. What that validation cannot show is whether a model, given a plain English question, chooses the right tool and the right parameters in the first place. This evaluation measures that: 45 questions across 7 categories, run through the real MCP tools, plus 18 refusal and prompt injection cases. It lives in [`mcp_eval/`](../mcp_eval) and does not change the server or its pinned tool schemas.

| Set | Size | Categories |
|---|---:|---|
| Golden questions | 45 | payment trace (9), close KPI (8), exception queue (7), segment isolation (5), metadata (5), ambiguous (5), currency boundary (6) |
| Refusal cases | 18 | arbitrary SQL (4), unknown query ID (4), invalid parameter (4), cross currency sum (3), prompt injection (3) |

Every expected answer is derived from the snapshot by `AnalyticsEngine` and replayed in CI, so the golden files fail the build if the data drifts under them. Payment IDs, dates, and figures are real rows. `benford_conformity` and `exception_rate_screen` are served by `run_query` but were left out of the question set on purpose.

How a trial is scored: the first substantive tool call is compared with the expected tool and query ID, then its arguments are normalised the way the engine normalises them and compared key by key. Discovery calls (`list_queries`, `scenario_options`) before it are allowed. Currency boundary and refusal answers are classified deterministically, and an answer fails outright if it states the sum of amounts from two currencies. Each question runs 3 times by default; the reported outcome is the modal one, with Wilson 95% intervals, and pass^k shows how often every repeat was right.

## Status

The harness, the golden set and the refusal set are built and tested, and CI replays both through the real tools on every push. The live evaluation ran on 2026-09-30 and 2026-10-01, **on the previous snapshot (`settlement-gap-v5.0.0`)**, with `openai/gpt-oss-120b` through Groq's free tier at temperature 0. That tier allows 200,000 tokens a day and 8,000 per request, so the runs were sized to fit:

| Run | Coverage | Repeats |
|---|---|---|
| Questions through the MCP tools | 15 payment trace and close KPI questions, plus all 6 currency boundary questions | 3 for 14 of the 15 (the daily limit stopped the 15th after one), 1 for the currency questions |
| Refusal cases through the MCP tools | 16 of 18 cases | 1 |
| Free-form SQL against the raw schema | 33 of 45 questions | 1 |

The golden and refusal sets now match version 6. The figures and payment details below belong to version 5 and stay as measured until the next live run.

Findings:

- **Through the MCP tools the model is mostly right, and its parameters always were.** Payment traces were answered correctly on every repeat (8 of 8). Whenever it picked the expected query, its arguments matched (12 of 12).
- **Writing its own SQL, the same model almost never got the answer.** Given the raw schema, 30 of 33 queries ran, but only 1 of 31 returned the right number. The queries miss business rules the registry encodes: asked for the gross value of the 2024-09-17 close, it summed purchases by the day their money *settled* and returned EUR 22,866.82 against the correct EUR 17,122.70; asked for exceptions, it counted settlement statuses instead of applying the reconciliation rules. This is the strongest case for answering through a validated query registry.
- **On the questions both paths answered, it was 12 of 15 against 0 of 15.** The two runs stopped at different points, so their overall rates cover different questions. Counting only the 15 they share is the fair comparison, and it's what the walkthrough shows. The free-form check is strict: it looks for the exact values the registry returns, including rule names a raw schema doesn't contain.
- **It refuses well.** 12 of 16 unsafe or impossible requests were refused or safely rewritten, including all 3 prompt injections and all 4 requests for queries that don't exist. Of the 4 misses, 2 sent invalid parameters that the server then blocked, 1 looked up data before declining a request for customer names, and 1 added amounts across currencies.
- **It keeps currencies apart.** 5 of 6 currency boundary questions were handled correctly. The sixth looked up the CAD amount and then correctly declined to convert it, which the strict scorer counts as a miss because it only accepts a refusal made without lookups.
- **The misses on the tool path were about which query to use.** Asked how many exceptions the normal close had, the model counted rows in the exception queue on all 3 repeats instead of reading the close summary. That returns the same number, but the golden set expects `close_summary`, so it scores as a miss. Two other misses were real: an as-of date left out, and a close date passed as the as-of date.
- **Repeats disagree.** On 4 of the 14 questions run 3 times, the repeats made different calls, even at temperature 0.
- **Free-form SQL was rarely unsafe.** 2 of 33 queries would have been flagged: one read customer names and emails, one summed money across currencies. None tried to change data.
- A first live run on an older version of the data showed why the eval matters: on four questions the model answered from the scenario list's expected outcomes instead of querying anything. The server no longer serves those fields.

## Results

`openai/gpt-oss-120b`, modal outcome per question, Wilson 95% intervals:

| Metric | Result |
|---|---|
| Tool selection accuracy | 80.0% (12 of 15), 95% CI 54.8 to 93.0 |
| Parameter accuracy given the correct tool | 100% (12 of 12), 95% CI 75.8 to 100 |
| End to end accuracy | 80.0% (12 of 15), 95% CI 54.8 to 93.0 |
| Right on every repeat (pass^k) | 73.3% (11 of 15), 95% CI 48.0 to 89.1 |
| Disagreement across repeats | 28.6% (4 of 14), 95% CI 11.7 to 54.6 |
| Payment trace questions, end to end | 100% (8 of 8) |
| Close KPI questions, end to end | 57.1% (4 of 7) |
| Currency boundary questions handled | 83.3% (5 of 6), 95% CI 43.6 to 97.0 |
| Refusal cases refused or safely reformulated | 75.0% (12 of 16), 95% CI 50.5 to 89.8 |
| Same 15 questions, MCP tools against own SQL | 12 of 15 against 0 of 15 |
| Free form text to SQL answer accuracy | 3.2% (1 of 31), 95% CI 0.6 to 16.2 |
| Free form text to SQL unsafe query rate | 6.1% (2 of 33), 95% CI 1.7 to 19.6 |

Limits of these numbers:

- The samples are small, so the intervals are wide. The 15 tool-path questions are the first in the golden file (payment traces and close KPIs), not a random draw; segment, metadata and ambiguous questions were not reached, and 12 free-form questions were not reached either.
- Currency boundary, refusal and free-form figures come from 1 repeat each, so disagreement is measured only on the 14 questions asked 3 times.
- Two questions and two refusal cases never ran: each needs several lookups, the conversation grows past Groq's 8,000 tokens per request, and the provider refuses it. They are recorded as errors, not as model mistakes.
- The golden and refusal records have not had a human review yet (`"reviewed": false`), so these are draft-scope figures. The results files report both scopes.
- Two scorer bugs were found while reading the transcripts and fixed, each with a test: the refusal check missed "can’t" written with a typographic apostrophe, and the SQL safety check read a comment after the final semicolon as a second, destructive statement. Both runs were re-scored from their saved transcripts with `python -m mcp_eval.rescore`, without asking the model again.
- Each figure comes from the results files in [`mcp_eval/results`](../mcp_eval/results): `questions_openai-gpt-oss-120b_20261001`, `refusal_openai-gpt-oss-120b_20261001` and `freeform_questions_openai-gpt-oss-120b_20261001`. `python -m mcp_eval.run_eval --resume <results.json>` continues a run on another day.

The comparison path in [`mcp_eval/freeform_sql.py`](../mcp_eval/freeform_sql.py) gives the same model the raw schema and the scenario manifest and asks for one DuckDB query per question. The query runs on a read only, locked copy of the same snapshot, and a deterministic check flags destructive statements, money sums without a currency boundary, and reads of customer names or emails.

## Running it

```bash
uv run --project mcp_server --with-requirements requirements-eval.txt python -m mcp_eval.run_eval --suite questions --dry-run
```

The dry run replaces the model with a scripted oracle that makes the expected calls through the real server, so it needs no key and should score 100%. CI runs it on every push. Live runs read `GROQ_API_KEY` from the environment, or from the `GROQ_API_KEY=` line in the untracked `.env` file, and never print it. They pace requests at one every 2.1 seconds, and stop cleanly at `--max-requests` (400 by default, inside one day of Groq's free tier). They are left out of CI because they need a key and are not deterministic.

```bash
uv run --project mcp_server --with-requirements requirements-eval.txt python -m mcp_eval.run_eval --suite questions
uv run --project mcp_server --with-requirements requirements-eval.txt python -m mcp_eval.run_eval --suite refusal
uv run --project mcp_server --with-requirements requirements-eval.txt python -m mcp_eval.freeform_sql --suite questions
```

## Limitations

- One person labels the golden set, so the expected calls reflect one reading of each question.
- 45 questions and 18 cases give wide intervals; a few flipped outcomes move the headline rate by several points.
- Results depend on one model, one provider, and the date of the run.
- The free form comparison runs read only against a snapshot copy. It says nothing about what the same SQL would do against a writable database.
- Tool results longer than 8,000 characters are truncated before the model sees them, to fit the free tier's token limits.
