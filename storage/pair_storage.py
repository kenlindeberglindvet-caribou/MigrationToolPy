import json
import os
from datetime import datetime
from typing import List, Optional

from models import MappingFilePair


class PairStorage:
    def __init__(self, data_directory: str):
        self.data_directory = data_directory
        self.pairs_file = os.path.join(data_directory, 'mapping_file_pairs.json')
        os.makedirs(data_directory, exist_ok=True)

    def get_all(self) -> List[MappingFilePair]:
        if not os.path.exists(self.pairs_file):
            return []

        try:
            with open(self.pairs_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            pairs = [self._from_dict(p) for p in data.get('pairs', [])]
            return sorted(pairs, key=lambda p: p.name.lower())
        except Exception:
            return []

    def get_by_id(self, id: str) -> Optional[MappingFilePair]:
        pairs = self.get_all()
        for pair in pairs:
            if pair.id == id:
                return pair
        return None

    def save(self, pair: MappingFilePair) -> None:
        pair.modified_at = datetime.utcnow()
        pairs = self.get_all()

        # Update existing or add new
        found = False
        for i, p in enumerate(pairs):
            if p.id == pair.id:
                pairs[i] = pair
                found = True
                break

        if not found:
            pairs.append(pair)

        self._save_all(pairs)

    def delete(self, id: str) -> None:
        pairs = [p for p in self.get_all() if p.id != id]
        self._save_all(pairs)

    def _save_all(self, pairs: List[MappingFilePair]) -> None:
        data = {'pairs': [self._to_dict(p) for p in pairs]}
        with open(self.pairs_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

    def _parse_datetime(self, value: str) -> datetime:
        """Parse ISO datetime string, handling various formats."""
        if not value:
            return datetime.utcnow()
        # Remove trailing Z and any existing timezone for consistent parsing
        value = value.rstrip('Z')
        if value.endswith('+00:00'):
            value = value[:-6]
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return datetime.utcnow()

    def _from_dict(self, data: dict) -> MappingFilePair:
        return MappingFilePair(
            id=data.get('id', ''),
            name=data.get('name', ''),
            mapping_id=data.get('mappingId', ''),
            mapping_name=data.get('mappingName', ''),
            input_filename=data.get('inputFilename', ''),
            description=data.get('description', ''),
            created_at=self._parse_datetime(data.get('createdAt', '')),
            modified_at=self._parse_datetime(data.get('modifiedAt', ''))
        )

    def _to_dict(self, pair: MappingFilePair) -> dict:
        return {
            'id': pair.id,
            'name': pair.name,
            'mappingId': pair.mapping_id,
            'mappingName': pair.mapping_name,
            'inputFilename': pair.input_filename,
            'description': pair.description,
            'createdAt': pair.created_at.isoformat() + 'Z',
            'modifiedAt': pair.modified_at.isoformat() + 'Z'
        }
