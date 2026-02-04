"""
TopoPyScale Web Application - Main Entry Point

A Streamlit-based web interface for full workflow management of TopoPyScale simulations.
"""

import streamlit as st
from pathlib import Path
import os
import sys

# Add webapp directory to path for imports
_webapp_dir = str(Path(__file__).parent)
if _webapp_dir not in sys.path:
    sys.path.insert(0, _webapp_dir)

# Page configuration must be first Streamlit command
st.set_page_config(
    page_title="TopoPyScale",
    page_icon="🏔️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def init_session_state():
    """Initialize session state variables."""
    if 'project_dir' not in st.session_state:
        st.session_state.project_dir = None

    if 'config_manager' not in st.session_state:
        from services.config_manager import ConfigManager
        st.session_state.config_manager = ConfigManager()

    if 'simulation_runner' not in st.session_state:
        st.session_state.simulation_runner = None

    if 'workflow_step' not in st.session_state:
        st.session_state.workflow_step = 0

    if 'dem_loaded' not in st.session_state:
        st.session_state.dem_loaded = False


def get_workflow_status():
    """Get the current workflow progress status."""
    steps = [
        ("Configuration", st.session_state.get('config_valid', False)),
        ("DEM Setup", st.session_state.get('dem_loaded', False)),
        ("ERA5 Data", st.session_state.get('era5_ready', False)),
        ("Processing", st.session_state.get('processing_done', False)),
        ("Results", st.session_state.get('results_ready', False)),
    ]
    return steps


def render_sidebar():
    """Render the sidebar with navigation and status."""
    with st.sidebar:
        st.title("🏔️ TopoPyScale")
        st.caption("Topography-based climate downscaling")

        st.divider()

        # Project directory
        st.subheader("Project Directory")
        project_dir = st.text_input(
            "Path",
            value=st.session_state.project_dir or os.getcwd(),
            key="project_dir_input",
            help="Path to your TopoPyScale project directory",
        )

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Set Directory", use_container_width=True):
                if os.path.isdir(project_dir):
                    st.session_state.project_dir = project_dir
                    st.success("Directory set!")
                else:
                    st.error("Invalid directory")

        with col2:
            if st.button("Create New", use_container_width=True):
                if project_dir:
                    try:
                        Path(project_dir).mkdir(parents=True, exist_ok=True)
                        st.session_state.config_manager.create_project_structure(project_dir)
                        st.session_state.project_dir = project_dir
                        st.success("Project created!")
                    except Exception as e:
                        st.error(f"Error: {e}")

        st.divider()

        # Workflow progress
        st.subheader("Workflow Progress")
        steps = get_workflow_status()

        for i, (step_name, completed) in enumerate(steps):
            if completed:
                st.write(f"✅ {step_name}")
            elif i == st.session_state.workflow_step:
                st.write(f"🔄 {step_name}")
            else:
                st.write(f"⬜ {step_name}")

        st.divider()

        # Simulation status
        if st.session_state.simulation_runner:
            st.subheader("Simulation Status")
            from components.progress_tracker import render_mini_progress
            status = st.session_state.simulation_runner.get_status()
            st.write(render_mini_progress(status))

        st.divider()

        # Quick links
        st.subheader("Quick Links")
        st.markdown("""
        - [Documentation](https://topopyscale.readthedocs.io/)
        - [GitHub](https://github.com/ArcticSnow/TopoPyScale)
        - [Examples](https://github.com/ArcticSnow/TopoPyScale_examples)
        """)


def render_home_page():
    """Render the home dashboard page."""
    st.title("🏔️ TopoPyScale Web Interface")
    st.subheader("Topography-based climate downscaling to hillslope scale")

    st.markdown("""
    Welcome to the TopoPyScale web interface! This tool helps you:

    1. **Configure** your downscaling project with an intuitive form-based interface
    2. **Set up DEM** by uploading, specifying a path, or downloading from Copernicus
    3. **Run simulations** with real-time progress monitoring
    4. **View and download** results in various model formats

    Use the navigation menu on the left to access each page.
    """)

    st.divider()

    # Quick start section
    st.subheader("🚀 Quick Start")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("### 1. Set Project Directory")
        st.write("Use the sidebar to set or create a project directory.")
        if st.session_state.project_dir:
            st.success(f"✅ Set: {st.session_state.project_dir}")
        else:
            st.warning("⚠️ Not set yet")

    with col2:
        st.markdown("### 2. Configure Project")
        st.write("Navigate to Configuration to set up your downscaling parameters.")
        if st.button("Go to Configuration →"):
            st.switch_page("pages/1_Configuration.py")

    with col3:
        st.markdown("### 3. Run Simulation")
        st.write("Once configured, run your simulation with progress tracking.")
        if st.button("Go to Run Simulation →"):
            st.switch_page("pages/3_Run_Simulation.py")

    st.divider()

    # System status
    st.subheader("📊 System Status")

    col1, col2, col3 = st.columns(3)

    with col1:
        # Check CDS credentials
        cdsapirc = Path.home() / '.cdsapirc'
        if cdsapirc.exists():
            st.success("✅ CDS API credentials found")
        else:
            st.error("❌ CDS API credentials not found")
            st.caption("Create ~/.cdsapirc with your Copernicus credentials")

    with col2:
        # Check TopoPyScale installation
        try:
            import TopoPyScale
            st.success("✅ TopoPyScale installed")
        except ImportError:
            st.error("❌ TopoPyScale not installed")

    with col3:
        # Check dependencies
        missing = []
        for pkg in ['xarray', 'rasterio', 'pandas', 'numpy']:
            try:
                __import__(pkg)
            except ImportError:
                missing.append(pkg)

        if not missing:
            st.success("✅ Dependencies installed")
        else:
            st.warning(f"⚠️ Missing: {', '.join(missing)}")

    st.divider()

    # Recent activity or help
    st.subheader("📚 Getting Started")

    with st.expander("How to use this interface"):
        st.markdown("""
        ### Step-by-step workflow:

        1. **Set your project directory** in the sidebar
           - This is where all your input data and outputs will be stored
           - Use "Create New" to set up the standard folder structure

        2. **Configure your project** (Configuration page)
           - Fill in project details, dates, and geographic extent
           - Configure climate data settings and pressure levels
           - Set up DEM parameters and sampling method
           - Preview and save your configuration

        3. **Set up your DEM** (DEM Setup page)
           - Upload a GeoTIFF file, or
           - Specify a path to an existing file, or
           - Download from Copernicus DEM

        4. **Run the simulation** (Run Simulation page)
           - Review the pre-flight checklist
           - Start the simulation and monitor progress
           - View logs in real-time

        5. **View results** (Results page)
           - Visualize downscaled climate data
           - View DEM parameters and clustering
           - Export to various model formats
           - Download output files
        """)

    with st.expander("Configuration file format"):
        st.markdown("""
        TopoPyScale uses YAML configuration files. The web interface generates
        these automatically, but you can also edit them manually.

        Key sections:
        - `project`: Name, dates, extent, parallelization
        - `climate`: ERA5 settings, pressure levels
        - `dem`: File path, EPSG, horizon settings
        - `sampling`: TopoSub clustering or point sampling
        - `toposcale`: Interpolation settings
        - `outputs`: Output files and formats
        """)


def main():
    """Main application entry point."""
    init_session_state()
    render_sidebar()
    render_home_page()


if __name__ == "__main__":
    main()
