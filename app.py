import os
import json
import csv
import threading
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify

from models import Job, JobStatus, MappingConfig, LookupTable, FieldMapping, TargetType, CsvSettings, XmlSettings, MappingFilePair
from storage import MappingStorage, LookupStorage, JobStorage, FileService, PairStorage
from services import TransformationService

app = Flask(__name__)
app.secret_key = 'migration-tool-secret-key'

# Base directory - where app.py is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Data directory within the project (portable)
DATA_DIR = os.path.join(BASE_DIR, 'data')
SETTINGS_FILE = os.path.join(DATA_DIR, 'settings.json')


def get_default_settings():
    """Get default settings with paths relative to the app location."""
    return {
        'input_dir': os.path.join(DATA_DIR, 'input'),
        'output_dir': os.path.join(DATA_DIR, 'output'),
        'mappings_dir': os.path.join(DATA_DIR, 'mappings'),
        'lookups_dir': os.path.join(DATA_DIR, 'lookups'),
    }


def load_settings():
    """Load settings, converting relative paths to absolute based on current location."""
    defaults = get_default_settings()

    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r') as f:
                saved = json.load(f)

            # If saved paths are relative (start with 'data/'), convert to absolute
            for key in ['input_dir', 'output_dir', 'mappings_dir', 'lookups_dir']:
                if key in saved:
                    path = saved[key]
                    # Check if it's a relative path marker
                    if path.startswith('data/') or path.startswith('data\\'):
                        saved[key] = os.path.join(BASE_DIR, path)
                    elif not os.path.isabs(path):
                        saved[key] = os.path.join(BASE_DIR, path)

            return {**defaults, **saved}
        except Exception:
            pass

    return defaults


def save_settings(settings):
    """Save settings, storing paths as relative when within the project directory."""
    to_save = {}

    for key, path in settings.items():
        # Convert absolute paths within project to relative
        if path.startswith(BASE_DIR):
            rel_path = os.path.relpath(path, BASE_DIR)
            to_save[key] = rel_path
        else:
            to_save[key] = path

    os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
    with open(SETTINGS_FILE, 'w') as f:
        json.dump(to_save, f, indent=2)


def ensure_directories():
    """Ensure all required directories exist."""
    settings = load_settings()
    for key in ['input_dir', 'output_dir', 'mappings_dir', 'lookups_dir']:
        path = settings.get(key)
        if path:
            os.makedirs(path, exist_ok=True)


def get_storage():
    """Get storage instances with current settings."""
    settings = load_settings()
    mapping_storage = MappingStorage(settings['mappings_dir'])
    lookup_storage = LookupStorage(settings['lookups_dir'])
    db_path = os.path.join(DATA_DIR, 'jobs.db')
    job_storage = JobStorage(db_path)
    file_service = FileService(settings['input_dir'], settings['output_dir'])
    pair_storage = PairStorage(DATA_DIR)
    return mapping_storage, lookup_storage, job_storage, file_service, pair_storage


# Background job tracking
running_jobs = {}


def run_job_async(job_id: str):
    """Run a transformation job in a background thread."""
    mapping_storage, lookup_storage, job_storage, file_service, _ = get_storage()

    job = job_storage.get_by_id(job_id)
    if not job:
        return

    mapping = mapping_storage.get_by_id(job.mapping_id)
    if not mapping:
        job.status = JobStatus.FAILED
        job.error_message = "Mapping not found"
        job_storage.update(job)
        return

    transform_service = TransformationService(job_storage, lookup_storage)
    transform_service.execute(job, mapping)


# ============ Dashboard ============
@app.route('/')
def index():
    mapping_storage, lookup_storage, job_storage, file_service, pair_storage = get_storage()

    mappings = mapping_storage.get_all()
    jobs = job_storage.get_recent(5)
    input_files = file_service.get_input_files()
    pairs = pair_storage.get_all()

    completed_jobs = len([j for j in job_storage.get_all() if j.status == JobStatus.COMPLETED])
    failed_jobs = len([j for j in job_storage.get_all() if j.status == JobStatus.FAILED])

    return render_template('index.html',
                           mappings=mappings,
                           jobs=jobs,
                           pairs=pairs,
                           mapping_count=len(mappings),
                           pair_count=len(pairs),
                           completed_job_count=completed_jobs,
                           failed_job_count=failed_jobs,
                           input_file_count=len(input_files))


# ============ Mappings ============
@app.route('/mappings')
def mappings_list():
    mapping_storage, _, _, _, _ = get_storage()
    mappings = mapping_storage.get_all()
    return render_template('mappings/list.html', mappings=mappings)


