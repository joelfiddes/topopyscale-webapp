"""
DEM Setup page for TopoPyScale webapp.

Provides interface for uploading, selecting, or downloading DEM files.
"""

import streamlit as st
from pathlib import Path
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.dem_service import DEMService, DEMInfo
from services.config_manager import ConfigManager

st.set_page_config(
    page_title="DEM Setup - TopoPyScale",
    page_icon="🗺️",
    layout="wide",
)

# Initialize session state
if 'config_manager' not in st.session_state:
    st.session_state.config_manager = ConfigManager()

if 'project_dir' not in st.session_state:
    st.session_state.project_dir = None

if 'dem_loaded' not in st.session_state:
    st.session_state.dem_loaded = False


def render_dem_preview(dem_info: DEMInfo):
    """Render DEM information and preview."""
    if not dem_info.exists:
        st.error(dem_info.error or "DEM file not found")
        return

    st.subheader("DEM Information")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**File Details:**")
        st.write(f"- Size: {dem_info.width} x {dem_info.height} pixels")
        st.write(f"- Resolution: {dem_info.resolution_x:.2f} x {dem_info.resolution_y:.2f} m")
        st.write(f"- CRS: {dem_info.crs}")
        if dem_info.epsg:
            st.write(f"- EPSG: {dem_info.epsg}")

    with col2:
        st.write("**Elevation Statistics:**")
        if dem_info.min_elevation is not None:
            st.write(f"- Min: {dem_info.min_elevation:.1f} m")
            st.write(f"- Max: {dem_info.max_elevation:.1f} m")
            st.write(f"- Mean: {dem_info.mean_elevation:.1f} m")

    if dem_info.bounds:
        st.write("**Bounds (projected):**")
        st.write(f"- West: {dem_info.bounds[0]:.2f}, South: {dem_info.bounds[1]:.2f}")
        st.write(f"- East: {dem_info.bounds[2]:.2f}, North: {dem_info.bounds[3]:.2f}")

    if dem_info.bounds_latlon:
        st.write("**Bounds (WGS84):**")
        st.write(f"- West: {dem_info.bounds_latlon[0]:.4f}°, South: {dem_info.bounds_latlon[1]:.4f}°")
        st.write(f"- East: {dem_info.bounds_latlon[2]:.4f}°, North: {dem_info.bounds_latlon[3]:.4f}°")

    # Try to show preview
    try:
        import numpy as np
        import matplotlib.pyplot as plt
        import matplotlib

        matplotlib.use('Agg')

        dem_service = DEMService(st.session_state.project_dir)
        data = dem_service.get_dem_preview_data(dem_info.filepath)

        if data is not None:
            st.subheader("DEM Preview")

            fig, ax = plt.subplots(figsize=(10, 8))
            im = ax.imshow(data, cmap='terrain')
            plt.colorbar(im, ax=ax, label='Elevation (m)')
            ax.set_title('Digital Elevation Model')
            ax.set_xlabel('Column')
            ax.set_ylabel('Row')

            st.pyplot(fig)
            plt.close(fig)

    except ImportError:
        st.info("Install matplotlib and rasterio for DEM preview visualization")
    except Exception as e:
        st.warning(f"Could not create preview: {str(e)}")


