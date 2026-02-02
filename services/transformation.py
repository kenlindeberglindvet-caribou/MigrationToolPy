from datetime import datetime
from typing import Callable, Optional

from models import Job, JobStatus, JobResult, MappingConfig, ProcessingError, ErrorCategory
from storage import JobStorage, LookupStorage
from services.csv_reader import CsvReader
from services.xml_writer import XmlWriter
from services.mapping_engine import MappingEngine


class TransformationService:
    def __init__(self, job_storage: JobStorage, lookup_storage: LookupStorage):
        self.job_storage = job_storage
        self.lookup_storage = lookup_storage
        self.csv_reader = CsvReader()

    def execute(self, job: Job, mapping: MappingConfig,
                progress_callback: Optional[Callable[[Job], None]] = None) -> JobResult:
        start_time = datetime.utcnow()
        job.status = JobStatus.RUNNING
        job.started_at = start_time
        self.job_storage.update(job)

        result = JobResult(job_id=job.id, output_file_path=job.output_file_path)

        try:
            # Count total rows
            job.total_rows = self.csv_reader.count_rows(job.input_file_path, mapping.csv_settings)
            self.job_storage.update(job)

            # Load lookup tables
            lookup_table_ids = set(
                f.lookup_table_id for f in mapping.fields
                if f.lookup_table_id
            )
            lookup_tables = []
            for lt_id in lookup_table_ids:
                lt = self.lookup_storage.get_by_id(lt_id)
                if lt:
                    lookup_tables.append(lt)

            # Initialize services
            mapping_engine = MappingEngine(lookup_tables)
            xml_writer = XmlWriter(mapping.xml_settings)
            xml_writer.initialize(job.output_file_path)

            processed_rows = 0
            successful_rows = 0
            failed_rows = 0

            # Process rows
            for row in self.csv_reader.read_rows(job.input_file_path, mapping.csv_settings):
                try:
                    mapping_result = mapping_engine.apply_mappings(row, mapping.fields)

                    if mapping_result.success:
                        xml_writer.write_row(mapping_result.elements, mapping_result.attributes)
                        successful_rows += 1
                    else:
                        failed_rows += 1
                        for error in mapping_result.errors:
                            self.job_storage.add_error(ProcessingError(
                                job_id=job.id,
                                row_number=row.row_number,
                                category=ErrorCategory.TRANSFORM,
                                message=error.message,
                                field_name=error.field_name,
                                raw_data=row.raw_record
                            ))

                except Exception as e:
                    failed_rows += 1
                    self.job_storage.add_error(ProcessingError(
                        job_id=job.id,
                        row_number=row.row_number,
                        category=ErrorCategory.TRANSFORM,
                        message=str(e),
                        raw_data=row.raw_record
                    ))

                processed_rows += 1

                # Report progress periodically
                if processed_rows % job.batch_size == 0:
                    job.processed_rows = processed_rows
                    job.successful_rows = successful_rows
                    job.failed_rows = failed_rows
                    self.job_storage.update(job)
                    if progress_callback:
                        progress_callback(job)

            # Finalize XML
            xml_writer.finalize()

            # Update final job status
            job.processed_rows = processed_rows
            job.successful_rows = successful_rows
            job.failed_rows = failed_rows
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            self.job_storage.update(job)

            result.success = True
            result.total_rows = job.total_rows
            result.processed_rows = processed_rows
            result.successful_rows = successful_rows
            result.failed_rows = failed_rows
            result.duration_seconds = (job.completed_at - start_time).total_seconds()

            if progress_callback:
                progress_callback(job)

        except Exception as e:
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.utcnow()
            self.job_storage.update(job)

            result.success = False
            result.error_message = str(e)

        result.duration_seconds = (datetime.utcnow() - start_time).total_seconds()
        return result
