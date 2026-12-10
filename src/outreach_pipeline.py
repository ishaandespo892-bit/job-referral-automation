"""Automated, human-in-the-loop HR referral outreach pipeline.

Selects pending contacts from a UTF-8-sig CSV tracker, prevents duplicate
outreach across both the tracker and Gmail history, generates tailored
Markdown cover letters, creates Gmail drafts with resume attachments via the
Gmail CLI, and updates the tracker only after each draft succeeds.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

DEFAULT_SUBJECT = "Referral Request: Software & Data Roles - Ishaan Deshpande"
SUCCESS_MARK = "✓"
RATE_LIMIT_MARKERS = ("rateLimitExceeded", "RATE_LIMIT_EXCEEDED", "Quota exceeded")


@dataclass(frozen=True)
class Contact:
    """Represents a single HR contact row from the outreach tracker."""

    serial_no: str
    name: str
    role: str
    company: str
    email: str
    application_made: str = ""

    @property
    def first_name(self) -> str:
        """Return the contact's first name for respectful salutation."""
        parts = self.name.strip().split()
        return parts[0] if parts else "Hiring"

    @property
    def normalized_email(self) -> str:
        """Return lowercase trimmed email address for deduplication."""
        return self.email.strip().lower()


def sanitize_segment(value: str) -> str:
    """Convert company or person names into filesystem-safe segments."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    return cleaned.strip("_") or "Unknown"


def build_copy_path(copies_dir: Path, contact: Contact) -> Path:
    """Return `<SerialNo>_<SafeCompany>_<SafeName>.md` path inside `copies_dir`."""
    filename = (
        f"{sanitize_segment(contact.serial_no)}_"
        f"{sanitize_segment(contact.company)}_"
        f"{sanitize_segment(contact.name)}.md"
    )
    return copies_dir / filename


def load_contacts(csv_path: Path) -> list[Contact]:
    """Load contacts from a UTF-8-sig CSV tracker."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        contacts: list[Contact] = []
        for row in reader:
            contacts.append(
                Contact(
                    serial_no=(row.get("Serial No.") or "").strip(),
                    name=(row.get("Name") or "").strip(),
                    role=(row.get("Role") or "").strip(),
                    company=(row.get("Company") or "").strip(),
                    email=(row.get("Email ID") or "").strip(),
                    application_made=(row.get("Application Made") or "").strip(),
                )
            )
    return contacts


def select_next_batch(contacts: Sequence[Contact], batch_size: int = 15) -> list[Contact]:
    """Pick the next `batch_size` uncontacted rows while skipping duplicate emails."""
    already_contacted = {
        c.normalized_email
        for c in contacts
        if c.application_made and c.normalized_email
    }
    seen_in_batch: set[str] = set()
    selected: list[Contact] = []

    for contact in contacts:
        email = contact.normalized_email
        if contact.application_made or not email:
            continue
        if email in already_contacted or email in seen_in_batch:
            continue
        seen_in_batch.add(email)
        selected.append(contact)
        if len(selected) >= batch_size:
            break

    return selected


def render_cover_letter(contact: Contact, company_focus: str = "") -> str:
    """Generate a concise, grounded cover letter tailored to the company."""
    focus_clause = (
        company_focus.strip()
        or f"{contact.company}'s work across software engineering, data systems, and digital delivery"
    )
    return (
        f"Respected {contact.first_name} Sir/Ma'am,\n\n"
        "I hope you are doing well. I am writing to respectfully seek your guidance and a "
        "referral for fresher or early-career (0-3 years) roles in Software Development, "
        f"Database Management, or Data Analysis at **{contact.company}**.\n\n"
        "I completed my B.Tech in Computer Science (AI & ML) from VIT-AP (Nov 2021 - Nov 2025). "
        f"Given {focus_clause}, I wanted to share a brief summary of the practical problems I have solved:\n\n"
        "- **Reporting & Process Automation (Vasudev Hospital, Data Analyst Intern, Apr - Dec 2025):** "
        "Built 5+ Power BI dashboards (60% faster reporting), automated recurring reports with Python "
        "and Excel VBA (saving 10+ hours/month), and worked with management, finance, and operations "
        "to cut turnaround time by 30%.\n"
        "- **Software Adoption & Leadership:** Led a team of 5 for hospital software adoption across "
        "workflows, contributing to 30% revenue growth over 8 months.\n"
        "- **Data Pipelines & Modeling:** Built SQL and Python pipelines processing 5,000+ multi-source "
        "records (80% less manual effort) and created BI/KPI financial models that improved insight "
        "generation speed by 70%.\n\n"
        "I have attached my resume for your review. Even a brief pointer or referral toward a suitable "
        f"opening at {contact.company} would mean a great deal to me.\n\n"
        "Thank you very much for your time.\n\n"
        "Warm regards,  \n"
        "Ishaan Deshpande  \n\n"
        f"HR Email: {contact.email}\n"
    )


