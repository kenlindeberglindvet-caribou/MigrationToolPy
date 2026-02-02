from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class TargetType(Enum):
    ELEMENT = "element"
    ATTRIBUTE = "attribute"


class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ErrorCategory(Enum):
    PARSE = "parse"
    VALIDATION = "validation"
    TRANSFORM = "transform"
    WRITE = "write"


@dataclass
class CsvSettings:
    delimiter: str = ","
    encoding: str = "UTF-8"
    has_header_row: bool = True
    quote_character: str = '"'
    trim_fields: bool = True


@dataclass
class XmlSettings:
    root_element: str = "Root"
    row_element: str = "Row"
    namespace: Optional[str] = None
    namespace_prefix: Optional[str] = None
    encoding: str = "UTF-8"
    indent_output: bool = True


@dataclass
class FieldMapping:
    source_column: str = ""
    target_path: str = ""
    target_type: TargetType = TargetType.ELEMENT
    transform: Optional[str] = None
    lookup_table_id: Optional[str] = None
    required: bool = False
    default_value: Optional[str] = None


@dataclass
class LookupTable:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    values: dict = field(default_factory=dict)
    default_value: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    modified_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class MappingConfig:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    csv_settings: CsvSettings = field(default_factory=CsvSettings)
    xml_settings: XmlSettings = field(default_factory=XmlSettings)
    fields: list = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    modified_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Job:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    mapping_id: str = ""
    mapping_name: str = ""
    input_file_path: str = ""
    output_file_path: str = ""
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    total_rows: int = 0
    processed_rows: int = 0
    successful_rows: int = 0
    failed_rows: int = 0
    batch_size: int = 1000
    error_message: Optional[str] = None


@dataclass
class ProcessingError:
    id: Optional[int] = None
    job_id: str = ""
    row_number: int = 0
    category: ErrorCategory = ErrorCategory.TRANSFORM
    message: str = ""
    field_name: Optional[str] = None
    raw_data: Optional[str] = None
    occurred_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class JobResult:
    job_id: str = ""
    success: bool = False
    total_rows: int = 0
    processed_rows: int = 0
    successful_rows: int = 0
    failed_rows: int = 0
    duration_seconds: float = 0.0
    error_message: Optional[str] = None
    output_file_path: str = ""


@dataclass
class MappingFilePair:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    mapping_id: str = ""
    mapping_name: str = ""
    input_filename: str = ""
    description: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    modified_at: datetime = field(default_factory=datetime.utcnow)
