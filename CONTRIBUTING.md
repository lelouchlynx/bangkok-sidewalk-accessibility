# Contributing to Bangkok Sidewalk Accessibility Intelligence

## Development Setup

1. Create and activate a Python 3.10+ virtual environment:
   ```bash
   uv venv .venv --python 3.12
   .venv\Scripts\activate   # Windows
   source .venv/bin/activate # Linux/macOS
   uv pip install -r requirements.txt
   ```
2. Run the full 50-district Bangkok & Lumphini pipeline:
   ```bash
   python scripts/run_bangkok_pipeline.py --skip-download
   ```
3. Run the automated test suite:
   ```bash
   pytest tests/ -v
   ```

## Core Guidelines
* Never replace missing OpenStreetMap tags with assumed `no` or `0` values; use `"unknown"`.
* Keep `bicycle_shared_evidence` distinct from `verified_wheelchair` compliance.
* All metric distance, buffer, and area calculations must be performed in `EPSG:32647` (WGS 84 / UTM Zone 47N).
