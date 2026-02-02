import sqlite3
from datetime import datetime
from typing import List, Optional

from models import Job, JobStatus, ProcessingError, ErrorCategory


class JobStorage:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                mapping_id TEXT NOT NULL,
                mapping_name TEXT NOT NULL,
                input_file_path TEXT NOT NULL,
                output_file_path TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT,
                total_rows INTEGER DEFAULT 0,
                processed_rows INTEGER DEFAULT 0,
                successful_rows INTEGER DEFAULT 0,
                failed_rows INTEGER DEFAULT 0,
                batch_size INTEGER DEFAULT 1000,
                error_message TEXT
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS processing_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                row_number INTEGER NOT NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                field_name TEXT,
                raw_data TEXT,
                occurred_at TEXT NOT NULL,
                FOREIGN KEY (job_id) REFERENCES jobs(id)
            )
        ''')

        cursor.execute('CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_errors_job_id ON processing_errors(job_id)')

        conn.commit()
        conn.close()

    def get_all(self) -> List[Job]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM jobs ORDER BY created_at DESC')
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_job(row) for row in rows]

    def get_recent(self, count: int) -> List[Job]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?', (count,))
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_job(row) for row in rows]

    def get_by_id(self, id: str) -> Optional[Job]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM jobs WHERE id = ?', (id,))
        row = cursor.fetchone()
        conn.close()
        return self._row_to_job(row) if row else None

    def save(self, job: Job) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO jobs (id, mapping_id, mapping_name, input_file_path, output_file_path,
                            status, created_at, started_at, completed_at, total_rows,
                            processed_rows, successful_rows, failed_rows, batch_size, error_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            job.id, job.mapping_id, job.mapping_name, job.input_file_path, job.output_file_path,
            job.status.value, job.created_at.isoformat(),
            job.started_at.isoformat() if job.started_at else None,
            job.completed_at.isoformat() if job.completed_at else None,
            job.total_rows, job.processed_rows, job.successful_rows, job.failed_rows,
            job.batch_size, job.error_message
        ))
        conn.commit()
        conn.close()

    def update(self, job: Job) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE jobs SET mapping_id=?, mapping_name=?, input_file_path=?, output_file_path=?,
                          status=?, started_at=?, completed_at=?, total_rows=?,
                          processed_rows=?, successful_rows=?, failed_rows=?, batch_size=?, error_message=?
            WHERE id=?
        ''', (
            job.mapping_id, job.mapping_name, job.input_file_path, job.output_file_path,
            job.status.value,
            job.started_at.isoformat() if job.started_at else None,
            job.completed_at.isoformat() if job.completed_at else None,
            job.total_rows, job.processed_rows, job.successful_rows, job.failed_rows,
            job.batch_size, job.error_message, job.id
        ))
        conn.commit()
        conn.close()

    def delete(self, id: str) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM processing_errors WHERE job_id = ?', (id,))
        cursor.execute('DELETE FROM jobs WHERE id = ?', (id,))
        conn.commit()
        conn.close()

    def add_error(self, error: ProcessingError) -> None:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO processing_errors (job_id, row_number, category, message, field_name, raw_data, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            error.job_id, error.row_number, error.category.value, error.message,
            error.field_name, error.raw_data, error.occurred_at.isoformat()
        ))
        conn.commit()
        conn.close()

    def get_errors(self, job_id: str, category: Optional[ErrorCategory] = None,
                   skip: int = 0, take: int = 1000) -> List[ProcessingError]:
        conn = self._get_connection()
        cursor = conn.cursor()

        if category:
            cursor.execute('''
                SELECT * FROM processing_errors WHERE job_id = ? AND category = ?
                ORDER BY row_number LIMIT ? OFFSET ?
            ''', (job_id, category.value, take, skip))
        else:
            cursor.execute('''
                SELECT * FROM processing_errors WHERE job_id = ?
                ORDER BY row_number LIMIT ? OFFSET ?
            ''', (job_id, take, skip))

        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_error(row) for row in rows]

    def get_error_count(self, job_id: str) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM processing_errors WHERE job_id = ?', (job_id,))
        count = cursor.fetchone()[0]
        conn.close()
        return count

    def _row_to_job(self, row) -> Job:
        return Job(
            id=row['id'],
            mapping_id=row['mapping_id'],
            mapping_name=row['mapping_name'],
            input_file_path=row['input_file_path'],
            output_file_path=row['output_file_path'],
            status=JobStatus(row['status']),
            created_at=datetime.fromisoformat(row['created_at']),
            started_at=datetime.fromisoformat(row['started_at']) if row['started_at'] else None,
            completed_at=datetime.fromisoformat(row['completed_at']) if row['completed_at'] else None,
            total_rows=row['total_rows'],
            processed_rows=row['processed_rows'],
            successful_rows=row['successful_rows'],
            failed_rows=row['failed_rows'],
            batch_size=row['batch_size'],
            error_message=row['error_message']
        )

    def _row_to_error(self, row) -> ProcessingError:
        return ProcessingError(
            id=row['id'],
            job_id=row['job_id'],
            row_number=row['row_number'],
            category=ErrorCategory(row['category']),
            message=row['message'],
            field_name=row['field_name'],
            raw_data=row['raw_data'],
            occurred_at=datetime.fromisoformat(row['occurred_at'])
        )
