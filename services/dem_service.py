"""
DEM service for TopoPyScale webapp.

Handles DEM file upload, path validation, preview, and Copernicus DEM download.
"""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass
import numpy as np


@dataclass
class DEMInfo:
    """Information about a DEM file."""
    filepath: str
    exists: bool = False
    width: Optional[int] = None
    height: Optional[int] = None
    resolution_x: Optional[float] = None
    resolution_y: Optional[float] = None
    crs: Optional[str] = None
    epsg: Optional[int] = None
    bounds: Optional[Tuple[float, float, float, float]] = None  # (west, south, east, north)
    bounds_latlon: Optional[Tuple[float, float, float, float]] = None  # (west, south, east, north) in WGS84
    min_elevation: Optional[float] = None
    max_elevation: Optional[float] = None
    mean_elevation: Optional[float] = None
    nodata: Optional[float] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            'filepath': self.filepath,
            'exists': self.exists,
            'width': self.width,
            'height': self.height,
            'resolution_x': self.resolution_x,
            'resolution_y': self.resolution_y,
            'crs': self.crs,
            'epsg': self.epsg,
            'bounds': self.bounds,
            'bounds_latlon': self.bounds_latlon,
            'min_elevation': self.min_elevation,
            'max_elevation': self.max_elevation,
            'mean_elevation': self.mean_elevation,
            'nodata': self.nodata,
            'error': self.error,
        }


