# FinMultiHopQA label audit

A small, LLM-free check for answers in [domyn/FinMultiHopQA](https://huggingface.co/datasets/domyn/FinMultiHopQA) that give the right number the wrong name.

**Example:** row `quantitative_2hop_cross_year-00613` says AWS revenue was $10,653M. In Amazon's 2021 10-K, 10,653 is AWS's depreciation and amortization.

## How it works

For every `$` figure in an answer that sits next to a metric name (revenue, net income, operating income), the script finds the evidence chunk that contains the number. If that chunk never mentions the metric (for example, no "revenue" or "sales" anywhere), the row is flagged.

It also counts table chunks without a caption. In the current version, **all 14,818 table chunks have no title**, which is the likely cause: the model that wrote the answers had to guess what each number meant.

## Run it

```bash
pip install datasets
python label_audit.py hf:domyn/FinMultiHopQA
```

Output: a summary on screen and `flags.csv` (id, suspicious claim, source file, page, question, answer, evidence) for manual review.

## Results (15,600 questions)

| | |
|---|---|
| Table chunks | 14,818 |
| Tables with no caption | 14,818 |
| Questions flagged | 215 |
| Random sample checked by hand | 50 |
| Real errors in sample | 17 (13 wrong metric, 4 wrong year) |

The flags are a review aid, not a final error count: about a third of the sampled flags were real errors.

## Suggested fix

Keep each table's title (and nearby heading) attached to every chunk cut from that table.
