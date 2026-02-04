"""
Results page for TopoPyScale webapp.

Provides visualization, export, and download capabilities for simulation results.
"""

import streamlit as st
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.config_manager import ConfigManager
from components.output_viewer import render_output_viewer

st.set_page_config(
    page_title="Results - TopoPyScale",
    page_icon="📊",
    layout="wide",
)

# Initialize session state
if 'config_manager' not in st.session_state:
    st.session_state.config_manager = ConfigManager()

if 'project_dir' not in st.session_state:
    st.session_state.project_dir = None


def main():
    st.title("📊 Results")
    st.caption("View, visualize, and download simulation results")

    # Check project directory
    if not st.session_state.project_dir:
        st.warning("Please set a project directory first.")
        st.info("Go to the home page and set your project directory.")
        return

    project_dir = Path(st.session_state.project_dir)
    config_manager = st.session_state.config_manager

    # Load configuration if exists
    config_file = project_dir / 'config.yml'
    if config_file.exists():
        config_manager.load_from_file(str(config_file))

    # Check if outputs exist
    outputs_dir = project_dir / 'outputs'

    if not outputs_dir.exists():
        st.warning("No outputs directory found.")
        st.info("Run a simulation first to generate results.")

        if st.button("← Go to Run Simulation"):
            st.switch_page("pages/3_Run_Simulation.py")
        return

    # Check for actual output files
    output_files = list(outputs_dir.glob('**/*.nc')) + list(outputs_dir.glob('**/*.pck'))

    if not output_files:
        st.warning("No output files found in the outputs directory.")
        st.info("Run a simulation to generate results, or check if outputs are in a different location.")

        if st.button("← Go to Run Simulation"):
            st.switch_page("pages/3_Run_Simulation.py")
        return

    st.divider()

    # Render the main output viewer
    render_output_viewer(str(project_dir))

    # Navigation
    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        if st.button("← Back to Run Simulation"):
            st.switch_page("pages/3_Run_Simulation.py")

    with col2:
        if st.button("Start New Configuration"):
            st.switch_page("pages/1_Configuration.py")


if __name__ == "__main__":
    main()
