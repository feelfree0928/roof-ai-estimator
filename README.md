# RoofScope AI Estimator

Production-grade roof estimation: real Mapbox satellite imagery, structure/roof segmentation (Keras Hub DeepLabV3+ on Linux/macOS/Docker; OpenCV fallback on Windows when tensorflow-text is not available), ground-resolution area calculation, and PDF reports with cost estimates from your RSMeans data.

## Setup

1. Copy env and set your Mapbox token:
   ```bash
   cp .env.example .env
   echo "MAPBOX_ACCESS_TOKEN=your_token_here" >> .env
   ```
2. Place your licensed `data/rsmeans_2026.csv` in the `data/` folder (see Cost data below).

### Run with Docker (recommended)

From this directory:

```bash
docker-compose up --build
```

### Run without Docker

**Requirements:** Python 3.11+. For **PDF generation** you also need [WeasyPrint system dependencies](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation) (Cairo, Pango, GObject). On **Windows** those are not installed by default: the server will start, but generating a report will return a 503 with instructions—use Docker for full PDF support on Windows, or install a GTK3 runtime if you want to run natively.

From the project root (`roof-ai-estimator/`):

```bash
# Create and activate a virtual environment (optional but recommended)
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Load .env (or export MAPBOX_ACCESS_TOKEN)
# Windows PowerShell:
Get-Content .env | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim(), 'Process') } }
# macOS/Linux:
# set -a && source .env && set +a

# Run the app (PYTHONPATH so backend package is found)
# Windows PowerShell:
$env:PYTHONPATH = (Get-Location).Path; uvicorn backend.main:app --host 0.0.0.0 --port 8000
# macOS/Linux:
# PYTHONPATH=. uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Or use the run script from the project root:

- **Windows (PowerShell):** `.\run.ps1`
- **macOS/Linux:** `./run.sh`

4. Open **http://localhost:8000** in your browser and submit an address (or call the API directly). Do not open the HTML file from disk (file://) or you will get "Failed to fetch." If the console shows "Cannot use import statement outside a module," that is from a browser extension and can be ignored.

## How to validate this works

- **Test address**: `1600 Amphitheatre Parkway, Mountain View, CA 94043`
- **API test**:
  ```bash
  curl -X POST http://localhost:8000/generate-report \
    -H "Content-Type: application/json" \
    -d '{"address": "1600 Amphitheatre Parkway, Mountain View, CA 94043", "pitch": "6:12", "zip_code": "94043"}' \
    --output test_report.pdf
  ```
  **Windows PowerShell** (use this; `curl` is an alias and has different syntax; first run may take 1–2 min):
  ```powershell
  $body = '{"address": "1600 Amphitheatre Parkway, Mountain View, CA 94043", "pitch": "6:12", "zip_code": "94043"}'
  Invoke-WebRequest -Uri "http://localhost:8000/generate-report" -Method POST -ContentType "application/json" -Body $body -OutFile "roofscope_report.pdf" -TimeoutSec 120
  ```
- **What to verify**:
  - PDF contains the **real Mapbox satellite image** of the location (not a placeholder).
  - PDF contains an **AI mask overlay** (building-footprint proxy from real TensorFlow Hub inference).
  - Report shows **ground resolution** (e.g. m/px), **roof pixel count**, **area breakdown** (flat → pitch → waste), and a **cost table**.
  - Footer includes Mapbox attribution and disclaimer: *"AI estimate for planning only. On-site inspection required for final quote."*

**Note**: Segmentation uses the model’s **building** class as a roof-footprint proxy (real inference, no mock). Exact values like "18.2 squares" or "$3,276" depend on imagery, zoom, and your RSMeans CSV; the important part is that every value is derived from real APIs and inference.

## Cost data

- **RSMeans**: The app expects `data/rsmeans_2026.csv` (you provide your licensed file). Columns used: material identifier, rate per square, and any labor fields you configure in `cost_engine.py`.
- **Regional multipliers**: `data/regional_multipliers.csv` is pre-loaded (ZIP prefix → multiplier) for labor adjustment.

## Mapbox

- Get a token at [mapbox.com](https://www.mapbox.com) → Account → Access Tokens.
- Use scopes: **Geocoding: Read**, **Styles: Read**.
- Imagery and analysis comply with Mapbox TOS; PDF footer includes required attribution.

## Compliance

- Satellite images are cached for ≤24 hours; generated PDFs and artifacts are removed after 72 hours.
- PDF footer: *"Imagery © Mapbox. Analysis performed per Mapbox TOS Section 4.2"*
