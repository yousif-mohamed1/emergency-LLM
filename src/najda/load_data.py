"""Read bilingual scenario rows and reviewed labels from the NAJDA workbook."""

import argparse
from collections import Counter
from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
import re

from openpyxl import load_workbook


class Level(str, Enum):
    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


SERVICE_COLUMNS = ("Ambulance", "Fire", "Police")
REQUIRED_COLUMNS = {
    "Scenario ID", "English report", "Egyptian Arabic report", "Reviewer decision", "Reviewer note",
    *SERVICE_COLUMNS,
}
CORRECTION = re.compile(r"\b(Ambulance|Fire|Police)\s*[:=]\s*([\w-]+)", re.IGNORECASE)


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    english: str
    arabic: str
    levels: dict[str, Level]
    review_decision: str | None
    reviewer_note: str | None

    @property
    def incident_id(self) -> str:
        return self.scenario_id.removesuffix("-B")

    @property
    def source_batch(self) -> str:
        return self.scenario_id.split("-", 1)[0]


@dataclass(frozen=True)
class WorkbookReports:
    proposals: tuple[Scenario, ...]
    invented: tuple[Scenario, ...]


def parse_scenario(values):
    scenario_id = str(values["Scenario ID"] or "").strip()
    english = values["English report"]
    arabic = values["Egyptian Arabic report"]
    if not scenario_id or any(not isinstance(text, str) or not text.strip() for text in (english, arabic)):
        raise ValueError(f"{scenario_id or 'Missing ID'}: expected a scenario ID and both report texts")

    levels = {service.lower(): Level(str(values[service]).strip().upper()) for service in SERVICE_COLUMNS}
    decision = str(values["Reviewer decision"] or "").strip().capitalize() or None
    note = values["Reviewer note"]
    if decision not in (None, "Accept", "Change"):
        raise ValueError(f"{scenario_id}: unrecognized reviewer decision {decision!r}")
    if decision == "Change":
        corrections = CORRECTION.findall(str(note or ""))
        if not corrections:
            raise ValueError(f"{scenario_id}: enter corrected levels in the reviewer note, e.g. Ambulance=HIGH")
        corrected_services = set()
        for service, level in corrections:
            key = service.lower()
            if key in corrected_services:
                raise ValueError(f"{scenario_id}: duplicate correction for {service}")
            levels[key] = Level(level.upper())
            corrected_services.add(key)

    return Scenario(scenario_id, english, arabic, levels, decision, note)


def read_sheet(sheet):
    rows = sheet.iter_rows(min_row=4, values_only=True)
    headers = next(rows, ())
    missing = REQUIRED_COLUMNS.difference(headers)
    if missing:
        raise ValueError(f"{sheet.title}: missing columns {', '.join(sorted(missing))}")
    scenarios = []
    for number, row in enumerate(rows, start=5):
        if any(value is not None for value in row):
            try:
                scenarios.append(parse_scenario(dict(zip(headers, row))))
            except ValueError as error:
                raise ValueError(f"{sheet.title} row {number}: {error}") from error
    return tuple(scenarios)


def load_workbook_reports(path: str | Path) -> WorkbookReports:
    # Own the file handle so a partially consumed sheet cannot keep it locked
    # on Windows after a validation exception.
    with open(path, "rb") as source:
        workbook = load_workbook(source, read_only=True, data_only=True)
        try:
            reports = WorkbookReports(
                proposals=read_sheet(workbook["Relabel proposal"]),
                invented=read_sheet(workbook["New scenarios (draft)"]),
            )
        finally:
            workbook.close()
    ids = [row.scenario_id for row in (*reports.proposals, *reports.invented)]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique across both sheets")
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    args = parser.parse_args()
    reports = load_workbook_reports(args.workbook)
    for name, rows in (("proposals", reports.proposals), ("invented", reports.invented)):
        summary = {
            "rows": len(rows),
            "incident_groups": len({row.incident_id for row in rows}),
            "review_decisions": dict(Counter(row.review_decision or "unreviewed" for row in rows)),
        }
        print(name, json.dumps(summary))


if __name__ == "__main__":
    main()
