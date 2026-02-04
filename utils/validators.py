"""
Input validation functions for the TopoPyScale webapp.
"""

from datetime import datetime, date
from typing import Optional, Dict, Any, List, Tuple
import os


def validate_date_range(
    start_date: date, end_date: date
) -> Tuple[bool, Optional[str]]:
    """
    Validate that start_date is before end_date.

    Args:
        start_date: Start date of the simulation period
        end_date: End date of the simulation period

    Returns:
        Tuple of (is_valid, error_message)
    """
    if start_date >= end_date:
        return False, "Start date must be before end date"

    # Check that dates are not in the future (ERA5 data availability)
    today = date.today()
    if end_date > today:
        return False, f"End date cannot be in the future (today: {today})"

    return True, None


def validate_extent(
    lat_n: float, lat_s: float, lon_w: float, lon_e: float
) -> Tuple[bool, Optional[str]]:
    """
    Validate geographic extent coordinates.

    Args:
        lat_n: North latitude (-90 to 90)
        lat_s: South latitude (-90 to 90)
        lon_w: West longitude (-180 to 180)
        lon_e: East longitude (-180 to 180)

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Validate latitude range
    if not (-90 <= lat_n <= 90):
        return False, f"North latitude must be between -90 and 90 (got {lat_n})"
    if not (-90 <= lat_s <= 90):
        return False, f"South latitude must be between -90 and 90 (got {lat_s})"

    # Validate longitude range
    if not (-180 <= lon_w <= 180):
        return False, f"West longitude must be between -180 and 180 (got {lon_w})"
    if not (-180 <= lon_e <= 180):
        return False, f"East longitude must be between -180 and 180 (got {lon_e})"

    # Validate north > south
    if lat_n <= lat_s:
        return False, "North latitude must be greater than South latitude"

    # Note: lon_e can be less than lon_w for extents crossing the antimeridian,
    # but we'll keep it simple and require lon_e > lon_w for now
    if lon_e <= lon_w:
        return False, "East longitude must be greater than West longitude"

    return True, None


def validate_epsg(epsg: int) -> Tuple[bool, Optional[str]]:
    """
    Validate EPSG code.

    Args:
        epsg: EPSG projection code

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Basic validation - EPSG codes are positive integers
    if not isinstance(epsg, int) or epsg <= 0:
        return False, "EPSG code must be a positive integer"

    # Common EPSG codes range from 1 to ~100000
    if epsg > 100000:
        return False, f"EPSG code {epsg} seems unusually high. Please verify."

    return True, None


def validate_n_clusters(n_clusters: int, min_val: int = 1, max_val: int = 10000) -> Tuple[bool, Optional[str]]:
    """
    Validate number of clusters for TopoSub method.

    Args:
        n_clusters: Number of clusters
        min_val: Minimum allowed value
        max_val: Maximum allowed value

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not isinstance(n_clusters, int):
        return False, "Number of clusters must be an integer"

    if n_clusters < min_val:
        return False, f"Number of clusters must be at least {min_val}"

    if n_clusters > max_val:
        return False, f"Number of clusters should not exceed {max_val}"

    return True, None


def validate_pressure_levels(plevels: List[int]) -> Tuple[bool, Optional[str]]:
    """
    Validate ERA5 pressure levels.

    Args:
        plevels: List of pressure levels in hPa

    Returns:
        Tuple of (is_valid, error_message)
    """
    valid_plevels = [
        1, 2, 3, 5, 7, 10, 20, 30, 50, 70, 100, 125, 150, 175, 200, 225, 250,
        300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 775, 800, 825, 850,
        875, 900, 925, 950, 975, 1000
    ]

    if not plevels:
        return False, "At least one pressure level must be selected"

    invalid = [p for p in plevels if p not in valid_plevels]
    if invalid:
        return False, f"Invalid pressure levels: {invalid}. Valid levels: {valid_plevels}"

    return True, None


def validate_dem_file(filepath: str) -> Tuple[bool, Optional[str]]:
    """
    Validate DEM file exists and is a GeoTIFF.

    Args:
        filepath: Path to DEM file

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not filepath:
        return False, "DEM file path is required"

    if not os.path.exists(filepath):
        return False, f"DEM file not found: {filepath}"

    if not filepath.lower().endswith(('.tif', '.tiff')):
        return False, "DEM file must be a GeoTIFF (.tif or .tiff)"

    return True, None


