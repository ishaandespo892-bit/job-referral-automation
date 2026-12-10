"""Unit tests for the HR referral outreach pipeline."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from src.outreach_pipeline import (
    Contact,
    build_copy_path,
    load_contacts,
    mark_contact_completed,
    render_cover_letter,
    run_batch,
    select_next_batch,
)


class OutreachPipelineTests(unittest.TestCase):
    def test_select_next_batch_skips_completed_and_duplicate_emails(self) -> None:
        contacts = [
            Contact("1", "Aarav Mehta", "HR", "Northstar", "aarav@example.com", ""),
            Contact("2", "Rohan Verma", "HR", "Clearroute", "rohan@example.net", "✓"),
            Contact("3", "Priya Nair", "HR", "Northstar", "AARAV@example.com", ""),
            Contact("4", "Neha Kapoor", "HR", "Brightleaf", "neha@example.org", ""),
            Contact("5", "Duplicate Done", "HR", "Clearroute", "rohan@example.net", ""),
        ]
        selected = select_next_batch(contacts, batch_size=10)
        self.assertEqual([c.serial_no for c in selected], ["1", "4"])

    def test_build_copy_path_sanitizes_segments(self) -> None:
        contact = Contact("12", "Kiran Rao", "Head", "Beacon - Tech", "kiran@example.com")
        path = build_copy_path(Path("copies"), contact)
        self.assertEqual(path.name, "12_Beacon_-_Tech_Kiran_Rao.md")

    def test_render_cover_letter_format_and_footer(self) -> None:
        contact = Contact("7", "Maya Lin", "HR Head", "Summit Systems", "maya@example.com")
        body = render_cover_letter(contact)
        self.assertTrue(body.startswith("Respected Maya Sir/Ma'am,"))
        self.assertTrue(body.strip().endswith("HR Email: maya@example.com"))

    def test_mark_contact_completed_preserves_other_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "tracker.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["Serial No.", "Name", "Role", "Company", "Email ID", "Application Made"])
                writer.writerow(["1", "Aarav Mehta", "HR", "Northstar", "aarav@example.com", ""])
                writer.writerow(["2", "Neha Kapoor", "HR", "Brightleaf", "neha@example.org", ""])

            updated = mark_contact_completed(csv_path, "1")
            self.assertTrue(updated)

            loaded = load_contacts(csv_path)
            self.assertEqual(loaded[0].application_made, "✓")
            self.assertEqual(loaded[1].application_made, "")

    def test_dry_run_generates_drafts_without_mutating_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            csv_path = tmp_dir / "contacts.csv"
            copies_dir = tmp_dir / "copies"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["Serial No.", "Name", "Role", "Company", "Email ID", "Application Made"])
                writer.writerow(["1", "Aarav Mehta", "HR", "Northstar", "aarav@example.com", ""])
                writer.writerow(["2", "Neha Kapoor", "HR", "Brightleaf", "neha.kapoor@example.org", ""])

            results = run_batch(
                csv_path=csv_path,
                copies_dir=copies_dir,
                resume_path=tmp_dir / "resume.pdf",
                batch_size=5,
                dry_run=True,
            )
            self.assertEqual(len(results), 2)
            for _, copy_path, status in results:
                self.assertEqual(status, "DRY_RUN_DRAFT_READY")
                self.assertTrue(copy_path.exists())

            loaded = load_contacts(csv_path)
            self.assertEqual(loaded[0].application_made, "")
            self.assertEqual(loaded[1].application_made, "")


if __name__ == "__main__":
    unittest.main()
