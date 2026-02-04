# TopoPyScale Webapp

Streamlit-based web interface for [TopoPyScale](https://github.com/ArcticSnow/TopoPyScale) workflow management.

Provides a guided UI for configuring, running, and visualising TopoPyScale climate downscaling simulations.

## Features

- **Configuration** - Form-based config builder with interactive map for extent/point selection and live YAML preview
- **DEM Setup** - Upload GeoTIFF, specify a path, or download from Copernicus DEM
- **Run Simulation** - Pre-flight validation, start/stop controls, real-time progress and log output
- **Results** - Time series visualisation, DEM parameter maps, export to model formats (Cryogrid, FSM, CROCUS), file download

## Requirements

- Python 3.9+
- [TopoPyScale](https://github.com/ArcticSnow/TopoPyScale) installed
- CDS API credentials (`~/.cdsapirc`) for ERA5 download

## Install

```bash
pip install streamlit plotly streamlit-folium folium
```

## Usage

```bash
streamlit run app.py
```

Or via the launcher:

```bash
python run_webapp.py [--port 8501] [--no-browser]
```

Opens at http://localhost:8501

## Structure

```
app.py                          # Main entry point and home dashboard
run_webapp.py                   # CLI launcher with dependency checks
pages/
  1_Configuration.py            # Config builder with tabbed forms
  2_DEM_Setup.py                # DEM input (upload/path/download)
  3_Run_Simulation.py           # Run controls + progress monitor
  4_Results.py                  # Visualise outputs and download
components/
  config_forms.py               # Form components for each config section
  map_picker.py                 # Interactive map for extent/point selection
  output_viewer.py              # Data visualisation components
  progress_tracker.py           # Live progress display
services/
  config_manager.py             # YAML generation and validation
  simulation_runner.py          # Background thread execution
  dem_service.py                # DEM upload/download handling
utils/
  validators.py                 # Input validation
```