def find_existing_gmail_recipients(emails: Iterable[str]) -> set[str]:
    """Query Gmail (`in:anywhere`) for recipients already drafted or emailed."""
    normalized = sorted({e.strip().lower() for e in emails if e.strip()})
    if not normalized:
        return set()

    query = "in:anywhere to:(" + " OR ".join(normalized) + ")"
    proc = subprocess.run(
        ["gmail", "readonly", "search", query, "--max", "50"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return set()

    output_lower = proc.stdout.lower()
    return {email for email in normalized if email in output_lower}


def create_gmail_draft_with_retry(
    contact: Contact,
    body_path: Path,
    resume_path: Path,
    subject: str = DEFAULT_SUBJECT,
    cooldown_seconds: int = 65,
    max_retries: int = 2,
) -> str:
    """Create a Gmail draft via `gmail mutate create-draft` with rate-limit backoff."""
    cmd = [
        "gmail",
        "mutate",
        "create-draft",
        "--to",
        contact.email,
        "--subject",
        subject,
        "--md",
        "--body-file",
        str(body_path),
        "--file",
        str(resume_path),
    ]
    for attempt in range(max_retries + 1):
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        combined = f"{proc.stdout}\n{proc.stderr}".strip()
        if proc.returncode == 0:
            return combined
        is_rate_limited = any(marker in combined for marker in RATE_LIMIT_MARKERS)
        if is_rate_limited and attempt < max_retries:
            time.sleep(cooldown_seconds)
            continue
        raise RuntimeError(f"Failed creating draft for {contact.email}: {combined}")
    raise RuntimeError(f"Exhausted retries creating draft for {contact.email}")


def mark_contact_completed(csv_path: Path, serial_no: str, mark: str = SUCCESS_MARK) -> bool:
    """Update `'Application Made'` to `mark` for `serial_no` in a UTF-8-sig CSV."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))

    if not rows:
        return False

    header = rows[0]
    serial_idx = header.index("Serial No.")
    status_idx = header.index("Application Made")
    updated = False

    for row in rows[1:]:
        if len(row) > max(serial_idx, status_idx) and row[serial_idx].strip() == serial_no:
            row[status_idx] = mark
            updated = True
            break

    if updated:
        with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle).writerows(rows)

    return updated


def run_batch(
    csv_path: Path,
    copies_dir: Path,
    resume_path: Path,
    batch_size: int = 15,
    subject: str = DEFAULT_SUBJECT,
    dry_run: bool = False,
) -> list[tuple[Contact, Path, str]]:
    """Run one outreach batch (draft-only; never sends emails)."""
    contacts = load_contacts(csv_path)
    batch = select_next_batch(contacts, batch_size=batch_size)
    copies_dir.mkdir(parents=True, exist_ok=True)

    existing = set() if dry_run else find_existing_gmail_recipients(c.email for c in batch)
    results: list[tuple[Contact, Path, str]] = []

    for contact in batch:
        if contact.normalized_email in existing:
            results.append((contact, build_copy_path(copies_dir, contact), "SKIPPED_ALREADY_IN_GMAIL"))
            continue

        copy_path = build_copy_path(copies_dir, contact)
        copy_path.write_text(render_cover_letter(contact), encoding="utf-8")

        if dry_run:
            results.append((contact, copy_path, "DRY_RUN_DRAFT_READY"))
            continue

        draft_output = create_gmail_draft_with_retry(
            contact=contact,
            body_path=copy_path,
            resume_path=resume_path,
            subject=subject,
        )
        mark_contact_completed(csv_path, contact.serial_no)
        results.append((contact, copy_path, draft_output))

    return results


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Run human-in-the-loop HR referral draft batch.")
    parser.add_argument("--csv", type=Path, default=Path("sample_contacts.csv"), help="Tracker CSV path")
    parser.add_argument("--copies-dir", type=Path, default=Path("applications_copies"), help="Draft copies folder")
    parser.add_argument("--resume", type=Path, default=Path("resume.pdf"), help="Resume PDF attachment path")
    parser.add_argument("--batch-size", type=int, default=15, help="Max contacts per run")
    parser.add_argument("--subject", default=DEFAULT_SUBJECT, help="Concise email subject")
    parser.add_argument("--dry-run", action="store_true", help="Generate drafts locally without calling Gmail CLI")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    args = parse_args(argv)
    results = run_batch(
        csv_path=args.csv,
        copies_dir=args.copies_dir,
        resume_path=args.resume,
        batch_size=args.batch_size,
        subject=args.subject,
        dry_run=args.dry_run,
    )
    for contact, copy_path, status in results:
        print(f"[{contact.serial_no}] {contact.company} ({contact.email}) -> {copy_path.name}: {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
