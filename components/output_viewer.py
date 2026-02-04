"""
Output viewer component for the TopoPyScale webapp.

Provides visualization and download capabilities for simulation results.
"""

import streamlit as st
from pathlib import Path
from typing import Dict, Any, Optional, List
import os
import zipfile
import io
from datetime import datetime


# Variable metadata for display
VARIABLE_INFO = {
    't': {'name': 'Temperature', 'unit': 'K', 'description': 'Near-surface air temperature'},
    'p': {'name': 'Pressure', 'unit': 'Pa', 'description': 'Surface pressure'},
    'q': {'name': 'Specific Humidity', 'unit': 'kg/kg', 'description': 'Near-surface specific humidity'},
    'ws': {'name': 'Wind Speed', 'unit': 'm/s', 'description': 'Wind speed'},
    'wd': {'name': 'Wind Direction', 'unit': 'degrees', 'description': 'Wind direction'},
    'tp': {'name': 'Precipitation', 'unit': 'mm/h', 'description': 'Total precipitation rate'},
    'SW': {'name': 'Shortwave Radiation', 'unit': 'W/m²', 'description': 'Surface downwelling shortwave radiation'},
    'LW': {'name': 'Longwave Radiation', 'unit': 'W/m²', 'description': 'Surface downwelling longwave radiation'},
}

# Export formats available
EXPORT_FORMATS = {
    'cryogrid': {'name': 'Cryogrid', 'description': 'NetCDF format for Cryogrid model'},
    'fsm': {'name': 'FSM', 'description': 'Text format for FSM model'},
    'crocus': {'name': 'CROCUS', 'description': 'NetCDF format for CROCUS/Surfex model'},
    'snowmodel': {'name': 'SnowModel', 'description': 'ASCII format for SnowModel MicroMet'},
    'snowpack': {'name': 'SNOWPACK', 'description': 'SMET format for SNOWPACK model'},
    'geotop': {'name': 'GEOtop', 'description': 'Text format for GEOtop model'},
    'musa': {'name': 'MuSa', 'description': 'NetCDF format for MuSa assimilation'},
    'netcdf': {'name': 'Generic NetCDF', 'description': 'Standard compressed NetCDF'},
}


def render_output_viewer(project_dir: str):
    """
    Render the main output viewer interface.

    Args:
        project_dir: Path to the project directory
    """
    project_path = Path(project_dir)
    outputs_dir = project_path / 'outputs'
    downscaled_dir = outputs_dir / 'downscaled'

    if not outputs_dir.exists():
        st.warning("No outputs directory found. Run a simulation first.")
        return

    # Create tabs for different views
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Downscaled Data",
        "🗺️ DEM Parameters",
        "📤 Export",
        "📁 Download Files",
    ])

    with tab1:
        render_downscaled_data_tab(downscaled_dir, outputs_dir)

    with tab2:
        render_dem_params_tab(outputs_dir)

    with tab3:
        render_export_tab(project_path)

    with tab4:
        render_download_tab(outputs_dir)


