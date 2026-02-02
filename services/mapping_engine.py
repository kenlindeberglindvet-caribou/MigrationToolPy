from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional

from models import FieldMapping, LookupTable, TargetType
from services.csv_reader import CsvRow


@dataclass
class MappingError:
    field_name: str
    message: str


@dataclass
class MappingResult:
    success: bool = True
    elements: Dict[str, Any] = field(default_factory=dict)
    attributes: Dict[str, str] = field(default_factory=dict)
    errors: List[MappingError] = field(default_factory=list)


class MappingEngine:
    def __init__(self, lookup_tables: List[LookupTable]):
        self.lookup_tables = {lt.id: lt for lt in lookup_tables}

    def apply_mappings(self, row: CsvRow, mappings: List[FieldMapping]) -> MappingResult:
        result = MappingResult()
        elements: Dict[str, Any] = {}
        attributes: Dict[str, str] = {}

        for mapping in mappings:
            try:
                source_value = row.values.get(mapping.source_column, '')

                if not source_value:
                    if mapping.required and not mapping.default_value:
                        result.errors.append(MappingError(
                            field_name=mapping.source_column,
                            message=f"Required field '{mapping.source_column}' is empty"
                        ))
                        continue
                    source_value = mapping.default_value or ''

                transformed_value = self._apply_transform(source_value, mapping)

                if mapping.target_type == TargetType.ATTRIBUTE:
                    attr_name = mapping.target_path.lstrip('@')
                    attributes[attr_name] = transformed_value
                else:
                    self._set_nested_element(elements, mapping.target_path, transformed_value)

            except Exception as e:
                result.errors.append(MappingError(
                    field_name=mapping.source_column,
                    message=str(e)
                ))

        result.elements = elements
        result.attributes = attributes
        result.success = len(result.errors) == 0

        return result

    def _apply_transform(self, value: str, mapping: FieldMapping) -> str:
        if not value:
            return value

        # Apply lookup if specified
        if mapping.lookup_table_id:
            value = self._apply_lookup(value, mapping.lookup_table_id)

        # Apply transform if specified
        if not mapping.transform:
            return value

        transform = mapping.transform.lower()

        if transform.startswith('date:'):
            date_format = mapping.transform[5:]
            return self._transform_date(value, date_format)

        if transform.startswith('number:'):
            number_format = mapping.transform[7:]
            return self._transform_number(value, number_format)

        if transform == 'uppercase':
            return value.upper()
        elif transform == 'lowercase':
            return value.lower()
        elif transform == 'trim':
            return value.strip()
        elif transform == 'capitalize':
            return value.title()

        return value

    def _apply_lookup(self, value: str, lookup_table_id: str) -> str:
        table = self.lookup_tables.get(lookup_table_id)
        if not table:
            raise ValueError(f"Lookup table '{lookup_table_id}' not found")

        if value in table.values:
            return table.values[value]

        return table.default_value if table.default_value else value

    def _transform_date(self, value: str, output_format: str) -> str:
        input_formats = [
            '%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y',
            '%Y-%m-%d %H:%M:%S', '%m/%d/%Y %H:%M:%S',
            '%Y%m%d', '%d-%m-%Y'
        ]

        # Convert .NET-style format to Python strftime format
        python_format = self._convert_date_format(output_format)

        for fmt in input_formats:
            try:
                dt = datetime.strptime(value, fmt)
                return dt.strftime(python_format)
            except ValueError:
                continue

        # Try generic parsing
        try:
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return dt.strftime(python_format)
        except ValueError:
            pass

        return value

    def _convert_date_format(self, format_str: str) -> str:
        """Convert .NET-style date format to Python strftime format."""
        replacements = [
            ('yyyy', '%Y'),
            ('yy', '%y'),
            ('MMMM', '%B'),
            ('MMM', '%b'),
            ('MM', '%m'),
            ('dddd', '%A'),
            ('ddd', '%a'),
            ('dd', '%d'),
            ('HH', '%H'),
            ('hh', '%I'),
            ('mm', '%M'),
            ('ss', '%S'),
            ('tt', '%p'),
            ('fff', '%f'),
        ]
        result = format_str
        for dotnet, python in replacements:
            result = result.replace(dotnet, python)
        return result

    def _transform_number(self, value: str, format_spec: str) -> str:
        try:
            num = float(value.replace(',', ''))

            if format_spec.upper() == 'N2' or format_spec == 'F2':
                return f"{num:,.2f}"
            elif format_spec.upper() == 'N0' or format_spec == 'F0':
                return f"{num:,.0f}"
            elif format_spec.upper() == 'N1' or format_spec == 'F1':
                return f"{num:,.1f}"
            else:
                return f"{num:{format_spec}}"
        except (ValueError, TypeError):
            return value

    def _set_nested_element(self, elements: Dict[str, Any], path: str, value: str) -> None:
        parts = path.split('/')
        current = elements

        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]

        current[parts[-1]] = value
