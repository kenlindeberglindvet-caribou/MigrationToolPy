import json
import os
from datetime import datetime
from typing import List, Optional

from models import MappingConfig, CsvSettings, XmlSettings, FieldMapping, TargetType


class MappingStorage:
    def __init__(self, mappings_directory: str):
        self.mappings_directory = mappings_directory
        os.makedirs(mappings_directory, exist_ok=True)

    def get_all(self) -> List[MappingConfig]:
        mappings = []
        for filename in os.listdir(self.mappings_directory):
            if filename.endswith('.json'):
                try:
                    mapping = self.get_by_id(filename[:-5])
                    if mapping:
                        mappings.append(mapping)
                except Exception:
                    pass
        return sorted(mappings, key=lambda m: m.modified_at, reverse=True)

    def get_by_id(self, id: str) -> Optional[MappingConfig]:
        filepath = os.path.join(self.mappings_directory, f"{id}.json")
        if not os.path.exists(filepath):
            return None

        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return self._from_dict(data)

    def save(self, config: MappingConfig) -> None:
        config.modified_at = datetime.utcnow()
        filepath = os.path.join(self.mappings_directory, f"{config.id}.json")

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self._to_dict(config), f, indent=2, default=str)

    def delete(self, id: str) -> None:
        filepath = os.path.join(self.mappings_directory, f"{id}.json")
        if os.path.exists(filepath):
            os.remove(filepath)

    def _from_dict(self, data: dict) -> MappingConfig:
        csv_data = data.get('csvSettings', {})
        csv_settings = CsvSettings(
            delimiter=csv_data.get('delimiter', ','),
            encoding=csv_data.get('encoding', 'UTF-8'),
            has_header_row=csv_data.get('hasHeaderRow', True),
            quote_character=csv_data.get('quoteCharacter', '"'),
            trim_fields=csv_data.get('trimFields', True)
        )

        xml_data = data.get('xmlSettings', {})
        xml_settings = XmlSettings(
            root_element=xml_data.get('rootElement', 'Root'),
            row_element=xml_data.get('rowElement', 'Row'),
            namespace=xml_data.get('namespace'),
            namespace_prefix=xml_data.get('namespacePrefix'),
            encoding=xml_data.get('encoding', 'UTF-8'),
            indent_output=xml_data.get('indentOutput', True)
        )

        fields = []
        for field_data in data.get('fields', []):
            target_type_str = field_data.get('targetType', 'element')
            target_type = TargetType(target_type_str.lower() if target_type_str else 'element')

            fields.append(FieldMapping(
                source_column=field_data.get('sourceColumn', ''),
                target_path=field_data.get('targetPath', ''),
                target_type=target_type,
                transform=field_data.get('transform'),
                lookup_table_id=field_data.get('lookupTableId'),
                required=field_data.get('required', False),
                default_value=field_data.get('defaultValue')
            ))

        return MappingConfig(
            id=data.get('id', ''),
            name=data.get('name', ''),
            description=data.get('description', ''),
            csv_settings=csv_settings,
            xml_settings=xml_settings,
            fields=fields,
            created_at=datetime.fromisoformat(data['createdAt'].replace('Z', '+00:00')) if data.get('createdAt') else datetime.utcnow(),
            modified_at=datetime.fromisoformat(data['modifiedAt'].replace('Z', '+00:00')) if data.get('modifiedAt') else datetime.utcnow()
        )

    def _to_dict(self, config: MappingConfig) -> dict:
        return {
            'id': config.id,
            'name': config.name,
            'description': config.description,
            'csvSettings': {
                'delimiter': config.csv_settings.delimiter,
                'encoding': config.csv_settings.encoding,
                'hasHeaderRow': config.csv_settings.has_header_row,
                'quoteCharacter': config.csv_settings.quote_character,
                'trimFields': config.csv_settings.trim_fields
            },
            'xmlSettings': {
                'rootElement': config.xml_settings.root_element,
                'rowElement': config.xml_settings.row_element,
                'namespace': config.xml_settings.namespace,
                'namespacePrefix': config.xml_settings.namespace_prefix,
                'encoding': config.xml_settings.encoding,
                'indentOutput': config.xml_settings.indent_output
            },
            'fields': [
                {
                    'sourceColumn': f.source_column,
                    'targetPath': f.target_path,
                    'targetType': f.target_type.value,
                    'transform': f.transform,
                    'lookupTableId': f.lookup_table_id,
                    'required': f.required,
                    'defaultValue': f.default_value
                }
                for f in config.fields
            ],
            'lookupTables': [],
            'createdAt': config.created_at.isoformat() + 'Z',
            'modifiedAt': config.modified_at.isoformat() + 'Z'
        }
