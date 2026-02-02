import csv
from dataclasses import dataclass
from typing import Generator, List, Dict, Optional

from models import CsvSettings


@dataclass
class CsvRow:
    row_number: int
    values: Dict[str, str]
    raw_record: str


class CsvReader:
    def read_rows(self, file_path: str, settings: CsvSettings) -> Generator[CsvRow, None, None]:
        with open(file_path, 'r', encoding=settings.encoding, newline='') as f:
            # Read raw lines for raw_record
            f.seek(0)
            raw_lines = f.readlines()

            f.seek(0)
            reader = csv.reader(
                f,
                delimiter=settings.delimiter,
                quotechar=settings.quote_character if settings.quote_character else '"'
            )

            headers: Optional[List[str]] = None
            if settings.has_header_row:
                headers = next(reader)
                if settings.trim_fields:
                    headers = [h.strip() for h in headers]

            row_number = 0
            for i, row in enumerate(reader):
                row_number += 1
                raw_idx = i + 1 if settings.has_header_row else i
                raw_record = raw_lines[raw_idx].rstrip('\n\r') if raw_idx < len(raw_lines) else ''

                values = {}
                if headers:
                    for j, header in enumerate(headers):
                        value = row[j] if j < len(row) else ''
                        if settings.trim_fields:
                            value = value.strip()
                        values[header] = value
                else:
                    for j, value in enumerate(row):
                        if settings.trim_fields:
                            value = value.strip()
                        values[f'Column{j}'] = value

                yield CsvRow(row_number=row_number, values=values, raw_record=raw_record)

    def get_headers(self, file_path: str, settings: CsvSettings) -> List[str]:
        with open(file_path, 'r', encoding=settings.encoding, newline='') as f:
            reader = csv.reader(
                f,
                delimiter=settings.delimiter,
                quotechar=settings.quote_character if settings.quote_character else '"'
            )

            if settings.has_header_row:
                headers = next(reader)
                if settings.trim_fields:
                    headers = [h.strip() for h in headers]
                return headers

            # If no header, read first row to get column count
            first_row = next(reader, None)
            if first_row:
                return [f'Column{i}' for i in range(len(first_row))]

            return []

    def count_rows(self, file_path: str, settings: CsvSettings) -> int:
        count = 0
        with open(file_path, 'r', encoding=settings.encoding) as f:
            for _ in f:
                count += 1

        if settings.has_header_row:
            count -= 1

        return max(0, count)
