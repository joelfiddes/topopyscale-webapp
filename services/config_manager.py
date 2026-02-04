"""
Configuration manager for TopoPyScale webapp.

Handles YAML generation, validation, loading, and saving of configuration files.
"""

import yaml
from pathlib import Path
from datetime import date, datetime
from typing import Dict, Any, Optional, Tuple, List
import copy

import sys
from pathlib import Path as _Path

# Add parent directory to path for imports when running standalone
_webapp_dir = str(_Path(__file__).parent.parent)
if _webapp_dir not in sys.path:
    sys.path.insert(0, _webapp_dir)

from utils.validators import validate_config


def get_default_config() -> Dict[str, Any]:
    """
    Return the default configuration structure for TopoPyScale.

    Returns:
        Dictionary with default configuration values
    """
    return {
        'project': {
            'name': 'My TopoPyScale Project',
            'description': 'Downscaling climate data to hillslope scale',
            'authors': ['Author Name'],
            'date': date.today().strftime('%Y-%m-%d'),
            'directory': None,
            'start': (date.today().replace(year=date.today().year - 1)).strftime('%Y-%m-%d'),
            'end': date.today().strftime('%Y-%m-%d'),
            'split': {
                'IO': False,
                'time': 2,
                'space': None,
            },
            'climate': 'era5',
            'extent': None,
            'parallelization': {
                'downscaling_method': 'multicore',
                'setting': {
                    'multicore': {
                        'CPU_cores': 4,
                    },
                    'dask': {
                        'n_workers': 4,
                        'threads_per_worker': 1,
                        'memory_target_fraction': 0.95,
                        'memory_limit': '2GB',
                    },
                },
            },
        },
        'climate': {
            'precip_lapse_rate': False,
            'era5': {
                'path': 'inputs/climate/',
                'product': 'reanalysis',
                'timestep': '1H',
                'plevels': [700, 750, 775, 800, 825, 850, 875, 900, 925, 950, 975, 1000],
                'download_threads': 4,
                'realtime': False,
                'data_repository': 'cds',
                'cds_output_format': 'netcdf',
                'cds_download_format': 'unarchived',
                'rm_daily': False,
                'zarr_store': None,
            },
        },
        'dem': {
            'path': None,
            'file': 'dem.tif',
            'epsg': 32632,
            'horizon_increments': 10,
            'solar_position_method': 'nrel_numpy',
        },
        'sampling': {
            'method': 'toposub',
            'points': {
                'csv_file': 'pt_list.csv',
                'epsg': 4326,
                'name_column': None,
            },
            'toposub': {
                'clustering_method': 'minibatchkmean',
                'n_clusters': 50,
                'random_seed': 2,
                'clustering_features': {
                    'x': 1,
                    'y': 1,
                    'elevation': 1,
                    'slope': 1,
                    'aspect_cos': 1,
                    'aspect_sin': 1,
                    'svf': 1,
                },
                'clustering_mask': None,
                'clustering_groups': None,
            },
        },
        'toposcale': {
            'interpolation_method': 'idw',
            'LW_terrain_contribution': True,
        },
        'outputs': {
            'directory': 'outputs',
            'variables': 'all',
            'file': {
                'clean_outputs': False,
                'clean_FSM': True,
                'df_centroids': 'df_centroids.pck',
                'ds_param': 'ds_param.nc',
                'ds_solar': 'ds_solar.nc',
                'da_horizon': 'da_horizon.nc',
                'landform': 'landform.tif',
                'downscaled_pt': 'down_pt_*.nc',
                'zarr_store': None,
            },
        },
        'clean_up': {
            'rm_tmp_dirs': True,
        },
    }


