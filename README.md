# HR Referral Outreach Automation

A thoughtful, human-in-the-loop referral outreach pipeline designed with **respect for busy HRs, hiring managers, and working professionals**—while helping job seekers organize their applications cleanly and consistently.

> **Privacy First:** Real HR contact spreadsheets, generated personal drafts, resumes (`*.pdf`), and OAuth tokens are strictly excluded via [`.gitignore`](.gitignore). Only synthetic placeholder data (`sample_contacts.csv`) lives in this repository.

---

## To HRs, Recruiters & Busy Professionals Visiting This Repo

If you work in HR, talent acquisition, or engineering, you already receive more generic copy-paste messages than anyone has time to read. **This project was built specifically *not* to add to that noise:**

- **Zero Auto-Blast / Draft-Only Safety:** The script never sends emails unattended. Every message is staged as a **Gmail draft** with the resume attached so the sender reviews, tailors, and approves each note personally before hitting send.
- **Easy to Forward in Seconds:** Each draft keeps things brief, polite, and jargon-free—highlighting real problems solved—and places the recipient's contact line cleanly at the bottom so busy employees or HR partners can forward or route it effortlessly.
- **Respects Your Inbox (Two-Layer Deduplication):** Checks both the local tracker and live Gmail history (`in:anywhere`) so nobody is ever contacted twice by mistake.
- **Engineering Discipline Behind the Scenes:** Built with zero-dependency Python 3.12 standard library modules, `UTF-8-sig` Windows-safe CSV updates, Gmail API rate-limit cooldown handling, and `unittest` coverage.

If you're reviewing this as part of my profile—thank you for taking a look! I care deeply about building reliable, user-empathetic automation that solves real-world bottlenecks thoughtfully.

---

## To Fellow Job Seekers & Developers

Job hunting can feel overwhelming when you're juggling spreadsheets, tailoring notes, and keeping track of who you've reached out to. Feel free to fork or adapt this workflow to stay organized, avoid duplicate follow-ups, and keep every outreach message genuine and personal.

**Wishing everyone reading this the very best of luck in landing a great role and getting hired!**

---

## Engineering Highlights

1. **Two-Layer Deduplication (`select_next_batch` & `find_existing_gmail_recipients`)**
   - Normalizes email addresses (lowercase/trimmed) to catch duplicate contacts within a batch, across previously marked rows, and inside existing Gmail Drafts/Sent history.
2. **Gmail API Rate-Limit Resilience (`create_gmail_draft_with_retry`)**
   - Automatically detects Gmail's per-minute query-cost quota errors (`rateLimitExceeded` / `403`, 6,000 units/min) and applies a configurable cooldown retry instead of failing the batch or corrupting tracker state.
3. **Atomic Per-Draft Progress Tracking (`mark_contact_completed`)**
   - Updates `Application Made` to `✓` in the `UTF-8-sig` CSV tracker **only after** each Gmail draft succeeds, making daily batches 100% resumable.
4. **Dry-Run & Zero-Dependency Core**
   - Uses Python 3.12 standard library (`csv`, `argparse`, `pathlib`, `subprocess`, `dataclasses`) and supports `--dry-run` to preview generated drafts locally without touching Gmail or mutating the CSV.

---

## Project Structure

```text
job-referral-automation/
├── src/
│   └── outreach_pipeline.py      # Batch selector, deduplicator, draft generator, CSV tracker
├── tests/
│   └── test_outreach_pipeline.py # Unit tests for batching, deduplication, formatting, dry-run
├── sample_contacts.csv           # Synthetic placeholder contacts for safe demos/testing
├── .gitignore                    # Excludes real spreadsheets, personal drafts, PDFs, tokens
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
  --csv your_contacts_tracker.csv \
  --copies-dir applications_copies \
  --resume path/to/Resume.pdf \
  --batch-size 15
```

### 4. Run Unit Tests

```bash
python -m unittest discover -s tests -v
```