@app.route('/mappings/new', methods=['GET', 'POST'])
@app.route('/mappings/edit/<id>', methods=['GET', 'POST'])
def mappings_editor(id=None):
    mapping_storage, lookup_storage, _, file_service, _ = get_storage()

    mapping = None
    if id:
        mapping = mapping_storage.get_by_id(id)

    if request.method == 'POST':
        if not mapping:
            mapping = MappingConfig()

        mapping.name = request.form.get('name', '')
        mapping.description = request.form.get('description', '')

        # CSV Settings
        mapping.csv_settings.delimiter = request.form.get('delimiter', ',')
        mapping.csv_settings.encoding = request.form.get('csv_encoding', 'UTF-8')
        mapping.csv_settings.has_header_row = request.form.get('has_header') == 'on'
        mapping.csv_settings.trim_fields = request.form.get('trim_fields') == 'on'

        # XML Settings
        mapping.xml_settings.root_element = request.form.get('root_element', 'Root')
        mapping.xml_settings.row_element = request.form.get('row_element', 'Row')
        mapping.xml_settings.namespace = request.form.get('namespace') or None
        mapping.xml_settings.namespace_prefix = request.form.get('namespace_prefix') or None
        mapping.xml_settings.indent_output = request.form.get('indent_output') == 'on'

        # Fields
        mapping.fields = []
        field_count = int(request.form.get('field_count', 0))
        for i in range(field_count):
            source = request.form.get(f'field_{i}_source', '')
            if source:
                mapping.fields.append(FieldMapping(
                    source_column=source,
                    target_path=request.form.get(f'field_{i}_target', ''),
                    target_type=TargetType(request.form.get(f'field_{i}_type', 'element')),
                    transform=request.form.get(f'field_{i}_transform') or None,
                    lookup_table_id=request.form.get(f'field_{i}_lookup') or None,
                    required=request.form.get(f'field_{i}_required') == 'on',
                    default_value=request.form.get(f'field_{i}_default') or None
                ))

        if not mapping.name:
            flash('Name is required', 'error')
        elif not mapping.fields:
            flash('At least one field mapping is required', 'error')
        else:
            mapping_storage.save(mapping)
            flash('Mapping saved successfully', 'success')
            return redirect(url_for('mappings_list'))

    input_files = file_service.get_input_files()
    lookups = lookup_storage.get_all()
    csv_headers = []

    return render_template('mappings/editor.html',
                           mapping=mapping,
                           input_files=input_files,
                           lookups=lookups,
                           csv_headers=csv_headers)


@app.route('/mappings/delete/<id>', methods=['POST'])
def mappings_delete(id):
    mapping_storage, _, _, _, _ = get_storage()
    mapping_storage.delete(id)
    flash('Mapping deleted', 'success')
    return redirect(url_for('mappings_list'))


@app.route('/api/csv-headers')
def api_csv_headers():
    _, _, _, file_service, _ = get_storage()
    filename = request.args.get('file')
    delimiter = request.args.get('delimiter', ',')
    if filename:
        filepath = file_service.get_full_input_path(filename)
        if file_service.file_exists(filepath):
            headers = file_service.get_csv_headers(filepath, delimiter)
            return jsonify(headers)
    return jsonify([])


# ============ Lookups ============
@app.route('/lookups')
def lookups_list():
    _, lookup_storage, _, _, _ = get_storage()
    lookups = lookup_storage.get_all()
    return render_template('lookups/list.html', lookups=lookups)


@app.route('/lookups/new', methods=['GET', 'POST'])
@app.route('/lookups/edit/<id>', methods=['GET', 'POST'])
def lookups_editor(id=None):
    _, lookup_storage, _, _, _ = get_storage()

    lookup = None
    if id:
        lookup = lookup_storage.get_by_id(id)

    if request.method == 'POST':
        if not lookup:
            lookup = LookupTable()

        lookup.name = request.form.get('name', '')
        lookup.description = request.form.get('description', '')
        lookup.default_value = request.form.get('default_value') or None

        # Parse values
        lookup.values = {}
        entry_count = int(request.form.get('entry_count', 0))
        for i in range(entry_count):
            key = request.form.get(f'entry_{i}_key', '').strip()
            value = request.form.get(f'entry_{i}_value', '').strip()
            if key:
                lookup.values[key] = value

        if not lookup.name:
            flash('Name is required', 'error')
        else:
            lookup_storage.save(lookup)
            flash('Lookup table saved successfully', 'success')
            return redirect(url_for('lookups_list'))

    return render_template('lookups/editor.html', lookup=lookup)