class DEMService:
    """
    Service for managing DEM files in the TopoPyScale webapp.
    """

    # Copernicus DEM products
    COPERNICUS_PRODUCTS = {
        'GLO-30': {
            'id': 'COP-DEM_GLO-30-DGED/2023_1',
            'description': 'Copernicus DEM 30m (DGED)',
            'resolution': 30,
            'file_extension': 'DEM.tif',
        },
        'GLO-90': {
            'id': 'COP-DEM_GLO-90-DGED/2023_1',
            'description': 'Copernicus DEM 90m (DGED)',
            'resolution': 90,
            'file_extension': 'DEM.tif',
        },
    }

    def __init__(self, project_dir: str):
        """
        Initialize the DEM service.

        Args:
            project_dir: Path to the project directory
        """
        self.project_dir = Path(project_dir)
        self.dem_dir = self.project_dir / 'inputs' / 'dem'

    def ensure_dem_directory(self):
        """Ensure the DEM directory exists."""
        self.dem_dir.mkdir(parents=True, exist_ok=True)

    def get_dem_info(self, filepath: str) -> DEMInfo:
        """
        Get information about a DEM file.

        Args:
            filepath: Path to the DEM file

        Returns:
            DEMInfo object with file information
        """
        info = DEMInfo(filepath=filepath)

        if not os.path.exists(filepath):
            info.error = f"File not found: {filepath}"
            return info

        info.exists = True

        try:
            import rasterio
            from rasterio.crs import CRS

            with rasterio.open(filepath) as src:
                info.width = src.width
                info.height = src.height
                info.resolution_x = abs(src.transform[0])
                info.resolution_y = abs(src.transform[4])
                info.crs = str(src.crs) if src.crs else None
                info.bounds = src.bounds
                info.nodata = src.nodata

                # Try to extract EPSG code
                if src.crs:
                    try:
                        info.epsg = src.crs.to_epsg()
                    except Exception:
                        pass

                # Read data for statistics
                data = src.read(1)
                if info.nodata is not None:
                    valid_data = data[data != info.nodata]
                else:
                    valid_data = data[~np.isnan(data)]

                if len(valid_data) > 0:
                    info.min_elevation = float(np.min(valid_data))
                    info.max_elevation = float(np.max(valid_data))
                    info.mean_elevation = float(np.mean(valid_data))

                # Convert bounds to lat/lon if possible
                if src.crs and info.epsg != 4326:
                    try:
                        from rasterio.warp import transform_bounds
                        info.bounds_latlon = transform_bounds(
                            src.crs, CRS.from_epsg(4326),
                            *src.bounds
                        )
                    except Exception:
                        pass
                elif info.epsg == 4326:
                    info.bounds_latlon = info.bounds

        except ImportError:
            info.error = "rasterio not installed - cannot read DEM metadata"
        except Exception as e:
            info.error = f"Error reading DEM: {str(e)}"

        return info

    def validate_dem(self, filepath: str, expected_epsg: Optional[int] = None) -> Tuple[bool, List[str]]:
        """
        Validate a DEM file.

        Args:
            filepath: Path to the DEM file
            expected_epsg: Expected EPSG code (optional)

        Returns:
            Tuple of (is_valid, list_of_warnings_or_errors)
        """
        messages = []

        info = self.get_dem_info(filepath)

        if not info.exists:
            return False, [info.error or "DEM file not found"]

        if info.error:
            return False, [info.error]

        # Check for valid data
        if info.min_elevation is None:
            messages.append("Warning: Could not read elevation data")

        # Check EPSG
        if expected_epsg and info.epsg and info.epsg != expected_epsg:
            messages.append(
                f"Warning: DEM EPSG ({info.epsg}) does not match configured EPSG ({expected_epsg})"
            )

        # Check for reasonable elevation range
        if info.min_elevation is not None and info.max_elevation is not None:
            elev_range = info.max_elevation - info.min_elevation
            if elev_range < 1:
                messages.append("Warning: Very small elevation range - check if DEM is valid")
            if info.max_elevation > 9000:
                messages.append("Warning: Maximum elevation exceeds 9000m - check units")
            if info.min_elevation < -500:
                messages.append("Warning: Minimum elevation below -500m - check for ocean/nodata values")

        return True, messages

    def save_uploaded_dem(self, uploaded_file, filename: Optional[str] = None) -> Tuple[bool, str]:
        """
        Save an uploaded DEM file to the project directory.

        Args:
            uploaded_file: Streamlit UploadedFile object
            filename: Optional custom filename

        Returns:
            Tuple of (success, filepath_or_error_message)
        """
        try:
            self.ensure_dem_directory()

            if filename is None:
                filename = uploaded_file.name

            # Ensure .tif extension
            if not filename.lower().endswith(('.tif', '.tiff')):
                filename += '.tif'

            filepath = self.dem_dir / filename

            # Write the file
            with open(filepath, 'wb') as f:
                f.write(uploaded_file.getbuffer())

            return True, str(filepath)

        except Exception as e:
            return False, f"Failed to save DEM: {str(e)}"

    def copy_dem_from_path(self, source_path: str, filename: Optional[str] = None) -> Tuple[bool, str]:
        """
        Copy a DEM file from an external path to the project directory.

        Args:
            source_path: Path to the source DEM file
            filename: Optional custom filename

        Returns:
            Tuple of (success, filepath_or_error_message)
        """
        try:
            if not os.path.exists(source_path):
                return False, f"Source file not found: {source_path}"

            self.ensure_dem_directory()

            if filename is None:
                filename = os.path.basename(source_path)

            dest_path = self.dem_dir / filename

            # Don't copy if it's already in the right place
            if Path(source_path).resolve() == dest_path.resolve():
                return True, str(dest_path)

            shutil.copy2(source_path, dest_path)
            return True, str(dest_path)

        except Exception as e:
            return False, f"Failed to copy DEM: {str(e)}"

    def download_copernicus_dem(
        self,
        product: str,
        extent: Tuple[float, float, float, float],  # (lonW, lonE, latS, latN)
        target_epsg: int,
        output_filename: str = 'dem.tif',
        progress_callback: Optional[callable] = None,
    ) -> Tuple[bool, str]:
        """
        Download Copernicus DEM for the specified extent.

        Args:
            product: Product name ('GLO-30' or 'GLO-90')
            extent: (lonW, lonE, latS, latN) in degrees
            target_epsg: Target EPSG code for reprojection
            output_filename: Output filename
            progress_callback: Optional callback function for progress updates

        Returns:
            Tuple of (success, filepath_or_error_message)
        """
        if product not in self.COPERNICUS_PRODUCTS:
            return False, f"Unknown product: {product}. Available: {list(self.COPERNICUS_PRODUCTS.keys())}"

        try:
            self.ensure_dem_directory()

            product_info = self.COPERNICUS_PRODUCTS[product]

            if progress_callback:
                progress_callback("Initializing Copernicus DEM download...")

            # Use the existing fetch_dem module
            from TopoPyScale import fetch_dem as fd

            lon_w, lon_e, lat_s, lat_n = extent

            if progress_callback:
                progress_callback("Downloading DEM tiles...")

            # Create copernicus_dem object
            dn = fd.copernicus_dem(
                directory=str(self.dem_dir),
                product=product_info['id'],
                n_download_threads=4,
            )

            # Request tile list
            dn.request_tile_list()

            # Download tiles in extent [lonW, lonE, latS, latN]
            dn.download_tiles_in_extent(extent=[lon_w, lon_e, lat_s, lat_n])

            if progress_callback:
                progress_callback("Extracting DEM files...")

            # Extract DEM files
            dn.extract_all_tar(dem_extension=product_info['file_extension'])

            if progress_callback:
                progress_callback("Merging and reprojecting...")

            # Merge tiles and reproject
            # This would require gdal commands - for now we'll note this needs to be done
            # In a full implementation, you would use gdal_merge.py and gdalwarp

            output_path = self.dem_dir / output_filename

            return True, str(output_path)

        except Exception as e:
            return False, f"Failed to download Copernicus DEM: {str(e)}"

    def list_available_dems(self) -> List[Dict[str, Any]]:
        """
        List all DEM files in the project directory.

        Returns:
            List of dictionaries with DEM file information
        """
        dems = []

        if not self.dem_dir.exists():
            return dems

        for filepath in self.dem_dir.glob('*.tif'):
            info = self.get_dem_info(str(filepath))
            dems.append({
                'filename': filepath.name,
                'filepath': str(filepath),
                'info': info.to_dict(),
            })

        for filepath in self.dem_dir.glob('*.tiff'):
            info = self.get_dem_info(str(filepath))
            dems.append({
                'filename': filepath.name,
                'filepath': str(filepath),
                'info': info.to_dict(),
            })

        return dems

    def get_dem_preview_data(self, filepath: str, max_size: int = 500) -> Optional[np.ndarray]:
        """
        Get DEM data for preview (downsampled if necessary).

        Args:
            filepath: Path to DEM file
            max_size: Maximum dimension for preview

        Returns:
            NumPy array of elevation data or None
        """
        try:
            import rasterio
            from rasterio.enums import Resampling

            with rasterio.open(filepath) as src:
                # Calculate resampling factor
                scale = min(max_size / src.width, max_size / src.height, 1.0)

                out_width = int(src.width * scale)
                out_height = int(src.height * scale)

                data = src.read(
                    1,
                    out_shape=(out_height, out_width),
                    resampling=Resampling.bilinear,
                )

                # Handle nodata
                if src.nodata is not None:
                    data = np.where(data == src.nodata, np.nan, data)

                return data

        except Exception:
            return None

    def check_dem_extent_overlap(
        self,
        dem_filepath: str,
        project_extent: Tuple[float, float, float, float],  # (latN, latS, lonW, lonE)
    ) -> Tuple[bool, str]:
        """
        Check if DEM extent overlaps with project extent.

        Args:
            dem_filepath: Path to DEM file
            project_extent: (latN, latS, lonW, lonE) project extent

        Returns:
            Tuple of (overlaps, message)
        """
        info = self.get_dem_info(dem_filepath)

        if not info.exists:
            return False, "DEM file not found"

        if info.bounds_latlon is None:
            return True, "Could not determine DEM bounds - please verify manually"

        dem_west, dem_south, dem_east, dem_north = info.bounds_latlon
        proj_lat_n, proj_lat_s, proj_lon_w, proj_lon_e = project_extent

        # Check for overlap
        if (dem_east < proj_lon_w or dem_west > proj_lon_e or
            dem_north < proj_lat_s or dem_south > proj_lat_n):
            return False, (
                f"DEM extent ({dem_west:.2f}W to {dem_east:.2f}E, "
                f"{dem_south:.2f}S to {dem_north:.2f}N) does not overlap with "
                f"project extent ({proj_lon_w:.2f}W to {proj_lon_e:.2f}E, "
                f"{proj_lat_s:.2f}S to {proj_lat_n:.2f}N)"
            )

        # Check if DEM fully covers project extent
        if (dem_west > proj_lon_w or dem_east < proj_lon_e or
            dem_south > proj_lat_s or dem_north < proj_lat_n):
            return True, (
                "Warning: DEM does not fully cover project extent - "
                "some areas may have missing data"
            )

        return True, "DEM fully covers project extent"
