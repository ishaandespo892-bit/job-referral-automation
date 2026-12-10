# HR Referral Outreach Automation

A human-in-the-loop outreach pipeline that turns a raw HR contact spreadsheet into company-tailored, resume-attached Gmail drafts—with strict deduplication, rate-limit handling, and atomic progress tracking.

> **Privacy First:** Real HR contact spreadsheets (`hr_contacts_tracker.csv`, `hr_contacts_original.xlsx`), generated personal drafts (`applications_copies/`), resumes (`*.pdf`), and OAuth tokens are excluded via [`.gitignore`](.gitignore). Only synthetic test data (`sample_contacts.csv`) is included in the repository.

---

## Why This Project Matters for Job Applications

Cold-applying through job portals often suffers from low visibility, while generic mail-merge blasts hurt sender reputation and risk emailing the same recruiter twice. This project solves that workflow bottleneck cleanly:

- **Higher Signal, Zero Spam (Human-in-the-Loop):** Instead of auto-sending emails unattended, the pipeline creates **Gmail drafts** (`gmail mutate create-draft`) with the resume attached and the recipient's email echoed at the bottom (`HR Email: ...`) for quick review, forwarding, or one-click sending.
- **Consistent Daily Throughput:** Turns a large spreadsheet (1,800+ contacts) into structured daily batches (e.g., 15 tailored drafts per run), eliminating manual copy-pasting, attachment errors, and repetitive formatting.
- **Zero Embarrassing Duplicates:** Enforces **two-layer deduplication**—checking both the CSV tracker's `Application Made` column and live Gmail history (`in:anywhere to:(...)`) before creating a draft.
- **Resumable & Auditable State:** Updates `Application Made` to `✓` in the `UTF-8-sig` CSV tracker **only after** each Gmail draft succeeds, so interrupted runs or rate limits never lose progress or double-count contacts.

---

## Engineering Highlights

1. **Two-Layer Deduplication (`select_next_batch` & `find_existing_gmail_recipients`)**
   - Normalizes email addresses (lowercase/trimmed) to catch duplicate contacts within a batch, across previously marked rows, and inside existing Gmail Drafts/Sent history.
2. **Gmail API Rate-Limit Resilience (`create_gmail_draft_with_retry`)**
   - Automatically detects Gmail's per-minute query-cost quota errors (`rateLimitExceeded` / `403`, 6,000 units/min) and applies a configurable cooldown retry instead of failing the batch or corrupting tracker state.
3. **Windows-Safe UTF-8 & Filename Handling**
   - Preserves Excel-compatible `UTF-8-sig` CSV encoding (including `✓` status markers) and sanitizes company/contact names into clean `<SerialNo>_<SafeCompany>_<SafeName>.md` files.
4. **Dry-Run & Zero-Dependency Core**
   - Built with Python 3.12 standard library modules (`csv`, `argparse`, `pathlib`, `subprocess`, `dataclasses`) and tested with `unittest`. Supports `--dry-run` to preview generated drafts locally without touching Gmail or mutating the CSV.

---

## Project Structure

```text
job-referral-automation/
├── src/
│   └── outreach_pipeline.py      # Batch selector, deduplicator, draft generator, CSV tracker
├── tests/
│   └── test_outreach_pipeline.py # Unit tests for batching, deduplication, formatting, dry-run
├── sample_contacts.csv           # Synthetic placeholder contacts for safe demos/testing
├── .gitignore                    # Excludes real HR spreadsheets, personal drafts, PDFs, tokens
└── README.md
```

---

## Quick Start

### 1. Prerequisites
- Python 3.10+
- Authenticated `gmail` CLI (with `gmail.compose` scope) for live draft creation — not required for `--dry-run` or unit tests.

### 2. Preview Locally (Dry Run)
Test the full pipeline safely on `sample_contacts.csv` without calling Gmail or modifying the CSV:

```bash
python -m src.outreach_pipeline --csv sample_contacts.csv --copies-dir ./tmp_copies --dry-run
```

### 3. Run a Live Draft Batch
Prepare your local CSV (`Serial No.,Name,Role,Company,Email ID,Application Made`) and resume PDF (both git-ignored):

```bash
python -m src.outreach_pipeline \
  --csv hr_contacts_tracker.csv \
  --copies-dir applications_copies \
  --resume path/to/Resume.pdf \
  --batch-size 15
```

### 4. Run Unit Tests

```bash
python -m unittest discover -s tests -v
```

---

## Design Principles

- **Draft-Only Automation:** Never auto-sends outbound messages in unattended mode; human review stays in control.
- **Company-Contextual Tailoring:** Structures each draft around concrete, measurable project outcomes rather than buzzwords, with a dedicated hook for per-company tailoring.
- **Privacy & Compliance:** Never commits third-party contact lists or credentials to version control.
