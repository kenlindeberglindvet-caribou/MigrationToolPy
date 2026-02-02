import os
from typing import List


class FileService:
    def __init__(self, input_directory: str, output_directory: str):
        self.input_directory = input_directory
        self.output_directory = output_directory
        os.makedirs(input_directory, exist_ok=True)
        os.makedirs(output_directory, exist_ok=True)

    def get_input_files(self) -> List[str]:
        files = [f for f in os.listdir(self.input_directory) if f.endswith('.csv')]
        return sorted(files)

    def get_output_files(self) -> List[str]:
        files = [f for f in os.listdir(self.output_directory) if f.endswith('.xml')]
        return sorted(files, key=lambda f: os.path.getmtime(os.path.join(self.output_directory, f)), reverse=True)

    def preview_csv(self, file_path: str, row_count: int = 10) -> List[str]:
        lines = []
        with open(file_path, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                if i >= row_count:
                    break
                lines.append(line.rstrip('\n\r'))
        return lines

    def get_csv_headers(self, file_path: str, delimiter: str = ',') -> List[str]:
        with open(file_path, 'r', encoding='utf-8') as f:
            header_line = f.readline().strip()

        if not header_line:
            return []

        return [h.strip().strip('"') for h in header_line.split(delimiter)]

    def get_file_row_count(self, file_path: str) -> int:
        count = 0
        with open(file_path, 'r', encoding='utf-8') as f:
            for _ in f:
                count += 1
        return max(0, count - 1)  # Subtract header row

    def file_exists(self, file_path: str) -> bool:
        return os.path.exists(file_path)

    def get_full_input_path(self, filename: str) -> str:
        return os.path.join(self.input_directory, filename)

    def get_full_output_path(self, filename: str) -> str:
        return os.path.join(self.output_directory, filename)