@app.route('/lookups/delete/<id>', methods=['POST'])
def lookups_delete(id):
    _, lookup_storage, _, _, _ = get_storage()
    lookup_storage.delete(id)
    flash('Lookup table deleted', 'success')
    return redirect(url_for('lookups_list'))


# ============ Mapping-File Pairs ============
@app.route('/pairs')
def pairs_list():
    mapping_storage, _, _, file_service, pair_storage = get_storage()
    pairs = pair_storage.get_all()
    mappings = {m.id: m.name for m in mapping_storage.get_all()}
    input_files = file_service.get_input_files()
    return render_template('pairs/list.html', pairs=pairs, mappings=mappings, input_files=input_files)


@app.route('/pairs/new', methods=['GET', 'POST'])
@app.route('/pairs/edit/<id>', methods=['GET', 'POST'])
def pairs_editor(id=None):
    mapping_storage, _, _, file_service, pair_storage = get_storage()

    pair = None
    if id:
        pair = pair_storage.get_by_id(id)

    if request.method == 'POST':
        if not pair:
            pair = MappingFilePair()

        pair.name = request.form.get('name', '').strip()
        pair.mapping_id = request.form.get('mapping_id', '')
        pair.input_filename = request.form.get('input_filename', '')
        pair.description = request.form.get('description', '').strip()

        # Get mapping name for display
        mapping = mapping_storage.get_by_id(pair.mapping_id) if pair.mapping_id else None
        pair.mapping_name = mapping.name if mapping else ''

        if not pair.name:
            flash('Name is required', 'error')
        elif not pair.mapping_id:
            flash('Please select a mapping', 'error')
        elif not pair.input_filename:
            flash('Please select an input file', 'error')
        else:
            pair_storage.save(pair)
            flash('Mapping-file pair saved successfully', 'success')
            return redirect(url_for('pairs_list'))

    mappings = mapping_storage.get_all()
    input_files = file_service.get_input_files()

    return render_template('pairs/editor.html', pair=pair, mappings=mappings, input_files=input_files)


@app.route('/pairs/delete/<id>', methods=['POST'])
def pairs_delete(id):
    _, _, _, _, pair_storage = get_storage()
    pair_storage.delete(id)
    flash('Mapping-file pair deleted', 'success')
    return redirect(url_for('pairs_list'))


# ============ Jobs ============
@app.route('/jobs')
def jobs_list():
    _, _, job_storage, _, _ = get_storage()
    jobs = job_storage.get_all()
    return render_template('jobs/list.html', jobs=jobs, JobStatus=JobStatus)


