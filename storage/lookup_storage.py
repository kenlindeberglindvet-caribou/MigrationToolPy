import json
import os
from datetime import datetime
from typing import List, Optional

from models import LookupTable


class LookupStorage:
    def __init__(self, lookups_directory: str):
        self.lookups_directory = lookups_directory
        os.makedirs(lookups_directory, exist_ok=True)

    def get_all(self) -> List[LookupTable]:
        lookups = []
        for filename in os.listdir(self.lookups_directory):
            if filename.endswith('.json'):
                try:
                    lookup = self.get_by_id(filename[:-5])
                    if lookup:
                        lookups.append(lookup)
                except Exception:
                    pass
        return sorted(lookups, key=lambda l: l.name)

    def get_by_id(self, id: str) -> Optional[LookupTable]:
        filepath = os.path.join(self.lookups_directory, f"{id}.json")
        if not os.path.exists(filepath):
            return None

        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return LookupTable(
            id=data.get('id', ''),
            name=data.get('name', ''),
            description=data.get('description', ''),
            values=data.get('values', {}),
            default_value=data.get('defaultValue'),
            created_at=datetime.fromisoformat(data['createdAt'].replace('Z', '+00:00')) if data.get('createdAt') else datetime.utcnow(),
            modified_at=datetime.fromisoformat(data['modifiedAt'].replace('Z', '+00:00')) if data.get('modifiedAt') else datetime.utcnow()
        )

    def save(self, lookup: LookupTable) -> None:
        lookup.modified_at = datetime.utcnow()
        filepath = os.path.join(self.lookups_directory, f"{lookup.id}.json")

        data = {
            'id': lookup.id,
            'name': lookup.name,
            'description': lookup.description,
            'values': lookup.values,
            'defaultValue': lookup.default_value,
            'createdAt': lookup.created_at.isoformat() + 'Z',
            'modifiedAt': lookup.modified_at.isoformat() + 'Z'
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

    def delete(self, id: str) -> None:
        filepath = os.path.join(self.lookups_directory, f"{id}.json")
        if os.path.exists(filepath):
            os.remove(filepath)