class ConfigManager:
    """
    Manages TopoPyScale configuration creation, validation, and I/O.
    """

    def __init__(self):
        """Initialize ConfigManager with default configuration."""
        self._config = get_default_config()
        self._validation_errors: List[str] = []

    @property
    def config(self) -> Dict[str, Any]:
        """Return the current configuration."""
        return self._config

    @config.setter
    def config(self, value: Dict[str, Any]):
        """Set the configuration."""
        self._config = value

    @property
    def validation_errors(self) -> List[str]:
        """Return the list of validation errors."""
        return self._validation_errors

    def reset_to_defaults(self):
        """Reset configuration to default values."""
        self._config = get_default_config()
        self._validation_errors = []

    def update_section(self, section: str, values: Dict[str, Any]):
        """
        Update a specific section of the configuration.

        Args:
            section: Section name (e.g., 'project', 'dem', 'sampling')
            values: Dictionary of values to update
        """
        if section in self._config:
            self._deep_update(self._config[section], values)
        else:
            self._config[section] = values

    def _deep_update(self, target: Dict, source: Dict):
        """
        Recursively update a nested dictionary.

        Args:
            target: Dictionary to update
            source: Dictionary with new values
        """
        for key, value in source.items():
            if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                self._deep_update(target[key], value)
            else:
                target[key] = value

    def get_value(self, *keys) -> Any:
        """
        Get a value from the configuration using a path of keys.

        Args:
            *keys: Variable number of keys forming the path

        Returns:
            The value at the specified path, or None if not found
        """
        current = self._config
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return None
        return current

    def set_value(self, *keys_and_value):
        """
        Set a value in the configuration using a path of keys.

        Args:
            *keys_and_value: Variable number of keys followed by the value
        """
        if len(keys_and_value) < 2:
            raise ValueError("Must provide at least one key and a value")

        keys = keys_and_value[:-1]
        value = keys_and_value[-1]

        current = self._config
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]

        current[keys[-1]] = value

    def validate(self) -> Tuple[bool, List[str]]:
        """
        Validate the current configuration.

        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        is_valid, self._validation_errors = validate_config(self._config)
        return is_valid, self._validation_errors

    def to_yaml(self) -> str:
        """
        Convert the configuration to YAML string.

        Returns:
            YAML formatted string
        """
        # Create a copy to avoid modifying the original
        config_copy = copy.deepcopy(self._config)

        # Clean up None values for cleaner YAML output
        def clean_none(d):
            if isinstance(d, dict):
                return {k: clean_none(v) for k, v in d.items() if v is not None}
            elif isinstance(d, list):
                return [clean_none(i) for i in d if i is not None]
            return d

        cleaned_config = clean_none(config_copy)

        return yaml.dump(
            cleaned_config,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
        )

    def save_to_file(self, filepath: str) -> bool:
        """
        Save the configuration to a YAML file.

        Args:
            filepath: Path to save the configuration file

        Returns:
            True if successful, False otherwise
        """
        try:
            yaml_content = self.to_yaml()
            with open(filepath, 'w') as f:
                f.write(yaml_content)
            return True
        except Exception as e:
            self._validation_errors.append(f"Failed to save config: {str(e)}")
            return False

    def load_from_file(self, filepath: str) -> bool:
        """
        Load configuration from a YAML file.

        Args:
            filepath: Path to the configuration file

        Returns:
            True if successful, False otherwise
        """
        try:
            with open(filepath, 'r') as f:
                loaded_config = yaml.safe_load(f)

            if not isinstance(loaded_config, dict):
                self._validation_errors.append("Invalid configuration file format")
                return False

            # Merge with defaults to ensure all required fields exist
            default_config = get_default_config()
            self._deep_update(default_config, loaded_config)
            self._config = default_config

            return True
        except yaml.YAMLError as e:
            self._validation_errors.append(f"YAML parsing error: {str(e)}")
            return False
        except FileNotFoundError:
            self._validation_errors.append(f"Configuration file not found: {filepath}")
            return False
        except Exception as e:
            self._validation_errors.append(f"Failed to load config: {str(e)}")
            return False

    def load_from_string(self, yaml_string: str) -> bool:
        """
        Load configuration from a YAML string.

        Args:
            yaml_string: YAML formatted string

        Returns:
            True if successful, False otherwise
        """
        try:
            loaded_config = yaml.safe_load(yaml_string)

            if not isinstance(loaded_config, dict):
                self._validation_errors.append("Invalid configuration format")
                return False

            # Merge with defaults to ensure all required fields exist
            default_config = get_default_config()
            self._deep_update(default_config, loaded_config)
            self._config = default_config

            return True
        except yaml.YAMLError as e:
            self._validation_errors.append(f"YAML parsing error: {str(e)}")
            return False
        except Exception as e:
            self._validation_errors.append(f"Failed to parse config: {str(e)}")
            return False

    def get_project_directory(self) -> Optional[Path]:
        """
        Get the project directory as a Path object.

        Returns:
            Path to project directory or None if not set
        """
        directory = self.get_value('project', 'directory')
        if directory:
            return Path(directory)
        return None

    def set_project_directory(self, directory: str):
        """
        Set the project directory and create standard subdirectories.

        Args:
            directory: Path to project directory
        """
        self.set_value('project', 'directory', directory)

        # Update relative paths if needed
        project_dir = Path(directory)

        # Set default paths relative to project directory
        if not self.get_value('dem', 'path'):
            self.set_value('dem', 'path', str(project_dir / 'inputs' / 'dem'))

        if not self.get_value('climate', 'era5', 'path'):
            self.set_value('climate', 'era5', 'path', 'inputs/climate/')

        if not self.get_value('outputs', 'directory'):
            self.set_value('outputs', 'directory', 'outputs')

    def create_project_structure(self, base_dir: str) -> bool:
        """
        Create the standard project directory structure.

        Args:
            base_dir: Base directory for the project

        Returns:
            True if successful, False otherwise
        """
        try:
            base_path = Path(base_dir)

            # Create directories
            dirs_to_create = [
                base_path / 'inputs' / 'dem',
                base_path / 'inputs' / 'climate',
                base_path / 'outputs',
                base_path / 'outputs' / 'tmp',
                base_path / 'outputs' / 'downscaled',
            ]

            for dir_path in dirs_to_create:
                dir_path.mkdir(parents=True, exist_ok=True)

            self.set_project_directory(str(base_path))
            return True

        except Exception as e:
            self._validation_errors.append(f"Failed to create project structure: {str(e)}")
            return False

    def get_extent_list(self) -> Optional[List[float]]:
        """
        Get the extent as a list [latN, latS, lonW, lonE].

        Returns:
            List of extent coordinates or None
        """
        extent = self.get_value('project', 'extent')
        if isinstance(extent, list) and len(extent) == 4:
            return extent
        elif isinstance(extent, dict):
            return [
                extent.get('latN'),
                extent.get('latS'),
                extent.get('lonW'),
                extent.get('lonE'),
            ]
        return None

    def set_extent(self, lat_n: float, lat_s: float, lon_w: float, lon_e: float):
        """
        Set the project extent.

        Args:
            lat_n: North latitude
            lat_s: South latitude
            lon_w: West longitude
            lon_e: East longitude
        """
        self.set_value('project', 'extent', [lat_n, lat_s, lon_w, lon_e])