@app.route('/jobs/new', methods=['GET', 'POST'])
def jobs_new():
    mapping_storage, _, job_storage, file_service, pair_storage = get_storage()

    if request.method == 'POST':
        pair_ids = request.form.getlist('pair_ids')
        output_prefix = request.form.get('output_prefix', '').strip()
        batch_size = int(request.form.get('batch_size', 1000))

        # Check if using configured pairs or manual selection
        if pair_ids:
            # Using configured mapping-file pairs
            created_jobs = []
            for pair_id in pair_ids:
                pair = pair_storage.get_by_id(pair_id)
                if not pair:
                    continue

                mapping = mapping_storage.get_by_id(pair.mapping_id)
                if not mapping:
                    flash(f'Mapping not found for pair: {pair.name}', 'error')
                    continue

                input_path = file_service.get_full_input_path(pair.input_filename)
                if not file_service.file_exists(input_path):
                    flash(f'Input file not found: {pair.input_filename}', 'error')
                    continue

                # Generate output name
                if output_prefix:
                    if len(pair_ids) > 1:
                        base_name = os.path.splitext(pair.input_filename)[0]
                        output_name = f"{output_prefix}_{base_name}"
                    else:
                        output_name = output_prefix
                else:
                    output_name = os.path.splitext(pair.input_filename)[0] + '_' + datetime.now().strftime('%Y%m%d_%H%M%S')

                output_path = file_service.get_full_output_path(output_name + '.xml')

                job = Job(
                    mapping_id=mapping.id,
                    mapping_name=mapping.name,
                    input_file_path=input_path,
                    output_file_path=output_path,
                    batch_size=batch_size
                )
                job_storage.save(job)
                created_jobs.append(job)

                # Start job in background
                thread = threading.Thread(target=run_job_async, args=(job.id,))
                thread.start()
                running_jobs[job.id] = thread

            if not created_jobs:
                flash('No valid pairs selected', 'error')
            elif len(created_jobs) == 1:
                flash('Job started', 'success')
                return redirect(url_for('jobs_details', id=created_jobs[0].id))
            else:
                flash(f'{len(created_jobs)} jobs started', 'success')
                return redirect(url_for('jobs_list'))
        else:
            # Manual selection fallback
            mapping_id = request.form.get('mapping_id')
            input_files = request.form.getlist('input_files')

            mapping = mapping_storage.get_by_id(mapping_id) if mapping_id else None
            if not mapping:
                flash('Please select configured pairs or a mapping with input files', 'error')
            elif not input_files:
                flash('Please select at least one input file', 'error')
            else:
                created_jobs = []
                for input_file in input_files:
                    input_path = file_service.get_full_input_path(input_file)

                    # Generate output name
                    if output_prefix:
                        if len(input_files) > 1:
                            base_name = os.path.splitext(input_file)[0]
                            output_name = f"{output_prefix}_{base_name}"
                        else:
                            output_name = output_prefix
                    else:
                        output_name = os.path.splitext(input_file)[0] + '_' + datetime.now().strftime('%Y%m%d_%H%M%S')

                    output_path = file_service.get_full_output_path(output_name + '.xml')

                    job = Job(
                        mapping_id=mapping.id,
                        mapping_name=mapping.name,
                        input_file_path=input_path,
                        output_file_path=output_path,
                        batch_size=batch_size
                    )
                    job_storage.save(job)
                    created_jobs.append(job)

                    # Start job in background
                    thread = threading.Thread(target=run_job_async, args=(job.id,))
                    thread.start()
                    running_jobs[job.id] = thread

                if len(created_jobs) == 1:
                    flash('Job started', 'success')
                    return redirect(url_for('jobs_details', id=created_jobs[0].id))
                else:
                    flash(f'{len(created_jobs)} jobs started', 'success')
                    return redirect(url_for('jobs_list'))

    mappings = mapping_storage.get_all()
    input_files = file_service.get_input_files()
    pairs = pair_storage.get_all()
    selected_mapping_id = request.args.get('mapping_id')

    return render_template('jobs/new.html',
                           mappings=mappings,
                           input_files=input_files,
                           pairs=pairs,
                           selected_mapping_id=selected_mapping_id)


@app.route('/jobs/<id>')
def jobs_details(id):
    _, _, job_storage, _, _ = get_storage()
    job = job_storage.get_by_id(id)
    if not job:
        flash('Job not found', 'error')
        return redirect(url_for('jobs_list'))

    errors = job_storage.get_errors(id, take=50)
    return render_template('jobs/details.html', job=job, errors=errors, JobStatus=JobStatus)


@app.route('/jobs/delete/<id>', methods=['POST'])
def jobs_delete(id):
    _, _, job_storage, _, _ = get_storage()
    job_storage.delete(id)
    flash('Job deleted', 'success')
    return redirect(url_for('jobs_list'))


@app.route('/api/job/<id>')
def api_job_status(id):
    _, _, job_storage, _, _ = get_storage()
    job = job_storage.get_by_id(id)
    if job:
        return jsonify({
            'id': job.id,
            'status': job.status.value,
            'total_rows': job.total_rows,
            'processed_rows': job.processed_rows,
            'successful_rows': job.successful_rows,
            'failed_rows': job.failed_rows,
            'percent': (job.processed_rows / job.total_rows * 100) if job.total_rows > 0 else 0
        })
    return jsonify({'error': 'Not found'}), 404


# ============ Errors ============
@app.route('/errors')
def errors_list():
    _, _, job_storage, _, _ = get_storage()
    job_id = request.args.get('job_id')
    jobs = job_storage.get_all()

    errors = []
    if job_id:
        errors = job_storage.get_errors(job_id, take=500)

    return render_template('errors/index.html', jobs=jobs, errors=errors, selected_job_id=job_id)


# ============ Transform Report ============
@app.route('/transform-report')
def transform_report():
    _, _, job_storage, _, _ = get_storage()
    job_id = request.args.get('job_id')
    jobs = [j for j in job_storage.get_all() if j.status == JobStatus.COMPLETED]

    result = None
    if job_id:
        job = job_storage.get_by_id(job_id)
        if job:
            result = {
                'job_id': job.id,
                'source_rows': job.total_rows,
                'successful': job.successful_rows,
                'failed': job.failed_rows,
                'is_reconciled': job.failed_rows == 0
            }

    return render_template('reconciliation/index.html', jobs=jobs, result=result, selected_job_id=job_id)