def render_downscaled_data_tab(downscaled_dir: Path, outputs_dir: Path):
    """
    Render the downscaled data visualization tab.

    Args:
        downscaled_dir: Path to downscaled data directory
        outputs_dir: Path to outputs directory
    """
    st.subheader("Downscaled Climate Data")

    if not downscaled_dir.exists():
        st.info("No downscaled data available yet.")
        return

    # Find available downscaled files
    nc_files = list(downscaled_dir.glob('*.nc'))
    zarr_stores = list(downscaled_dir.glob('*.zarr'))

    if not nc_files and not zarr_stores:
        st.info("No downscaled data files found.")
        return

    try:
        import xarray as xr
        import pandas as pd

        # Load data
        if nc_files:
            # Load first file to get metadata
            ds = xr.open_dataset(nc_files[0])

            # Point selector
            if 'point_name' in ds.dims:
                points = ds.point_name.values.tolist()
            else:
                points = [f.stem.split('_')[-1] for f in nc_files]

            selected_point = st.selectbox(
                "Select Point/Cluster",
                options=points,
                help="Select a point or cluster to view",
            )

            # Variable selector
            available_vars = [v for v in ds.data_vars if v in VARIABLE_INFO]
            if not available_vars:
                available_vars = list(ds.data_vars)

            selected_var = st.selectbox(
                "Select Variable",
                options=available_vars,
                format_func=lambda x: f"{VARIABLE_INFO.get(x, {}).get('name', x)} ({x})",
            )

            # Time range selector
            if 'time' in ds.dims:
                time_min = pd.Timestamp(ds.time.min().values)
                time_max = pd.Timestamp(ds.time.max().values)

                col1, col2 = st.columns(2)
                with col1:
                    start_date = st.date_input(
                        "Start Date",
                        value=time_min.date(),
                        min_value=time_min.date(),
                        max_value=time_max.date(),
                    )
                with col2:
                    end_date = st.date_input(
                        "End Date",
                        value=time_max.date(),
                        min_value=time_min.date(),
                        max_value=time_max.date(),
                    )

            ds.close()

            # Load and plot selected data
            if st.button("Load and Plot Data"):
                with st.spinner("Loading data..."):
                    # Find the file for selected point
                    point_file = None
                    for f in nc_files:
                        if selected_point in f.name:
                            point_file = f
                            break

                    if point_file is None and nc_files:
                        point_file = nc_files[0]

                    if point_file:
                        ds = xr.open_dataset(point_file)

                        # Select variable and time range
                        if 'point_name' in ds.dims:
                            data = ds[selected_var].sel(point_name=selected_point)
                        else:
                            data = ds[selected_var]

                        if 'time' in data.dims:
                            data = data.sel(time=slice(str(start_date), str(end_date)))

                        # Convert to dataframe for plotting
                        df = data.to_dataframe().reset_index()

                        # Plot using streamlit
                        st.subheader(f"{VARIABLE_INFO.get(selected_var, {}).get('name', selected_var)} - Point {selected_point}")

                        if 'time' in df.columns:
                            st.line_chart(df.set_index('time')[selected_var])

                        # Statistics
                        st.subheader("Statistics")
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("Mean", f"{data.mean().values:.2f}")
                        with col2:
                            st.metric("Min", f"{data.min().values:.2f}")
                        with col3:
                            st.metric("Max", f"{data.max().values:.2f}")
                        with col4:
                            st.metric("Std", f"{data.std().values:.2f}")

                        ds.close()

    except ImportError:
        st.error("xarray not installed. Cannot load NetCDF files.")
    except Exception as e:
        st.error(f"Error loading data: {str(e)}")


