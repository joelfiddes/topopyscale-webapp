"""
Configuration form components for the TopoPyScale webapp.

Provides Streamlit UI components for each configuration section.
"""

import streamlit as st
from datetime import date, datetime, timedelta
from typing import Dict, Any, Optional, Callable
import os


# Valid ERA5 pressure levels (full range available in ERA5)
VALID_PRESSURE_LEVELS = [
    1, 2, 3, 5, 7, 10, 20, 30, 50, 70, 100, 125, 150, 175, 200, 225, 250,
    300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 775, 800, 825, 850,
    875, 900, 925, 950, 975, 1000
]

# Common timesteps
TIMESTEPS = ['1H', '3H', '6H']

# Clustering methods
CLUSTERING_METHODS = ['minibatchkmean', 'kmean']

# Interpolation methods
INTERPOLATION_METHODS = ['idw', 'linear']

# Solar position methods
SOLAR_METHODS = ['nrel_numpy', 'nrel_c', 'ephemeris', 'pyephem']

# Data repositories
DATA_REPOSITORIES = ['cds', 'google_cloud_storage']

# Parallelization methods
PARALLEL_METHODS = ['multicore', 'dask']


def render_project_tab(config: Dict[str, Any], on_change: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Render the Project configuration tab.

    Args:
        config: Current configuration dictionary
        on_change: Optional callback when values change

    Returns:
        Updated project configuration
    """
    project = config.get('project', {})
    updated = {}

    st.subheader("Project Information")

    col1, col2 = st.columns(2)

    with col1:
        updated['name'] = st.text_input(
            "Project Name",
            value=project.get('name', 'My TopoPyScale Project'),
            help="Name of your downscaling project",
        )

        updated['description'] = st.text_area(
            "Description",
            value=project.get('description', ''),
            help="Brief description of the project",
            height=100,
        )

    with col2:
        authors = project.get('authors', ['Author Name'])
        if isinstance(authors, list):
            authors_str = '\n'.join(authors)
        else:
            authors_str = str(authors)

        authors_input = st.text_area(
            "Authors (one per line)",
            value=authors_str,
            help="List of project authors",
            height=100,
        )
        updated['authors'] = [a.strip() for a in authors_input.split('\n') if a.strip()]

        updated['date'] = st.text_input(
            "Date",
            value=project.get('date', date.today().strftime('%Y-%m-%d')),
            help="Project creation date",
        )

    st.divider()
    st.subheader("Time Period")

    col1, col2 = st.columns(2)

    with col1:
        # Parse existing dates
        start_str = project.get('start', '')
        if start_str:
            try:
                start_default = datetime.strptime(str(start_str), '%Y-%m-%d').date()
            except ValueError:
                start_default = date.today() - timedelta(days=365)
        else:
            start_default = date.today() - timedelta(days=365)

        start_date = st.date_input(
            "Start Date",
            value=start_default,
            help="Start date for climate data download and downscaling",
        )
        updated['start'] = start_date.strftime('%Y-%m-%d')

    with col2:
        end_str = project.get('end', '')
        if end_str:
            try:
                end_default = datetime.strptime(str(end_str), '%Y-%m-%d').date()
            except ValueError:
                end_default = date.today()
        else:
            end_default = date.today()

        end_date = st.date_input(
            "End Date",
            value=end_default,
            help="End date for climate data download and downscaling",
        )
        updated['end'] = end_date.strftime('%Y-%m-%d')

    # Validate dates
    if start_date >= end_date:
        st.error("Start date must be before end date")

    st.divider()
    st.subheader("Geographic Extent (Optional)")
    st.caption("Leave empty to use DEM extent automatically")

    extent = project.get('extent', None)
    if isinstance(extent, list) and len(extent) == 4:
        # Handle None values in list
        lat_n = float(extent[0]) if extent[0] is not None else 0.0
        lat_s = float(extent[1]) if extent[1] is not None else 0.0
        lon_w = float(extent[2]) if extent[2] is not None else 0.0
        lon_e = float(extent[3]) if extent[3] is not None else 0.0
    elif isinstance(extent, dict):
        # Handle None values in dict (use 'or 0.0' to handle both missing and None)
        lat_n = float(extent.get('latN') or 0.0)
        lat_s = float(extent.get('latS') or 0.0)
        lon_w = float(extent.get('lonW') or 0.0)
        lon_e = float(extent.get('lonE') or 0.0)
    else:
        lat_n, lat_s, lon_w, lon_e = 0.0, 0.0, 0.0, 0.0

    extent_method = st.radio(
        "Extent Selection Method",
        options=["Use DEM extent (automatic)", "Manual input", "Interactive map"],
        index=0 if extent is None or not any([lat_n, lat_s, lon_w, lon_e]) else 1,
        horizontal=True,
    )

    if extent_method == "Manual input":
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            lat_n = st.number_input("North Lat", value=float(lat_n or 60.0), min_value=-90.0, max_value=90.0, format="%.4f", key="extent_lat_n")
        with col2:
            lat_s = st.number_input("South Lat", value=float(lat_s or 59.0), min_value=-90.0, max_value=90.0, format="%.4f", key="extent_lat_s")
        with col3:
            lon_w = st.number_input("West Lon", value=float(lon_w or 7.0), min_value=-180.0, max_value=180.0, format="%.4f", key="extent_lon_w")
        with col4:
            lon_e = st.number_input("East Lon", value=float(lon_e or 8.0), min_value=-180.0, max_value=180.0, format="%.4f", key="extent_lon_e")

        updated['extent'] = [lat_n, lat_s, lon_w, lon_e]

        # Validate extent
        if lat_n <= lat_s:
            st.error("North latitude must be greater than South latitude")
        if lon_e <= lon_w:
            st.error("East longitude must be greater than West longitude")

    elif extent_method == "Interactive map":
        try:
            from .map_picker import render_extent_map

            # Get initial extent if available
            initial_extent = None
            if any([lat_n, lat_s, lon_w, lon_e]):
                initial_extent = (lat_n, lat_s, lon_w, lon_e)

            map_result = render_extent_map(
                initial_extent=initial_extent,
                height=400,
                key="project_extent_map",
            )

            if map_result:
                lat_n = map_result['latN']
                lat_s = map_result['latS']
                lon_w = map_result['lonW']
                lon_e = map_result['lonE']
                updated['extent'] = [lat_n, lat_s, lon_w, lon_e]

                # Show selected values
                st.success(f"Selected extent: N={lat_n:.4f}°, S={lat_s:.4f}°, W={lon_w:.4f}°, E={lon_e:.4f}°")
            else:
                updated['extent'] = [lat_n, lat_s, lon_w, lon_e] if any([lat_n, lat_s, lon_w, lon_e]) else None
                st.info("Draw a rectangle on the map to define the extent")

        except ImportError as e:
            st.warning(f"Interactive map not available: {e}")
            st.info("Install streamlit-folium: pip install streamlit-folium")
            updated['extent'] = None

    else:
        updated['extent'] = None

    st.divider()
    st.subheader("Parallelization")

    parallel = project.get('parallelization', {})
    updated['parallelization'] = {}

    col1, col2 = st.columns(2)

    with col1:
        parallel_method = st.selectbox(
            "Downscaling Method",
            options=PARALLEL_METHODS,
            index=PARALLEL_METHODS.index(parallel.get('downscaling_method', 'multicore')),
            help="Method for parallel processing during downscaling",
        )
        updated['parallelization']['downscaling_method'] = parallel_method

    setting = parallel.get('setting', {})
    updated['parallelization']['setting'] = {}

    # Multicore settings
    multicore = setting.get('multicore', {})
    updated['parallelization']['setting']['multicore'] = {}

    with col2:
        cpu_cores = st.slider(
            "CPU Cores",
            min_value=1,
            max_value=os.cpu_count() or 8,
            value=multicore.get('CPU_cores', 4),
            help="Number of CPU cores to use for parallel processing",
        )
        updated['parallelization']['setting']['multicore']['CPU_cores'] = cpu_cores

    # Dask settings (shown when dask is selected)
    if parallel_method == 'dask':
        st.subheader("Dask Settings")
        dask = setting.get('dask', {})
        updated['parallelization']['setting']['dask'] = {}

        col1, col2 = st.columns(2)
        with col1:
            n_workers = st.number_input(
                "Number of Workers",
                min_value=1,
                max_value=32,
                value=dask.get('n_workers', 4),
                help="Number of Dask workers",
            )
            updated['parallelization']['setting']['dask']['n_workers'] = n_workers

            threads_per_worker = st.number_input(
                "Threads per Worker",
                min_value=1,
                max_value=8,
                value=dask.get('threads_per_worker', 1),
                help="Number of threads per Dask worker",
            )
            updated['parallelization']['setting']['dask']['threads_per_worker'] = threads_per_worker

        with col2:
            memory_fraction = st.slider(
                "Memory Target Fraction",
                min_value=0.5,
                max_value=1.0,
                value=dask.get('memory_target_fraction', 0.95),
                help="Fraction of memory to use",
            )
            updated['parallelization']['setting']['dask']['memory_target_fraction'] = memory_fraction

            memory_limit = st.text_input(
                "Memory Limit per Worker",
                value=dask.get('memory_limit', '2GB'),
                help="Maximum memory per worker (e.g., '2GB', '4GB')",
            )
            updated['parallelization']['setting']['dask']['memory_limit'] = memory_limit

    # Split settings
    st.divider()
    st.subheader("Time Splitting (for long simulations)")

    split = project.get('split', {})
    updated['split'] = {}

    col1, col2 = st.columns(2)
    with col1:
        split_io = st.checkbox(
            "Enable time splitting",
            value=split.get('IO', False),
            help="Split long time series into chunks to reduce memory usage",
        )
        updated['split']['IO'] = split_io

    with col2:
        if split_io:
            split_time = st.number_input(
                "Years per chunk",
                min_value=1,
                max_value=10,
                value=split.get('time', 2),
                help="Number of years in each time chunk",
            )
            updated['split']['time'] = split_time
        else:
            updated['split']['time'] = split.get('time', 2)

    updated['split']['space'] = None

    # Climate source (fixed for now)
    updated['climate'] = 'era5'

    return updated


def render_climate_tab(config: Dict[str, Any], on_change: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Render the Climate configuration tab.

    Args:
        config: Current configuration dictionary
        on_change: Optional callback when values change

    Returns:
        Updated climate configuration
    """
    climate = config.get('climate', {})
    era5 = climate.get('era5', {})
    updated = {'era5': {}}

    st.subheader("ERA5 Settings")

    col1, col2 = st.columns(2)

    with col1:
        timestep = st.selectbox(
            "Timestep",
            options=TIMESTEPS,
            index=TIMESTEPS.index(era5.get('timestep', '1H')) if era5.get('timestep', '1H') in TIMESTEPS else 0,
            help="Temporal resolution of ERA5 data",
        )
        updated['era5']['timestep'] = timestep

        data_repo = st.selectbox(
            "Data Repository",
            options=DATA_REPOSITORIES,
            index=DATA_REPOSITORIES.index(era5.get('data_repository', 'cds')) if era5.get('data_repository', 'cds') in DATA_REPOSITORIES else 0,
            help="Source for ERA5 data download",
        )
        updated['era5']['data_repository'] = data_repo

    with col2:
        download_threads = st.slider(
            "Download Threads",
            min_value=1,
            max_value=12,
            value=era5.get('download_threads', 4),
            help="Number of parallel download threads",
        )
        updated['era5']['download_threads'] = download_threads

        realtime = st.checkbox(
            "Realtime Mode",
            value=era5.get('realtime', False),
            help="Redownload latest month for near-real-time applications",
        )
        updated['era5']['realtime'] = realtime

    st.divider()
    st.subheader("Pressure Levels")
    st.caption("Select pressure levels relevant to your study area elevation")

    current_plevels = era5.get('plevels', VALID_PRESSURE_LEVELS)
    if not isinstance(current_plevels, list):
        current_plevels = VALID_PRESSURE_LEVELS

    selected_plevels = st.multiselect(
        "Pressure Levels (hPa)",
        options=VALID_PRESSURE_LEVELS,
        default=[p for p in current_plevels if p in VALID_PRESSURE_LEVELS],
        help="Higher pressure = lower altitude. Select levels that span your DEM elevation range.",
    )
    updated['era5']['plevels'] = sorted(selected_plevels)

    if not selected_plevels:
        st.warning("At least one pressure level must be selected")

    st.divider()
    st.subheader("Advanced Options")

    col1, col2 = st.columns(2)

    with col1:
        updated['era5']['product'] = 'reanalysis'
        updated['era5']['path'] = era5.get('path', 'inputs/climate/')

        cds_format = st.selectbox(
            "CDS Output Format",
            options=['netcdf', 'grib'],
            index=0 if era5.get('cds_output_format', 'netcdf') == 'netcdf' else 1,
            help="Format for downloaded data (netcdf recommended)",
        )
        updated['era5']['cds_output_format'] = cds_format

        cds_download_format = st.selectbox(
            "CDS Download Format",
            options=['unarchived', 'zip'],
            index=0 if era5.get('cds_download_format', 'unarchived') == 'unarchived' else 1,
            help="Download as individual files or zip archive",
        )
        updated['era5']['cds_download_format'] = cds_download_format

    with col2:
        rm_daily = st.checkbox(
            "Remove Daily Files",
            value=era5.get('rm_daily', False),
            help="Remove daily download files after merging (saves storage)",
        )
        updated['era5']['rm_daily'] = rm_daily

        use_zarr = st.checkbox(
            "Use Zarr Store",
            value=era5.get('zarr_store') is not None,
            help="Store ERA5 data in Zarr format (faster I/O)",
        )
        if use_zarr:
            zarr_name = st.text_input(
                "Zarr Store Name",
                value=era5.get('zarr_store', 'ERA5.zarr'),
            )
            updated['era5']['zarr_store'] = zarr_name
        else:
            updated['era5']['zarr_store'] = None

    # Precipitation lapse rate
    st.divider()
    precip_lapse = st.checkbox(
        "Apply Precipitation Lapse Rate",
        value=climate.get('precip_lapse_rate', False),
        help="Apply precipitation lapse rate correction (valid for Northern Hemisphere)",
    )
    updated['precip_lapse_rate'] = precip_lapse

    return updated


def render_dem_tab(config: Dict[str, Any], on_change: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Render the DEM configuration tab.

    Args:
        config: Current configuration dictionary
        on_change: Optional callback when values change

    Returns:
        Updated DEM configuration
    """
    dem = config.get('dem', {})
    updated = {}

    st.subheader("DEM Settings")

    col1, col2 = st.columns(2)

    with col1:
        dem_file = st.text_input(
            "DEM Filename",
            value=dem.get('file', 'dem.tif'),
            help="Name of the DEM file (GeoTIFF format)",
        )
        updated['file'] = dem_file

        epsg = st.number_input(
            "EPSG Code",
            min_value=1,
            max_value=100000,
            value=dem.get('epsg', 32632),
            help="Coordinate reference system EPSG code for the DEM",
        )
        updated['epsg'] = int(epsg)

    with col2:
        dem_path = st.text_input(
            "DEM Path (optional)",
            value=dem.get('path', '') or '',
            help="Absolute path to DEM directory. Leave empty to use default (inputs/dem/)",
        )
        updated['path'] = dem_path if dem_path else None

    st.divider()
    st.subheader("Solar & Horizon Parameters")

    col1, col2 = st.columns(2)

    with col1:
        horizon_inc = st.slider(
            "Horizon Increments (degrees)",
            min_value=5,
            max_value=45,
            value=dem.get('horizon_increments', 10),
            step=5,
            help="Angular increment for horizon angle computation",
        )
        updated['horizon_increments'] = horizon_inc

    with col2:
        solar_method = st.selectbox(
            "Solar Position Method",
            options=SOLAR_METHODS,
            index=SOLAR_METHODS.index(dem.get('solar_position_method', 'nrel_numpy')) if dem.get('solar_position_method', 'nrel_numpy') in SOLAR_METHODS else 0,
            help="Method for computing solar position (pvlib)",
        )
        updated['solar_position_method'] = solar_method

    return updated


def render_sampling_tab(config: Dict[str, Any], on_change: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Render the Sampling configuration tab.

    Args:
        config: Current configuration dictionary
        on_change: Optional callback when values change

    Returns:
        Updated sampling configuration
    """
    sampling = config.get('sampling', {})
    updated = {}

    st.subheader("Sampling Method")

    method = st.radio(
        "Method",
        options=['toposub', 'points', 'grid'],
        index=['toposub', 'points', 'grid'].index(sampling.get('method', 'toposub').lower()),
        help="Method for selecting downscaling locations",
        horizontal=True,
    )
    updated['method'] = method

    st.divider()

    if method == 'toposub':
        st.subheader("TopoSub Clustering Settings")

        toposub = sampling.get('toposub', {})
        updated['toposub'] = {}

        col1, col2 = st.columns(2)

        with col1:
            n_clusters = st.number_input(
                "Number of Clusters",
                min_value=1,
                max_value=10000,
                value=toposub.get('n_clusters', 50),
                help="Number of clusters to segment the DEM into",
            )
            updated['toposub']['n_clusters'] = int(n_clusters)

            clustering_method = st.selectbox(
                "Clustering Method",
                options=CLUSTERING_METHODS,
                index=CLUSTERING_METHODS.index(toposub.get('clustering_method', 'minibatchkmean')) if toposub.get('clustering_method', 'minibatchkmean') in CLUSTERING_METHODS else 0,
                help="K-means clustering algorithm variant",
            )
            updated['toposub']['clustering_method'] = clustering_method

        with col2:
            random_seed = st.number_input(
                "Random Seed",
                min_value=0,
                max_value=1000,
                value=toposub.get('random_seed', 2),
                help="Random seed for reproducible clustering",
            )
            updated['toposub']['random_seed'] = int(random_seed)

        st.subheader("Clustering Features")
        st.caption("Adjust the relative importance of each feature in clustering")

        features = toposub.get('clustering_features', {
            'x': 1, 'y': 1, 'elevation': 1, 'slope': 1,
            'aspect_cos': 1, 'aspect_sin': 1, 'svf': 1
        })

        col1, col2, col3 = st.columns(3)
        updated['toposub']['clustering_features'] = {}

        with col1:
            updated['toposub']['clustering_features']['x'] = st.slider(
                "X coordinate", 0, 5, features.get('x', 1), key="feat_x"
            )
            updated['toposub']['clustering_features']['y'] = st.slider(
                "Y coordinate", 0, 5, features.get('y', 1), key="feat_y"
            )
            updated['toposub']['clustering_features']['elevation'] = st.slider(
                "Elevation", 0, 5, features.get('elevation', 1), key="feat_elev"
            )

        with col2:
            updated['toposub']['clustering_features']['slope'] = st.slider(
                "Slope", 0, 5, features.get('slope', 1), key="feat_slope"
            )
            updated['toposub']['clustering_features']['svf'] = st.slider(
                "Sky View Factor", 0, 5, features.get('svf', 1), key="feat_svf"
            )

        with col3:
            updated['toposub']['clustering_features']['aspect_cos'] = st.slider(
                "Aspect (cos)", 0, 5, features.get('aspect_cos', 1), key="feat_aspect_cos"
            )
            updated['toposub']['clustering_features']['aspect_sin'] = st.slider(
                "Aspect (sin)", 0, 5, features.get('aspect_sin', 1), key="feat_aspect_sin"
            )

        st.subheader("Optional Masks")

        col1, col2 = st.columns(2)
        with col1:
            mask_file = st.text_input(
                "Clustering Mask (optional)",
                value=toposub.get('clustering_mask', '') or '',
                help="Path to mask file (0/1 GeoTIFF) to limit clustering area",
            )
            updated['toposub']['clustering_mask'] = mask_file if mask_file else None

        with col2:
            groups_file = st.text_input(
                "Clustering Groups (optional)",
                value=toposub.get('clustering_groups', '') or '',
                help="Path to groups file (integer GeoTIFF) for split clustering",
            )
            updated['toposub']['clustering_groups'] = groups_file if groups_file else None

    elif method == 'points':
        st.subheader("Points Sampling Settings")

        points = sampling.get('points', {})
        updated['points'] = {}

        # Choose between CSV file or interactive map
        points_source = st.radio(
            "Point Selection Method",
            options=["CSV file", "Interactive map"],
            horizontal=True,
            help="Choose how to specify sampling points",
        )

        if points_source == "CSV file":
            col1, col2 = st.columns(2)

            with col1:
                csv_file = st.text_input(
                    "CSV File",
                    value=points.get('csv_file', 'pt_list.csv'),
                    help="CSV file with point coordinates (must have x, y columns)",
                )
                updated['points']['csv_file'] = csv_file

                points_epsg = st.number_input(
                    "Points EPSG",
                    min_value=1,
                    max_value=100000,
                    value=points.get('epsg', 4326),
                    help="EPSG code for point coordinates",
                )
                updated['points']['epsg'] = int(points_epsg)

            with col2:
                name_col = st.text_input(
                    "Name Column (optional)",
                    value=points.get('name_column', '') or '',
                    help="Column containing point names/IDs",
                )
                updated['points']['name_column'] = name_col if name_col else None

            st.info("CSV file must contain at least 'x' and 'y' columns with coordinates")

        else:  # Interactive map
            try:
                from .map_picker import render_points_map
                import pandas as pd

                st.info("Click the marker tool (📍) on the map to add sampling points. You can add multiple points.")

                # Get extent from project config if available
                project_extent = config.get('project', {}).get('extent')
                if isinstance(project_extent, list) and len(project_extent) == 4:
                    extent_tuple = tuple(project_extent)
                else:
                    extent_tuple = None

                # Load existing points if stored in session state
                existing_points = st.session_state.get('map_selected_points', [])

                map_points = render_points_map(
                    initial_points=existing_points,
                    extent=extent_tuple,
                    height=450,
                    key="sampling_points_map",
                )

                # Store points in session state
                if map_points:
                    st.session_state['map_selected_points'] = map_points

                    # Display points table
                    if map_points:
                        st.subheader(f"Selected Points ({len(map_points)})")

                        # Create editable dataframe
                        df_points = pd.DataFrame(map_points)
                        df_points = df_points.rename(columns={'x': 'Longitude', 'y': 'Latitude'})

                        # Allow editing point names
                        edited_df = st.data_editor(
                            df_points[['id', 'name', 'Latitude', 'Longitude']],
                            column_config={
                                'id': st.column_config.NumberColumn('ID', disabled=True),
                                'name': st.column_config.TextColumn('Point Name'),
                                'Latitude': st.column_config.NumberColumn('Latitude', format="%.6f"),
                                'Longitude': st.column_config.NumberColumn('Longitude', format="%.6f"),
                            },
                            hide_index=True,
                            use_container_width=True,
                        )

                        # Save points to CSV button
                        col1, col2 = st.columns(2)
                        with col1:
                            csv_filename = st.text_input(
                                "Save as CSV filename",
                                value="map_points.csv",
                                key="map_points_csv_name",
                            )
                        with col2:
                            if st.button("Save Points to CSV", type="primary"):
                                # Convert to CSV format with x, y columns
                                export_df = edited_df.copy()
                                export_df = export_df.rename(columns={
                                    'Longitude': 'x',
                                    'Latitude': 'y',
                                    'name': 'point_name'
                                })
                                export_df = export_df[['point_name', 'x', 'y']]

                                # Save to project directory if available
                                project_dir = st.session_state.get('project_dir')
                                if project_dir:
                                    from pathlib import Path
                                    csv_path = Path(project_dir) / 'inputs' / 'dem' / csv_filename
                                    csv_path.parent.mkdir(parents=True, exist_ok=True)
                                    export_df.to_csv(csv_path, index=False)
                                    st.success(f"Saved to {csv_path}")

                                    # Update config to use this CSV
                                    updated['points']['csv_file'] = csv_filename
                                    updated['points']['epsg'] = 4326  # WGS84 from map
                                    updated['points']['name_column'] = 'point_name'
                                else:
                                    # Download as file
                                    csv_data = export_df.to_csv(index=False)
                                    st.download_button(
                                        "Download CSV",
                                        data=csv_data,
                                        file_name=csv_filename,
                                        mime="text/csv",
                                    )

                        # Set config values
                        updated['points']['csv_file'] = csv_filename
                        updated['points']['epsg'] = 4326
                        updated['points']['name_column'] = 'point_name'
                    else:
                        st.warning("No points selected yet. Use the marker tool to add points on the map.")
                        updated['points']['csv_file'] = points.get('csv_file', 'pt_list.csv')
                        updated['points']['epsg'] = 4326
                        updated['points']['name_column'] = None
                else:
                    updated['points']['csv_file'] = points.get('csv_file', 'pt_list.csv')
                    updated['points']['epsg'] = 4326
                    updated['points']['name_column'] = None

            except ImportError as e:
                st.warning(f"Interactive map not available: {e}")
                st.info("Install streamlit-folium: pip install streamlit-folium folium")

                # Fall back to CSV input
                csv_file = st.text_input(
                    "CSV File (fallback)",
                    value=points.get('csv_file', 'pt_list.csv'),
                )
                updated['points']['csv_file'] = csv_file
                updated['points']['epsg'] = points.get('epsg', 4326)
                updated['points']['name_column'] = points.get('name_column')

    else:  # grid
        st.info("Grid method: Downscaling will be performed at every DEM cell. This can be computationally intensive for large DEMs.")

    # Keep other method configs
    if method != 'toposub':
        updated['toposub'] = sampling.get('toposub', {})
    if method != 'points':
        updated['points'] = sampling.get('points', {})

    return updated


def render_toposcale_tab(config: Dict[str, Any], on_change: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Render the Toposcale configuration tab.

    Args:
        config: Current configuration dictionary
        on_change: Optional callback when values change

    Returns:
        Updated toposcale configuration
    """
    toposcale = config.get('toposcale', {})
    updated = {}

    st.subheader("Downscaling Settings")

    col1, col2 = st.columns(2)

    with col1:
        interp_method = st.selectbox(
            "Interpolation Method",
            options=INTERPOLATION_METHODS,
            index=INTERPOLATION_METHODS.index(toposcale.get('interpolation_method', 'idw')) if toposcale.get('interpolation_method', 'idw') in INTERPOLATION_METHODS else 0,
            help="Method for vertical interpolation of climate variables",
        )
        updated['interpolation_method'] = interp_method

    with col2:
        lw_terrain = st.checkbox(
            "Longwave Terrain Contribution",
            value=toposcale.get('LW_terrain_contribution', True),
            help="Include terrain contribution to longwave radiation",
        )
        updated['LW_terrain_contribution'] = lw_terrain

    st.divider()
    st.subheader("Method Descriptions")

    if interp_method == 'idw':
        st.info("""
        **Inverse Distance Weighting (IDW)**: Interpolates values based on the inverse of
        the distance to surrounding pressure levels. Provides smooth transitions and is
        generally robust for most applications.
        """)
    else:
        st.info("""
        **Linear Interpolation**: Simple linear interpolation between adjacent pressure
        levels. Faster but may produce less smooth results in complex terrain.
        """)

    return updated


def render_outputs_tab(config: Dict[str, Any], on_change: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Render the Outputs configuration tab.

    Args:
        config: Current configuration dictionary
        on_change: Optional callback when values change

    Returns:
        Updated outputs configuration
    """
    outputs = config.get('outputs', {})
    file_config = outputs.get('file', {})
    updated = {'file': {}}

    st.subheader("Output Settings")

    col1, col2 = st.columns(2)

    with col1:
        out_dir = st.text_input(
            "Output Directory",
            value=outputs.get('directory', 'outputs'),
            help="Directory for output files (relative to project directory)",
        )
        updated['directory'] = out_dir

    with col2:
        # Variables selection
        current_vars = outputs.get('variables', 'all')
        all_vars = ['t', 'p', 'q', 'ws', 'wd', 'tp', 'SW', 'LW']

        use_all = st.checkbox(
            "Export All Variables",
            value=current_vars == 'all' or current_vars is None,
        )

        if use_all:
            updated['variables'] = 'all'
        else:
            selected_vars = st.multiselect(
                "Variables to Export",
                options=all_vars,
                default=current_vars if isinstance(current_vars, list) else all_vars,
                help="Select variables to include in output files",
            )
            updated['variables'] = selected_vars if selected_vars else 'all'

    st.divider()
    st.subheader("Output Files")

    col1, col2 = st.columns(2)

    with col1:
        updated['file']['downscaled_pt'] = st.text_input(
            "Downscaled Points Pattern",
            value=file_config.get('downscaled_pt', 'down_pt_*.nc'),
            help="Filename pattern for downscaled output (* = point name)",
        )

        updated['file']['df_centroids'] = st.text_input(
            "Centroids File",
            value=file_config.get('df_centroids', 'df_centroids.pck'),
            help="Pickle file for centroid/point metadata",
        )

        updated['file']['ds_param'] = st.text_input(
            "Parameters File",
            value=file_config.get('ds_param', 'ds_param.nc'),
            help="NetCDF file for DEM parameters",
        )

    with col2:
        updated['file']['ds_solar'] = st.text_input(
            "Solar File",
            value=file_config.get('ds_solar', 'ds_solar.nc'),
            help="NetCDF file for solar geometry",
        )

        updated['file']['da_horizon'] = st.text_input(
            "Horizon File",
            value=file_config.get('da_horizon', 'da_horizon.nc'),
            help="NetCDF file for horizon angles",
        )

        updated['file']['landform'] = st.text_input(
            "Landform File",
            value=file_config.get('landform', 'landform.tif'),
            help="GeoTIFF file for cluster labels",
        )

    st.divider()
    st.subheader("Cleanup Options")

    col1, col2 = st.columns(2)

    with col1:
        clean_outputs = st.checkbox(
            "Clean Outputs Directory",
            value=file_config.get('clean_outputs', False),
            help="Remove all files from outputs/ before running",
        )
        updated['file']['clean_outputs'] = clean_outputs

    with col2:
        clean_fsm = st.checkbox(
            "Clean FSM Directory",
            value=file_config.get('clean_FSM', True),
            help="Remove FSM simulation directory before running",
        )
        updated['file']['clean_FSM'] = clean_fsm

    # Zarr store option
    use_zarr = st.checkbox(
        "Use Zarr Output Store",
        value=file_config.get('zarr_store') is not None,
        help="Store downscaled output in Zarr format (requires Dask)",
    )
    if use_zarr:
        updated['file']['zarr_store'] = st.text_input(
            "Zarr Store Name",
            value=file_config.get('zarr_store', 'down.zarr'),
        )
    else:
        updated['file']['zarr_store'] = None

    # Clean up settings
    clean_up = config.get('clean_up', {})
    st.divider()
    rm_tmp = st.checkbox(
        "Remove Temporary Directories",
        value=clean_up.get('rm_tmp_dirs', True),
        help="Delete temporary directories after downscaling completes",
    )

    return updated, {'rm_tmp_dirs': rm_tmp}