def main():
    st.title("🗺️ DEM Setup")
    st.caption("Upload, select, or download your Digital Elevation Model")

    # Check project directory
    if not st.session_state.project_dir:
        st.warning("Please set a project directory first.")
        st.info("Go to the home page and set your project directory.")
        return

    project_dir = Path(st.session_state.project_dir)
    config_manager = st.session_state.config_manager
    dem_service = DEMService(str(project_dir))

    # Get current DEM configuration
    dem_config = config_manager.get_value('dem') or {}
    current_dem_file = dem_config.get('file', 'dem.tif')
    current_epsg = dem_config.get('epsg', 32632)

    # Check for existing DEM
    dem_dir = project_dir / 'inputs' / 'dem'
    expected_dem_path = dem_dir / current_dem_file

    st.divider()

    # DEM source selection
    st.subheader("Select DEM Source")

    source_option = st.radio(
        "How would you like to provide the DEM?",
        options=[
            "Upload a GeoTIFF file",
            "Specify path to existing file",
            "Download from Copernicus",
        ],
        horizontal=True,
    )

    st.divider()

    if source_option == "Upload a GeoTIFF file":
        st.subheader("Upload DEM File")

        uploaded_file = st.file_uploader(
            "Choose a GeoTIFF file",
            type=['tif', 'tiff'],
            help="Upload a Digital Elevation Model in GeoTIFF format",
        )

        col1, col2 = st.columns(2)

        with col1:
            custom_filename = st.text_input(
                "Save as filename",
                value=current_dem_file,
                help="Filename to save the uploaded DEM as",
            )

        with col2:
            upload_epsg = st.number_input(
                "DEM EPSG code",
                min_value=1,
                max_value=100000,
                value=current_epsg,
                help="Coordinate reference system EPSG code",
            )

        if uploaded_file is not None:
            if st.button("Upload and Save DEM", type="primary"):
                with st.spinner("Saving DEM file..."):
                    success, result = dem_service.save_uploaded_dem(
                        uploaded_file,
                        filename=custom_filename,
                    )

                    if success:
                        st.success(f"DEM saved to: {result}")

                        # Update configuration
                        config_manager.set_value('dem', 'file', custom_filename)
                        config_manager.set_value('dem', 'epsg', upload_epsg)

                        # Validate
                        dem_info = dem_service.get_dem_info(result)
                        if dem_info.epsg and dem_info.epsg != upload_epsg:
                            st.warning(
                                f"Note: Detected EPSG ({dem_info.epsg}) differs from configured EPSG ({upload_epsg}). "
                                "Please verify and update if needed."
                            )

                        st.session_state.dem_loaded = True
                        st.rerun()
                    else:
                        st.error(result)

    elif source_option == "Specify path to existing file":
        st.subheader("Specify DEM Path")

        col1, col2 = st.columns([3, 1])

        with col1:
            dem_path = st.text_input(
                "Full path to DEM file",
                value=str(expected_dem_path) if expected_dem_path.exists() else "",
                help="Absolute path to an existing GeoTIFF DEM file",
            )

        with col2:
            path_epsg = st.number_input(
                "EPSG code",
                min_value=1,
                max_value=100000,
                value=current_epsg,
                help="DEM coordinate reference system",
                key="path_epsg",
            )

        copy_to_project = st.checkbox(
            "Copy file to project directory",
            value=False,
            help="Copy the DEM file to the project's inputs/dem/ directory",
        )

        if dem_path and st.button("Use this DEM", type="primary"):
            if not os.path.exists(dem_path):
                st.error("File not found")
            else:
                with st.spinner("Loading DEM..."):
                    if copy_to_project:
                        success, result = dem_service.copy_dem_from_path(dem_path)
                        if not success:
                            st.error(result)
                            return
                        final_path = result
                        config_manager.set_value('dem', 'file', Path(result).name)
                    else:
                        final_path = dem_path
                        config_manager.set_value('dem', 'file', Path(dem_path).name)
                        config_manager.set_value('dem', 'path', str(Path(dem_path).parent))

                    config_manager.set_value('dem', 'epsg', path_epsg)

                    st.success(f"DEM configured: {final_path}")
                    st.session_state.dem_loaded = True
                    st.rerun()

    else:  # Download from Copernicus
        st.subheader("Download Copernicus DEM")

        st.info("""
        Download DEM tiles from the Copernicus Digital Elevation Model.
        Data is freely available from: https://spacedata.copernicus.eu/
        """)

        col1, col2 = st.columns(2)

        with col1:
            product = st.selectbox(
                "DEM Product",
                options=list(DEMService.COPERNICUS_PRODUCTS.keys()),
                format_func=lambda x: f"{x} ({DEMService.COPERNICUS_PRODUCTS[x]['resolution']}m)",
                help="Select DEM resolution",
            )

            target_epsg = st.number_input(
                "Target EPSG code",
                min_value=1,
                max_value=100000,
                value=current_epsg,
                help="EPSG code to reproject the downloaded DEM to",
                key="cop_epsg",
            )

        with col2:
            output_filename = st.text_input(
                "Output filename",
                value=current_dem_file,
                help="Name for the downloaded DEM file",
            )

        # Extent input
        st.subheader("Download Extent")

        # Try to get extent from config
        extent = config_manager.get_extent_list()
        if extent:
            lat_n, lat_s, lon_w, lon_e = extent
        else:
            lat_n, lat_s, lon_w, lon_e = 60.0, 59.0, 7.0, 8.0

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            lon_w = st.number_input("West Lon", value=float(lon_w), format="%.4f", key="cop_lon_w")
        with col2:
            lon_e = st.number_input("East Lon", value=float(lon_e), format="%.4f", key="cop_lon_e")
        with col3:
            lat_s = st.number_input("South Lat", value=float(lat_s), format="%.4f", key="cop_lat_s")
        with col4:
            lat_n = st.number_input("North Lat", value=float(lat_n), format="%.4f", key="cop_lat_n")

        st.warning("""
        **Note:** The Copernicus DEM download functionality requires additional processing
        to merge tiles and reproject. For best results, you may want to download and prepare
        the DEM externally using GDAL tools, then upload it here.
        """)

        if st.button("Download DEM", type="primary", disabled=True):
            # This is a placeholder - full implementation would need
            # GDAL for merging and reprojection
            st.info("Download functionality not fully implemented in web interface. "
                   "Please use the fetch_dem module directly or download DEM externally.")

    st.divider()

    # Show current DEM status
    st.subheader("Current DEM Status")

    # Check various possible DEM locations
    possible_paths = [
        expected_dem_path,
        dem_dir / current_dem_file if dem_dir.exists() else None,
        Path(dem_config.get('path', '')) / current_dem_file if dem_config.get('path') else None,
    ]

    dem_found = None
    for path in possible_paths:
        if path and path.exists():
            dem_found = path
            break

    if dem_found:
        st.success(f"✅ DEM found: {dem_found}")
        dem_info = dem_service.get_dem_info(str(dem_found))
        render_dem_preview(dem_info)

        # Validation
        is_valid, messages = dem_service.validate_dem(str(dem_found), current_epsg)
        if messages:
            for msg in messages:
                if msg.startswith("Warning"):
                    st.warning(msg)
                else:
                    st.error(msg)

        # Check extent overlap if project extent is set
        project_extent = config_manager.get_extent_list()
        if project_extent:
            overlaps, overlap_msg = dem_service.check_dem_extent_overlap(
                str(dem_found),
                tuple(project_extent),
            )
            if overlaps:
                st.info(overlap_msg)
            else:
                st.error(overlap_msg)

        st.session_state.dem_loaded = True
    else:
        st.warning(f"⚠️ DEM not found. Expected: {expected_dem_path}")
        st.session_state.dem_loaded = False

        # List available DEMs
        available = dem_service.list_available_dems()
        if available:
            st.write("**Available DEM files in project:**")
            for dem in available:
                st.write(f"  - {dem['filename']}")

    # Navigation
    st.divider()

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("← Back to Configuration"):
            st.switch_page("pages/1_Configuration.py")

    with col2:
        # Save configuration
        if st.button("Save Configuration"):
            config_file = Path(st.session_state.project_dir) / 'config.yml'
            if config_manager.save_to_file(str(config_file)):
                st.success("Configuration saved!")

    with col3:
        if st.button("Next: Run Simulation →", type="primary", disabled=not st.session_state.dem_loaded):
            # Save config first
            config_file = Path(st.session_state.project_dir) / 'config.yml'
            config_manager.save_to_file(str(config_file))
            st.switch_page("pages/3_Run_Simulation.py")


if __name__ == "__main__":
    main()
