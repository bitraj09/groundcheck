# GroundCheck

GroundCheck checks individual claims in an AI answer against a supplied reference. It runs locally using Python's standard library. It provides a conservative, rule-based baseline for policy answers and exposes the evidence behind each verdict.

## Setup and run

Use Python 3.11 for the tested setup (Streamlit 1.55.0 and pytest 8.4.2). The CLI needs no installation beyond Python.

```bash
python main.py --demo
python main.py --reference examples/policy.txt --answer examples/answer.txt
python main.py --reference examples/policy.txt --answer examples/answer.txt --json
```

For tests, create a virtual environment and install the development dependency.

```bash
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on macOS/Linux, then run

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

## Optional local interface

```bash
python -m pip install -r requirements-ui.txt
python -m streamlit run app.py --server.address localhost --browser.gatherUsageStats false
```

Open http://localhost:8501, choose an example or Custom, and select **Evaluate claims**. Switching examples replaces both inputs. Download JSON exports the same report as the CLI.

## Verification

Run `python -m pytest -q` from the repository root. With only the test requirements, pytest skips the optional Streamlit module. Install both requirements files to exercise all 46 cases, including five custom UI scenarios covering unit conversion, negation, eligibility, mixed claims and question-only input. These also check stale results and blank-answer errors.

| Fictional example | Supported / total | Overall verdict |
| --- | --- | --- |
| [Supported](examples/supported.txt) | 2 / 2 | SUPPORTED |
| [Unsupported](examples/unsupported.txt) | 0 / 2 | NOT_SUPPORTED |
| [Mixed](examples/answer.txt) | 1 / 4 | PARTIALLY_SUPPORTED |

All three use the [Lumen Parcel policy](examples/policy.txt). The mixed answer includes one claim in each verdict category. The UI rounds the percentage to a whole number. JSON retains the ratio to four decimal places.

## How it works

```text
Reference + answer → validation → claim extraction
                  → reference passages → rule verification → report
```

`checker.evaluate(reference_text, answer_text)` returns a JSON-serializable dictionary. The extractor splits sentences and a limited set of coordinated clauses with explicit subjects. The same clause rules apply to single-sentence evidence. Reference passages retain their original wording and can include immediately following exception sentences. Lexical overlap retrieves related evidence for unresolved claims. Verification separately compares ordered, normalized statements using a small vocabulary of equivalent forms, simple polarity checks and selected quantities. It reads comma-grouped thousands in English notation, converts the first recognized quantity, assumes $ means dollars, treats days as 24 hours and keeps business days separate. It checks simple deadline and permission windows in their respective directions.

The four verdicts are `SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED` and `OFF_TOPIC`. A matching statement can establish support, an aligned opposite polarity or different exact fee can establish contradiction, and ambiguous matches remain unsupported. Off-topic detection uses the absence of shared content terms, with a small support vocabulary to keep familiar policy topics unresolved. Evidence may be related text for an unsupported claim. Missing evidence is `null`.

The report includes claim IDs, reasons, verdict counts, an overall verdict and `groundedness_score`. The score is the supported count divided by all evaluated claims, rounded to four decimals. It is a support ratio. The ratio is not a calibrated probability. A punctuation-only or question-only answer yields `NO_CLAIMS` and a null score. References without letters or digits and empty or non-string inputs raise `ValueError` and the CLI displays a diagnostic.

## Example

The fictional Lumen Parcel policy includes “The cancellation fee is 12 dollars.” An answer saying “The cancellation fee is 20 dollars.” produces a claim result like

```json
{
  "claim_id": 1,
  "claim": "The cancellation fee is 20 dollars.",
  "verdict": "CONTRADICTED",
  "evidence": "The cancellation fee is 12 dollars.",
  "reason": "The aligned statements specify different quantities."
}
```

The demo runs supported, unsupported and mixed answers. The mixed example also includes an off-topic claim. Use `--demo --json` for all three reports as a JSON array.

## Design and limitations

Lexical similarity helps locate passages. Ordered comparisons and targeted checks determine the verdict. A local NLI model could improve paraphrase coverage, but would introduce model downloads, dependencies and inference errors. The baseline keeps setup and decisions inspectable.

- Complex paraphrases such as “reimbursements arrive promptly” versus “refunds are processed quickly” can receive OFF_TOPIC despite referring to related concepts.
- Shared subjects, nested exceptions and multi-sentence conditions can be lost during extraction or retrieval. With “Shipping is free” as evidence, “Shipping is free and fast” receives one UNSUPPORTED verdict, losing partial credit.
- “Not all customers qualify” and “No customers qualify” require quantifier reasoning beyond the rules.
- Dates, ranges, percentages and multi-step calculations have limited or no special handling. A shorter processing guarantee cannot generally be inferred from a longer maximum.
- Topic detection can misclassify unrelated statements sharing vocabulary or related statements using different words. Conflicting policies and complex negation may produce incorrect verdicts.
- The checker cannot establish external truth or guarantee factual correctness. Passing handcrafted tests does not establish broad accuracy.

A priority improvement is a labeled evaluation set of realistic policy claims, including exceptions and adversarial examples. Use it to measure error types before deciding whether a local NLI backend improves results.

## Development disclosure

Codex assisted with the implementation, example data, tests and documentation. The implementation was exercised with pytest and the CLI, including regression cases for negation scope and conflicting reference statements. The demo uses fictional data. No model benchmark was run.