def validate_csv_file(filepath: str) -> Tuple[bool, Optional[str]]:
    """
    Validate CSV file for points sampling method.

    Args:
        filepath: Path to CSV file

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not filepath:
        return False, "CSV file path is required for points sampling method"

    if not os.path.exists(filepath):
        return False, f"CSV file not found: {filepath}"

    if not filepath.lower().endswith('.csv'):
        return False, "Points file must be a CSV (.csv)"

    return True, None


def validate_config(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validate the complete configuration dictionary.

    Args:
        config: Configuration dictionary

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    errors = []

    # Validate project section
    project = config.get('project', {})
    if not project.get('name'):
        errors.append("Project name is required")
    if not project.get('start'):
        errors.append("Start date is required")
    if not project.get('end'):
        errors.append("End date is required")

    if project.get('start') and project.get('end'):
        try:
            start = datetime.strptime(str(project['start']), '%Y-%m-%d').date()
            end = datetime.strptime(str(project['end']), '%Y-%m-%d').date()
            valid, msg = validate_date_range(start, end)
            if not valid:
                errors.append(msg)
        except ValueError as e:
            errors.append(f"Invalid date format: {e}")

    # Validate extent if provided
    extent = project.get('extent')
    if extent is not None:
        if isinstance(extent, list):
            if len(extent) != 4:
                errors.append(f"Extent must have 4 values [latN, latS, lonW, lonE], got {len(extent)}")
            elif any(v is None for v in extent):
                errors.append("Extent contains None values - please specify all coordinates or use 'Use DEM extent'")
            else:
                try:
                    lat_n, lat_s, lon_w, lon_e = [float(v) for v in extent]
                    valid, msg = validate_extent(lat_n, lat_s, lon_w, lon_e)
                    if not valid:
                        errors.append(msg)
                except (ValueError, TypeError) as e:
                    errors.append(f"Invalid extent values: {e}")
        elif isinstance(extent, dict):
            # Check for empty dict or dict with None values
            if not extent:
                errors.append("Extent is an empty dict - please specify coordinates or use 'Use DEM extent'")
            elif any(extent.get(k) is None for k in ['latN', 'latS', 'lonW', 'lonE']):
                errors.append("Extent has missing or None values - please specify all coordinates")
            else:
                try:
                    lat_n = float(extent.get('latN', 0))
                    lat_s = float(extent.get('latS', 0))
                    lon_w = float(extent.get('lonW', 0))
                    lon_e = float(extent.get('lonE', 0))
                    valid, msg = validate_extent(lat_n, lat_s, lon_w, lon_e)
                    if not valid:
                        errors.append(msg)
                except (ValueError, TypeError) as e:
                    errors.append(f"Invalid extent values: {e}")

    # Validate DEM section
    dem = config.get('dem', {})
    if not dem.get('file'):
        errors.append("DEM file name is required")
    if not dem.get('epsg'):
        errors.append("DEM EPSG code is required")
    else:
        valid, msg = validate_epsg(dem['epsg'])
        if not valid:
            errors.append(msg)

    # Validate sampling section
    sampling = config.get('sampling', {})
    method = sampling.get('method', '').lower()

    if method == 'toposub':
        toposub = sampling.get('toposub', {})
        if not toposub.get('n_clusters'):
            errors.append("Number of clusters is required for toposub method")
        else:
            valid, msg = validate_n_clusters(toposub['n_clusters'])
            if not valid:
                errors.append(msg)
    elif method == 'points':
        points = sampling.get('points', {})
        if not points.get('csv_file'):
            errors.append("CSV file is required for points method")
    elif method not in ['grid', '']:
        errors.append(f"Unknown sampling method: {method}")

    # Validate climate section
    climate = config.get('climate', {})
    era5 = climate.get('era5', {})
    plevels = era5.get('plevels', [])
    if plevels:
        valid, msg = validate_pressure_levels(plevels)
        if not valid:
            errors.append(msg)

    return len(errors) == 0, errors