def render_dem_params_tab(outputs_dir: Path):
    """
    Render the DEM parameters visualization tab.

    Args:
        outputs_dir: Path to outputs directory
    """
    st.subheader("DEM Parameters")

    param_file = outputs_dir / 'ds_param.nc'
    if not param_file.exists():
        st.info("No DEM parameter file found.")
        return

    try:
        import xarray as xr
        import numpy as np

        ds = xr.open_dataset(param_file)

        # Variable selector
        dem_vars = ['elevation', 'slope', 'aspect', 'svf', 'cluster_labels']
        available_vars = [v for v in dem_vars if v in ds.data_vars]

        if not available_vars:
            available_vars = list(ds.data_vars)

        selected_var = st.selectbox(
            "Select Parameter",
            options=available_vars,
            help="Select a DEM parameter to view",
        )

        if selected_var:
            data = ds[selected_var]

            # Display basic info
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Shape:** {data.shape}")
                st.write(f"**Dtype:** {data.dtype}")
            with col2:
                if np.issubdtype(data.dtype, np.number):
                    valid_data = data.values[~np.isnan(data.values)]
                    if len(valid_data) > 0:
                        st.write(f"**Min:** {np.min(valid_data):.2f}")
                        st.write(f"**Max:** {np.max(valid_data):.2f}")

            # Try to display as image
            try:
                import matplotlib.pyplot as plt
                import matplotlib

                matplotlib.use('Agg')

                fig, ax = plt.subplots(figsize=(10, 8))

                if selected_var == 'cluster_labels':
                    im = ax.imshow(data.values, cmap='tab20')
                elif selected_var == 'aspect':
                    im = ax.imshow(data.values, cmap='hsv')
                elif selected_var == 'slope':
                    im = ax.imshow(data.values, cmap='YlOrRd')
                else:
                    im = ax.imshow(data.values, cmap='terrain')

                plt.colorbar(im, ax=ax, label=selected_var)
                ax.set_title(selected_var.replace('_', ' ').title())

                st.pyplot(fig)
                plt.close(fig)

            except Exception as e:
                st.warning(f"Could not create visualization: {str(e)}")

        ds.close()

    except ImportError:
        st.error("xarray or matplotlib not installed.")
    except Exception as e:
        st.error(f"Error loading DEM parameters: {str(e)}")


def render_export_tab(project_path: Path):
    """
    Render the export options tab.

    Args:
        project_path: Path to project directory
    """
    st.subheader("Export to Model Formats")

    st.info("Export downscaled data to various land surface model formats.")

    # Format selector
    format_options = list(EXPORT_FORMATS.keys())
    selected_format = st.selectbox(
        "Export Format",
        options=format_options,
        format_func=lambda x: f"{EXPORT_FORMATS[x]['name']} - {EXPORT_FORMATS[x]['description']}",
    )

    # Format-specific options
    st.subheader("Export Options")

    if selected_format == 'cryogrid':
        fname_format = st.text_input("Filename Pattern", value="Cryogrid_pt_*.nc")
        precip_partition = st.selectbox(
            "Precipitation Partition",
            options=['continuous', 'threshold'],
            help="Method for snow/rain partitioning",
        )
        export_args = {'fname_format': fname_format, 'precip_partition': precip_partition}

    elif selected_format == 'fsm':
        fname_format = st.text_input("Filename Pattern", value="FSM_pt_*.txt")
        export_args = {'fname_format': fname_format}

    elif selected_format == 'crocus':
        fname_format = st.text_input("Filename Pattern", value="CROCUS_pt_*.nc")
        scale_precip = st.number_input("Precipitation Scale Factor", value=1.0, min_value=0.1, max_value=10.0)
        export_args = {'fname_format': fname_format, 'scale_precip': scale_precip}

    elif selected_format == 'snowmodel':
        fname_format = st.text_input("Filename Pattern", value="Snowmodel_stn_*.csv")
        export_args = {'fname_format': fname_format}

    elif selected_format == 'snowpack':
        fname_format = st.text_input("Filename Pattern", value="smet_pt_*.smet")
        export_args = {'fname_format': fname_format}

    elif selected_format == 'geotop':
        fname_format = st.text_input("Filename Pattern", value="meteo_*.txt")
        export_args = {'fname_format': fname_format}

    elif selected_format == 'musa':
        fname_met = st.text_input("Meteorology Filename", value="musa_met.nc")
        fname_labels = st.text_input("Labels Filename", value="musa_labels.nc")
        export_args = {'fname_met': fname_met, 'fname_labels': fname_labels}

    else:  # netcdf
        fname = st.text_input("Output Filename", value="output.nc")
        export_args = {'file_out': fname}

    # Export button
    if st.button("Export Data", type="primary"):
        st.info("Export functionality requires running the export method from a loaded Topoclass object. "
                "Use the following code in your pipeline script:")

        code_examples = {
            'cryogrid': f"mp.to_cryogrid(fname_format='{export_args.get('fname_format', '')}', precip_partition='{export_args.get('precip_partition', 'continuous')}')",
            'fsm': f"mp.to_fsm(fname_format='{export_args.get('fname_format', '')}')",
            'crocus': f"mp.to_crocus(fname_format='{export_args.get('fname_format', '')}', scale_precip={export_args.get('scale_precip', 1.0)})",
            'snowmodel': f"mp.to_snowmodel(fname_format='{export_args.get('fname_format', '')}')",
            'snowpack': f"mp.to_snowpack(fname_format='{export_args.get('fname_format', '')}')",
            'geotop': f"mp.to_geotop(fname_format='{export_args.get('fname_format', '')}')",
            'musa': f"mp.to_musa(fname_met='{export_args.get('fname_met', '')}', fname_labels='{export_args.get('fname_labels', '')}')",
            'netcdf': f"mp.to_netcdf(file_out='{export_args.get('file_out', 'output.nc')}')",
        }

        st.code(code_examples.get(selected_format, ''), language='python')