# ============ Reconciliation (CSV Comparison) ============
@app.route('/reconciliation', methods=['GET', 'POST'])
def reconciliation():
    _, _, _, file_service, _ = get_storage()
    input_files = file_service.get_input_files()

    comparison = None
    selected_source = None
    source_key = None
    results_key = None
    status_column = None
    success_values = 'success,ok,true,1,completed'

    if request.method == 'POST':
        source_file = request.form.get('source_file')
        source_key = request.form.get('source_key', '').strip()
        results_key = request.form.get('results_key', '').strip()
        status_column = request.form.get('status_column', '').strip() or None
        success_values = request.form.get('success_values', 'success,ok,true,1,completed')

        selected_source = source_file
        results_file = request.files.get('results_file')

        if not source_file or not results_file or not source_key or not results_key:
            flash('Please fill all required fields', 'error')
        else:
            try:
                # Read source CSV
                source_path = file_service.get_full_input_path(source_file)
                source_keys = set()
                with open(source_path, 'r', encoding='utf-8-sig') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        key = row.get(source_key, '').strip()
                        if key:
                            source_keys.add(key)

                # Read results CSV (uploaded file)
                results_content = results_file.read().decode('utf-8-sig')
                results_lines = results_content.splitlines()
                results_reader = csv.DictReader(results_lines)

                results_keys = set()
                success_vals = [v.strip().lower() for v in success_values.split(',')]
                failed_keys = []
                success_count = 0

                for row in results_reader:
                    key = row.get(results_key, '').strip()
                    if key:
                        results_keys.add(key)

                        if status_column:
                            status = row.get(status_column, '').strip().lower()
                            if status in success_vals:
                                success_count += 1
                            else:
                                failed_keys.append((key, row.get(status_column, '')))

                # Calculate comparison
                matched = source_keys & results_keys
                missing = source_keys - results_keys
                extra = results_keys - source_keys

                comparison = {
                    'source_count': len(source_keys),
                    'results_count': len(results_keys),
                    'matched_count': len(matched),
                    'missing_count': len(missing),
                    'extra_count': len(extra),
                    'missing_keys': sorted(list(missing)),
                    'extra_keys': sorted(list(extra)),
                    'is_reconciled': len(missing) == 0 and len(failed_keys) == 0,
                    'success_count': success_count if status_column else None,
                    'failed_count': len(failed_keys),
                    'failed_keys': failed_keys
                }

            except Exception as e:
                flash(f'Error comparing files: {str(e)}', 'error')

    return render_template('reconciliation/compare.html',
                           input_files=input_files,
                           comparison=comparison,
                           selected_source=selected_source,
                           source_key=source_key,
                           results_key=results_key,
                           status_column=status_column,
                           success_values=success_values)


# ============ Settings ============
@app.route('/settings', methods=['GET', 'POST'])
def settings():
    current_settings = load_settings()

    if request.method == 'POST':
        defaults = get_default_settings()
        new_settings = {
            'input_dir': request.form.get('input_dir', '').strip() or defaults['input_dir'],
            'output_dir': request.form.get('output_dir', '').strip() or defaults['output_dir'],
            'mappings_dir': request.form.get('mappings_dir', '').strip() or defaults['mappings_dir'],
            'lookups_dir': request.form.get('lookups_dir', '').strip() or defaults['lookups_dir'],
        }

        # Create directories if they don't exist
        for key, path in new_settings.items():
            if path and not os.path.exists(path):
                try:
                    os.makedirs(path, exist_ok=True)
                except Exception as e:
                    flash(f'Could not create {key}: {e}', 'error')

        save_settings(new_settings)
        flash('Settings saved successfully', 'success')
        current_settings = new_settings

    return render_template('settings/index.html',
                           settings=current_settings,
                           input_exists=os.path.exists(current_settings['input_dir']),
                           output_exists=os.path.exists(current_settings['output_dir']),
                           mappings_exists=os.path.exists(current_settings['mappings_dir']),
                           lookups_exists=os.path.exists(current_settings['lookups_dir']))


if __name__ == '__main__':
    # Ensure directories exist on startup
    ensure_directories()

    settings = load_settings()
    print(f"")
    print(f"  CSV to XML Migration Tool")
    print(f"  =========================")
    print(f"")
    print(f"  Data directory: {DATA_DIR}")
    print(f"  Input:    {settings['input_dir']}")
    print(f"  Output:   {settings['output_dir']}")
    print(f"  Mappings: {settings['mappings_dir']}")
    print(f"  Lookups:  {settings['lookups_dir']}")
    print(f"")

    app.run(debug=True, port=5000)
