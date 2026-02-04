"""
Run Simulation page for TopoPyScale webapp.

Provides interface for running simulations with progress monitoring.
"""

import streamlit as st
from pathlib import Path
import time
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.simulation_runner import SimulationRunner, check_prerequisites, SimulationStatus
from services.config_manager import ConfigManager
from components.progress_tracker import render_progress_tracker, render_preflight_checklist

st.set_page_config(
    page_title="Run Simulation - TopoPyScale",
    page_icon="▶️",
    layout="wide",
)

# Initialize session state
if 'config_manager' not in st.session_state:
    st.session_state.config_manager = ConfigManager()

if 'project_dir' not in st.session_state:
    st.session_state.project_dir = None

if 'simulation_runner' not in st.session_state:
    st.session_state.simulation_runner = None


def check_all_prerequisites(project_dir: Path, config_manager: ConfigManager) -> dict:
    """
    Check all prerequisites for running a simulation.

    Returns:
        Dictionary of check names and their status
    """
    checks = {}

    # System prerequisites
    system_checks = check_prerequisites()

    checks["CDS API Credentials (~/.cdsapirc)"] = system_checks.get('cds_credentials', False)
    checks["TopoPyScale Installed"] = system_checks.get('topopyscale_installed', False)
    checks["Rasterio Installed"] = system_checks.get('rasterio_installed', False)
    checks["Xarray Installed"] = system_checks.get('xarray_installed', False)

    # Project checks
    config_file = project_dir / 'config.yml'
    checks["Configuration File Exists"] = config_file.exists()

    # Validate configuration
    is_valid, errors = config_manager.validate()
    checks["Configuration Valid"] = is_valid

    # DEM check
    dem_config = config_manager.get_value('dem') or {}
    dem_file = dem_config.get('file', 'dem.tif')
    dem_path = dem_config.get('path')

    if dem_path:
        dem_filepath = Path(dem_path) / dem_file
    else:
        dem_filepath = project_dir / 'inputs' / 'dem' / dem_file

    checks["DEM File Exists"] = dem_filepath.exists()

    # Points file check (if using points method)
    sampling = config_manager.get_value('sampling') or {}
    if sampling.get('method', '').lower() == 'points':
        points_config = sampling.get('points', {})
        csv_file = points_config.get('csv_file')
        if csv_file:
            points_path = project_dir / 'inputs' / 'dem' / csv_file
            checks["Points CSV Exists"] = points_path.exists()

    return checks


def main():
    st.title("▶️ Run Simulation")
    st.caption("Execute TopoPyScale downscaling with progress monitoring")

    # Check project directory
    if not st.session_state.project_dir:
        st.warning("Please set a project directory first.")
        st.info("Go to the home page and set your project directory.")
        return

    project_dir = Path(st.session_state.project_dir)
    config_manager = st.session_state.config_manager
    config_file = project_dir / 'config.yml'

    # Load configuration if exists
    if config_file.exists() and not config_manager.get_value('project', 'name'):
        config_manager.load_from_file(str(config_file))

    # Initialize or get simulation runner
    if st.session_state.simulation_runner is None:
        st.session_state.simulation_runner = SimulationRunner(
            config_path=str(config_file),
            project_dir=str(project_dir),
        )
        # Try to load existing status
        st.session_state.simulation_runner.load_status()

    runner = st.session_state.simulation_runner

    st.divider()

    # Create two columns: controls and progress
    col_controls, col_progress = st.columns([1, 2])

    with col_controls:
        st.subheader("Simulation Controls")

        # Pre-flight checklist
        checks = check_all_prerequisites(project_dir, config_manager)
        all_passed = render_preflight_checklist(checks)

        st.divider()

        # Run options
        st.subheader("Run Options")

        skip_era5 = st.checkbox(
            "Skip ERA5 Download",
            value=False,
            help="Skip if ERA5 data already exists in the project",
        )

        skip_export = st.checkbox(
            "Skip Export Step",
            value=False,
            help="Skip the final export step",
        )

        st.divider()

        # Control buttons
        is_running = runner.is_running()
        status = runner.get_status()

        if not is_running:
            if st.button(
                "🚀 Start Simulation",
                type="primary",
                disabled=not all_passed,
                use_container_width=True,
            ):
                if runner.start(skip_era5=skip_era5, skip_export=skip_export):
                    st.success("Simulation started!")
                    st.rerun()
                else:
                    st.error("Failed to start simulation")

        if is_running:
            if st.button(
                "🛑 Stop Simulation",
                type="secondary",
                use_container_width=True,
            ):
                runner.stop()
                st.warning("Stop requested - waiting for current step...")
                st.rerun()

        # Reset button (only if not running)
        if not is_running and status.get('status') in ['completed', 'failed', 'stopped']:
            if st.button(
                "🔄 Reset Status",
                use_container_width=True,
            ):
                st.session_state.simulation_runner = SimulationRunner(
                    config_path=str(config_file),
                    project_dir=str(project_dir),
                )
                st.rerun()

        st.divider()

        # Quick info
        st.subheader("Project Info")
        project_name = config_manager.get_value('project', 'name') or 'Unnamed'
        st.write(f"**Name:** {project_name}")

        start_date = config_manager.get_value('project', 'start')
        end_date = config_manager.get_value('project', 'end')
        if start_date and end_date:
            st.write(f"**Period:** {start_date} to {end_date}")

        sampling_method = config_manager.get_value('sampling', 'method')
        st.write(f"**Sampling:** {sampling_method}")

        if sampling_method == 'toposub':
            n_clusters = config_manager.get_value('sampling', 'toposub', 'n_clusters')
            st.write(f"**Clusters:** {n_clusters}")

    with col_progress:
        st.subheader("Simulation Progress")

        # Get current status
        status = runner.get_status()

        # Render progress tracker
        render_progress_tracker(status, show_logs=True)

        # Auto-refresh while running
        if runner.is_running():
            time.sleep(1)  # Brief pause
            st.rerun()

    # Results section (shown when completed)
    if status.get('status') == 'completed':
        st.divider()
        st.success("🎉 Simulation completed successfully!")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("View Results →", type="primary"):
                st.switch_page("pages/4_Results.py")

        with col2:
            st.session_state.processing_done = True
            st.session_state.results_ready = True

    # Navigation
    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        if st.button("← Back to DEM Setup"):
            st.switch_page("pages/2_DEM_Setup.py")

    with col2:
        if st.button("View Results →", disabled=status.get('status') != 'completed'):
            st.switch_page("pages/4_Results.py")


if __name__ == "__main__":
    main()
