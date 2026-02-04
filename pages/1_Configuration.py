"""
Configuration page for TopoPyScale webapp.

Provides tabbed forms for configuring all aspects of a TopoPyScale project.
"""

import streamlit as st
from pathlib import Path
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.config_manager import ConfigManager
from components.config_forms import (
    render_project_tab,
    render_climate_tab,
    render_dem_tab,
    render_sampling_tab,
    render_toposcale_tab,
    render_outputs_tab,
)

st.set_page_config(
    page_title="Configuration - TopoPyScale",
    page_icon="⚙️",
    layout="wide",
)

# Initialize session state
if 'config_manager' not in st.session_state:
    st.session_state.config_manager = ConfigManager()

if 'project_dir' not in st.session_state:
    st.session_state.project_dir = None


def main():
    st.title("⚙️ Configuration")
    st.caption("Configure your TopoPyScale downscaling project")

    # Check project directory
    if not st.session_state.project_dir:
        st.warning("Please set a project directory in the sidebar first.")
        st.info("Go to the home page and set your project directory.")
        return

    config_manager = st.session_state.config_manager
    project_dir = Path(st.session_state.project_dir)

    # Top controls
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])

    with col1:
        st.write(f"**Project:** {project_dir}")

    with col2:
        if st.button("Load Config", use_container_width=True):
            config_file = project_dir / 'config.yml'
            if config_file.exists():
                if config_manager.load_from_file(str(config_file)):
                    st.success("Configuration loaded!")
                    st.rerun()
                else:
                    st.error("Failed to load configuration")
            else:
                st.warning("No config.yml found in project directory")

    with col3:
        if st.button("Save Config", type="primary", use_container_width=True):
            config_file = project_dir / 'config.yml'
            if config_manager.save_to_file(str(config_file)):
                st.success(f"Saved to {config_file}")
            else:
                st.error("Failed to save configuration")

    with col4:
        if st.button("Reset to Defaults", use_container_width=True):
            config_manager.reset_to_defaults()
            st.success("Reset to defaults")
            st.rerun()

    st.divider()

    # Create two-column layout: forms on left, YAML preview on right
    col_forms, col_preview = st.columns([2, 1])

    with col_forms:
        # Create tabs for different configuration sections
        tabs = st.tabs([
            "📋 Project",
            "🌡️ Climate",
            "🗺️ DEM",
            "📍 Sampling",
            "⬇️ Toposcale",
            "📁 Outputs",
        ])

        config = config_manager.config

        # Project tab
        with tabs[0]:
            project_config = render_project_tab(config)
            config_manager.update_section('project', project_config)

        # Climate tab
        with tabs[1]:
            climate_config = render_climate_tab(config)
            config_manager.update_section('climate', climate_config)

        # DEM tab
        with tabs[2]:
            dem_config = render_dem_tab(config)
            config_manager.update_section('dem', dem_config)

        # Sampling tab
        with tabs[3]:
            sampling_config = render_sampling_tab(config)
            config_manager.update_section('sampling', sampling_config)

        # Toposcale tab
        with tabs[4]:
            toposcale_config = render_toposcale_tab(config)
            config_manager.update_section('toposcale', toposcale_config)

        # Outputs tab
        with tabs[5]:
            result = render_outputs_tab(config)
            if isinstance(result, tuple):
                outputs_config, cleanup_config = result
                config_manager.update_section('outputs', outputs_config)
                config_manager.update_section('clean_up', cleanup_config)
            else:
                config_manager.update_section('outputs', result)

    with col_preview:
        st.subheader("YAML Preview")

        # Validation
        is_valid, errors = config_manager.validate()

        if is_valid:
            st.success("✅ Configuration is valid")
        else:
            st.error("❌ Configuration has errors:")
            for error in errors:
                st.write(f"  • {error}")

        # Show YAML
        yaml_content = config_manager.to_yaml()
        st.code(yaml_content, language='yaml')

        # Download button
        st.download_button(
            "Download config.yml",
            data=yaml_content,
            file_name="config.yml",
            mime="text/yaml",
        )

    # Bottom status bar
    st.divider()

    col1, col2, col3 = st.columns(3)

    with col1:
        if is_valid:
            st.success("Configuration is ready!")
            st.session_state.config_valid = True
        else:
            st.warning("Please fix configuration errors before proceeding.")
            st.session_state.config_valid = False

    with col2:
        if st.button("Next: DEM Setup →", disabled=not is_valid, type="primary"):
            # Save config first
            config_file = project_dir / 'config.yml'
            config_manager.save_to_file(str(config_file))
            st.switch_page("pages/2_DEM_Setup.py")

    with col3:
        st.caption("Configuration changes are not automatically saved. Click 'Save Config' to persist.")


if __name__ == "__main__":
    main()