def render_download_tab(outputs_dir: Path):
    """
    Render the file download tab.

    Args:
        outputs_dir: Path to outputs directory
    """
    st.subheader("Download Output Files")

    if not outputs_dir.exists():
        st.info("No output files available.")
        return

    # List all files
    all_files = []
    for pattern in ['*.nc', '*.pck', '*.tif', '*.txt', '*.csv', '*.smet']:
        all_files.extend(outputs_dir.glob(pattern))
        all_files.extend(outputs_dir.glob(f'**/{pattern}'))

    if not all_files:
        st.info("No output files found.")
        return

    # Group by type
    file_groups = {}
    for f in all_files:
        ext = f.suffix.lower()
        if ext not in file_groups:
            file_groups[ext] = []
        file_groups[ext].append(f)

    # Display files by type
    for ext, files in sorted(file_groups.items()):
        with st.expander(f"{ext.upper()} Files ({len(files)})", expanded=ext == '.nc'):
            for f in sorted(files):
                col1, col2, col3 = st.columns([3, 1, 1])

                with col1:
                    rel_path = f.relative_to(outputs_dir)
                    st.write(f"📄 {rel_path}")

                with col2:
                    size = f.stat().st_size
                    if size < 1024:
                        size_str = f"{size} B"
                    elif size < 1024 * 1024:
                        size_str = f"{size / 1024:.1f} KB"
                    else:
                        size_str = f"{size / (1024 * 1024):.1f} MB"
                    st.caption(size_str)

                with col3:
                    with open(f, 'rb') as file:
                        st.download_button(
                            "Download",
                            data=file.read(),
                            file_name=f.name,
                            key=f"download_{f.name}_{hash(str(f))}",
                        )

    # Download all as zip
    st.divider()
    st.subheader("Download All Files")

    if st.button("Create ZIP Archive"):
        with st.spinner("Creating ZIP archive..."):
            zip_buffer = io.BytesIO()

            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for f in all_files:
                    rel_path = f.relative_to(outputs_dir)
                    zipf.write(f, rel_path)

            zip_buffer.seek(0)

            st.download_button(
                "Download ZIP Archive",
                data=zip_buffer.getvalue(),
                file_name=f"topopyscale_outputs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip",
                mime="application/zip",
            )


def render_file_browser(directory: Path, extensions: Optional[List[str]] = None) -> Optional[Path]:
    """
    Render a simple file browser.

    Args:
        directory: Directory to browse
        extensions: List of allowed extensions (e.g., ['.nc', '.tif'])

    Returns:
        Selected file path or None
    """
    if not directory.exists():
        st.warning(f"Directory not found: {directory}")
        return None

    files = []
    for f in directory.iterdir():
        if f.is_file():
            if extensions is None or f.suffix.lower() in extensions:
                files.append(f)

    if not files:
        st.info("No files found.")
        return None

    selected = st.selectbox(
        "Select File",
        options=files,
        format_func=lambda x: x.name,
    )

    return selected
