CSV to XML Migration Tool
=========================

A web-based tool for transforming CSV files to XML with configurable field mappings,
lookup tables, and reconciliation features.


REQUIREMENTS
------------
- Python 3.10 or higher
- Flask (installed automatically by run script)


QUICK START
-----------
Windows:
  1. Double-click run.bat
  2. Open http://localhost:5000 in your browser

Linux/Mac:
  1. Run: chmod +x run.sh && ./run.sh
  2. Open http://localhost:5000 in your browser

Manual:
  1. Install Flask: pip install flask
  2. Run: python app.py
  3. Open http://localhost:5000 in your browser


FOLDER STRUCTURE
----------------
MigrationToolPy/
  app.py              - Main application
  models.py           - Data models
  requirements.txt    - Python dependencies
  run.bat             - Windows launcher
  run.sh              - Linux/Mac launcher

  data/
    input/            - Place source CSV files here
    output/           - Generated XML files appear here
    mappings/         - Mapping configuration files (JSON)
    lookups/          - Lookup table files (JSON)
    jobs.db           - Job history database (SQLite)
    settings.json     - Application settings

  services/           - Business logic
  storage/            - Data persistence
  templates/          - HTML templates


FEATURES
--------
- Define field mappings from CSV columns to XML elements/attributes
- Apply transformations: uppercase, lowercase, date formatting, number formatting
- Use lookup tables to translate values (e.g., country codes to names)
- Process multiple files in a single batch
- Track job progress and errors
- Compare results with external CSV files for reconciliation
- Configure custom input/output directories


PORTABILITY
-----------
This application is fully portable. You can:
- Copy the entire MigrationToolPy folder to another location
- Move it to another computer
- All paths are relative to the application folder
- Settings are stored in data/settings.json


SAMPLE DATA
-----------
The tool includes sample files to get started:
- data/input/sample_customers.csv - Customer data
- data/input/sample_products.csv - Product data
- data/mappings/*.json - Sample mapping configurations
- data/lookups/*.json - Sample lookup tables (country codes, product status)


LICENSE
-------
This tool was created for migration and data transformation purposes.
