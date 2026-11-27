from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from openpyxl import Workbook

from najda.load_data import Level, load_workbook_reports


HEADERS = [
    "Scenario ID", "English report", "Egyptian Arabic report", "Ambulance", "Fire",
    "Police", "Reviewer decision", "Reviewer note",
]


class WorkbookTests(unittest.TestCase):
    def load(self, proposals, invented=()):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "reports.xlsx"
            book = Workbook()
            book.active.title = "Relabel proposal"
            for sheet, rows in ((book.active, proposals), (book.create_sheet("New scenarios (draft)"), invented)):
                sheet.append(["Title"])
                sheet.append(["Instructions"])
                sheet.append([])
                sheet.append(HEADERS)
                for row in rows:
                    sheet.append(row)
            book.save(path)
            original = path.read_bytes()
            result = load_workbook_reports(path)
            self.assertEqual(path.read_bytes(), original)
            return result

    def test_groups_updates_and_preserves_language_and_review_status(self):
        original = ["SIM-001", "A caller speaks.", "  حد بيتكلم.  ", "HIGH", "NONE", "NONE", "Accept", None]
        update = ["SIM-001-B", "An update.", "في تحديث.", "MEDIUM", "NONE", "NONE", "Accept", None]
        invented = ["POL-001", "A draft.", "مسودة.", "NONE", "NONE", "HIGH", None, None]
        data = self.load([original, update], [invented])

        self.assertEqual([row.incident_id for row in data.proposals], ["SIM-001", "SIM-001"])
        self.assertEqual(data.proposals[0].arabic, "  حد بيتكلم.  ")
        self.assertEqual(data.proposals[0].review_decision, "Accept")
        self.assertEqual(data.invented[0].levels["police"], Level.HIGH)
        self.assertIsNone(data.invented[0].review_decision)

    def test_reads_corrected_levels_from_reviewer_note(self):
        row = ["SIM-001", "An update.", "في تحديث.", "HIGH", "MEDIUM", "NONE", "Change",
               "Ambulance=CRITICAL; Fire: LOW"]
        result = self.load([row]).proposals[0]
        self.assertEqual(result.levels, {"ambulance": Level.CRITICAL, "fire": Level.LOW, "police": Level.NONE})

    def test_rejects_change_without_a_readable_correction(self):
        row = ["SIM-001", "An update.", "في تحديث.", "HIGH", "NONE", "NONE", "Change", "Needs discussion"]
        with self.assertRaisesRegex(ValueError, r"SIM-001.*corrected levels"):
            self.load([row])
