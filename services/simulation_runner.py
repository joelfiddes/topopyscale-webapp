"""
Simulation runner for TopoPyScale webapp.

Handles background execution of TopoPyScale workflow with progress tracking.
"""

import threading
import queue
import time
import json
import traceback
from pathlib import Path
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field, asdict
import io
import sys


class SimulationStatus(Enum):
    """Status of a simulation step or the overall simulation."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


@dataclass
class SimulationStep:
    """Represents a single step in the simulation workflow."""
    name: str
    description: str
    weight: float  # Percentage of total progress (0-100)
    status: SimulationStatus = SimulationStatus.PENDING
    progress: float = 0.0  # Progress within this step (0-100)
    message: str = ""
    error: str = ""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'name': self.name,
            'description': self.description,
            'weight': self.weight,
            'status': self.status.value,
            'progress': self.progress,
            'message': self.message,
            'error': self.error,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
        }


@dataclass
class SimulationState:
    """Complete state of a simulation run."""
    status: SimulationStatus = SimulationStatus.PENDING
    overall_progress: float = 0.0
    current_step: Optional[str] = None
    steps: Dict[str, SimulationStep] = field(default_factory=dict)
    logs: List[str] = field(default_factory=list)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error: str = ""

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'status': self.status.value,
            'overall_progress': self.overall_progress,
            'current_step': self.current_step,
            'steps': {k: v.to_dict() for k, v in self.steps.items()},
            'logs': self.logs[-100:],  # Keep last 100 log entries
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'error': self.error,
        }

    def calculate_overall_progress(self):
        """Calculate overall progress based on step weights and progress."""
        total = 0.0
        for step in self.steps.values():
            if step.status == SimulationStatus.COMPLETED:
                total += step.weight
            elif step.status == SimulationStatus.RUNNING:
                total += step.weight * (step.progress / 100.0)
        self.overall_progress = min(100.0, total)


# Define the standard workflow steps
WORKFLOW_STEPS = [
    SimulationStep(
        name="GET_ERA5",
        description="Download ERA5 climate data",
        weight=15.0,
    ),
    SimulationStep(
        name="COMPUTE_DEM_PARAM",
        description="Compute DEM parameters (slope, aspect, SVF)",
        weight=10.0,
    ),
    SimulationStep(
        name="EXTRACT_TOPO_PARAM",
        description="Extract topographic parameters / clustering",
        weight=10.0,
    ),
    SimulationStep(
        name="COMPUTE_SOLAR_GEOM",
        description="Compute solar geometry",
        weight=15.0,
    ),
    SimulationStep(
        name="COMPUTE_HORIZON",
        description="Compute horizon angles",
        weight=10.0,
    ),
    SimulationStep(
        name="DOWNSCALE_CLIMATE",
        description="Downscale climate variables",
        weight=35.0,
    ),
    SimulationStep(
        name="EXPORT",
        description="Export to model formats",
        weight=5.0,
    ),
]


class LogCapture:
    """Captures stdout/stderr output for logging."""

    def __init__(self, callback: Callable[[str], None]):
        self.callback = callback
        self._original_stdout = None
        self._original_stderr = None

    def __enter__(self):
        self._original_stdout = sys.stdout
        self._original_stderr = sys.stderr
        sys.stdout = self
        sys.stderr = self
        return self

    def __exit__(self, *args):
        sys.stdout = self._original_stdout
        sys.stderr = self._original_stderr

    def write(self, text):
        if text.strip():  # Only capture non-empty text
            self.callback(text.strip())
        if self._original_stdout:
            self._original_stdout.write(text)

    def flush(self):
        if self._original_stdout:
            self._original_stdout.flush()


class SimulationRunner:
    """
    Runs TopoPyScale simulations in a background thread with progress tracking.
    """

    def __init__(self, config_path: str, project_dir: str):
        """
        Initialize the simulation runner.

        Args:
            config_path: Path to the YAML configuration file
            project_dir: Path to the project directory
        """
        self.config_path = config_path
        self.project_dir = Path(project_dir)
        self.state = SimulationState()
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._status_queue = queue.Queue()
        self._status_file = self.project_dir / 'outputs' / '.simulation_status.json'

        # Initialize steps
        for step_template in WORKFLOW_STEPS:
            self.state.steps[step_template.name] = SimulationStep(
                name=step_template.name,
                description=step_template.description,
                weight=step_template.weight,
            )

    def _log(self, message: str):
        """Add a log message."""
        timestamp = datetime.now().strftime('%H:%M:%S')
        log_entry = f"[{timestamp}] {message}"
        self.state.logs.append(log_entry)
        self._save_status()

    def _update_step(
        self,
        step_name: str,
        status: Optional[SimulationStatus] = None,
        progress: Optional[float] = None,
        message: Optional[str] = None,
        error: Optional[str] = None,
    ):
        """Update a step's status."""
        if step_name not in self.state.steps:
            return

        step = self.state.steps[step_name]

        if status is not None:
            step.status = status
            if status == SimulationStatus.RUNNING:
                step.start_time = datetime.now()
                self.state.current_step = step_name
            elif status in [SimulationStatus.COMPLETED, SimulationStatus.FAILED]:
                step.end_time = datetime.now()

        if progress is not None:
            step.progress = progress

        if message is not None:
            step.message = message
            self._log(f"{step_name}: {message}")

        if error is not None:
            step.error = error
            self._log(f"ERROR in {step_name}: {error}")

        self.state.calculate_overall_progress()
        self._save_status()

    def _save_status(self):
        """Save current status to file for persistence."""
        try:
            self._status_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self._status_file, 'w') as f:
                json.dump(self.state.to_dict(), f, indent=2)
        except Exception:
            pass  # Silently fail status save

    def load_status(self) -> bool:
        """
        Load status from file if exists.

        Returns:
            True if status was loaded, False otherwise
        """
        try:
            if self._status_file.exists():
                with open(self._status_file, 'r') as f:
                    data = json.load(f)

                self.state.status = SimulationStatus(data.get('status', 'pending'))
                self.state.overall_progress = data.get('overall_progress', 0.0)
                self.state.current_step = data.get('current_step')
                self.state.logs = data.get('logs', [])
                self.state.error = data.get('error', '')

                if data.get('start_time'):
                    self.state.start_time = datetime.fromisoformat(data['start_time'])
                if data.get('end_time'):
                    self.state.end_time = datetime.fromisoformat(data['end_time'])

                for name, step_data in data.get('steps', {}).items():
                    if name in self.state.steps:
                        step = self.state.steps[name]
                        step.status = SimulationStatus(step_data.get('status', 'pending'))
                        step.progress = step_data.get('progress', 0.0)
                        step.message = step_data.get('message', '')
                        step.error = step_data.get('error', '')

                return True
        except Exception:
            pass
        return False

    def get_status(self) -> Dict:
        """Get the current simulation status."""
        return self.state.to_dict()

    def is_running(self) -> bool:
        """Check if simulation is currently running."""
        return self._thread is not None and self._thread.is_alive()

    def can_start(self) -> tuple[bool, str]:
        """
        Check if simulation can be started.

        Returns:
            Tuple of (can_start, reason)
        """
        if self.is_running():
            return False, "Simulation is already running"

        if not Path(self.config_path).exists():
            return False, f"Configuration file not found: {self.config_path}"

        # Check for CDS API credentials
        cdsapirc = Path.home() / '.cdsapirc'
        if not cdsapirc.exists():
            return False, "CDS API credentials not found (~/.cdsapirc)"

        return True, ""

    def start(self, skip_era5: bool = False, skip_export: bool = False) -> bool:
        """
        Start the simulation in a background thread.

        Args:
            skip_era5: Skip ERA5 download (if data already exists)
            skip_export: Skip export step

        Returns:
            True if started successfully, False otherwise
        """
        can_start, reason = self.can_start()
        if not can_start:
            self._log(f"Cannot start simulation: {reason}")
            return False

        self._stop_event.clear()

        # Reset state
        self.state = SimulationState()
        for step_template in WORKFLOW_STEPS:
            self.state.steps[step_template.name] = SimulationStep(
                name=step_template.name,
                description=step_template.description,
                weight=step_template.weight,
            )

        self.state.status = SimulationStatus.RUNNING
        self.state.start_time = datetime.now()
        self._save_status()

        self._thread = threading.Thread(
            target=self._run_simulation,
            args=(skip_era5, skip_export),
            daemon=True,
        )
        self._thread.start()

        return True

    def stop(self):
        """Stop the running simulation."""
        if self.is_running():
            self._stop_event.set()
            self._log("Stop requested - waiting for current step to complete...")
            self.state.status = SimulationStatus.STOPPED
            self._save_status()

    def _check_stop(self) -> bool:
        """Check if stop was requested."""
        return self._stop_event.is_set()

    def _validate_and_fix_config(self):
        """
        Validate and fix common config issues before running Topoclass.

        Key fix: DefaultMunch.fromYAML returns {} for missing keys, which
        causes extent checks like 'if extent is not None' to pass incorrectly.
        We ensure extent is explicitly set to None when missing or empty.
        """
        import yaml

        with open(self.config_path, 'r') as f:
            config = yaml.safe_load(f)

        modified = False

        # Fix extent if it's malformed (empty dict, dict with None values, list with None, or missing)
        if 'project' in config:
            extent = config['project'].get('extent')

            # If extent is missing, explicitly set to None (DefaultMunch bug workaround)
            if 'extent' not in config['project']:
                config['project']['extent'] = None
                modified = True
                self._log("Added explicit extent: null to config")
            elif isinstance(extent, dict):
                # Check if dict has None values or is empty
                if not extent or any(v is None for v in extent.values()):
                    config['project']['extent'] = None
                    modified = True
                    self._log("Fixed malformed extent dict in config")
            elif isinstance(extent, list):
                # Check if list has None values
                if any(v is None for v in extent):
                    # Try to salvage valid values, otherwise set to None
                    valid_values = [v for v in extent if v is not None]
                    if len(valid_values) == 4:
                        config['project']['extent'] = valid_values
                    else:
                        config['project']['extent'] = None
                    modified = True
                    self._log("Fixed malformed extent list in config")

        if modified:
            with open(self.config_path, 'w') as f:
                yaml.dump(config, f, default_flow_style=False, sort_keys=False)

    def _run_simulation(self, skip_era5: bool, skip_export: bool):
        """
        Main simulation execution method (runs in background thread).
        """
        try:
            # Import TopoPyScale here to avoid loading at module import time
            import os
            original_dir = os.getcwd()

            # Disable tqdm progress bars to avoid broken pipe errors in background thread
            os.environ['TQDM_DISABLE'] = '1'

            try:
                # Change to project directory
                os.chdir(self.project_dir)

                from TopoPyScale.topoclass import Topoclass

                self._log("Initializing TopoPyScale...")

                # Validate and fix config before loading
                self._validate_and_fix_config()

                mp = Topoclass(self.config_path)

                # Step 1: Get ERA5 data
                if not skip_era5:
                    if self._check_stop():
                        return
                    self._update_step("GET_ERA5", SimulationStatus.RUNNING, message="Downloading ERA5 data...")
                    try:
                        mp.get_era5()
                        self._update_step("GET_ERA5", SimulationStatus.COMPLETED, progress=100, message="ERA5 data downloaded")
                    except Exception as e:
                        self._update_step("GET_ERA5", SimulationStatus.FAILED, error=str(e))
                        raise
                else:
                    self._update_step("GET_ERA5", SimulationStatus.COMPLETED, progress=100, message="Skipped (data exists)")

                # Step 2: Compute DEM parameters
                if self._check_stop():
                    return
                self._update_step("COMPUTE_DEM_PARAM", SimulationStatus.RUNNING, message="Computing DEM parameters...")
                try:
                    mp.compute_dem_param()
                    self._update_step("COMPUTE_DEM_PARAM", SimulationStatus.COMPLETED, progress=100, message="DEM parameters computed")
                except Exception as e:
                    self._update_step("COMPUTE_DEM_PARAM", SimulationStatus.FAILED, error=str(e))
                    raise

                # Step 3: Extract topo parameters / clustering
                if self._check_stop():
                    return
                self._update_step("EXTRACT_TOPO_PARAM", SimulationStatus.RUNNING, message="Extracting topographic parameters...")
                try:
                    mp.extract_topo_param()
                    self._update_step("EXTRACT_TOPO_PARAM", SimulationStatus.COMPLETED, progress=100, message="Topographic parameters extracted")
                except Exception as e:
                    self._update_step("EXTRACT_TOPO_PARAM", SimulationStatus.FAILED, error=str(e))
                    raise

                # Step 4: Compute solar geometry
                if self._check_stop():
                    return
                self._update_step("COMPUTE_SOLAR_GEOM", SimulationStatus.RUNNING, message="Computing solar geometry...")
                try:
                    mp.compute_solar_geometry()
                    self._update_step("COMPUTE_SOLAR_GEOM", SimulationStatus.COMPLETED, progress=100, message="Solar geometry computed")
                except Exception as e:
                    self._update_step("COMPUTE_SOLAR_GEOM", SimulationStatus.FAILED, error=str(e))
                    raise

                # Step 5: Compute horizon
                if self._check_stop():
                    return
                self._update_step("COMPUTE_HORIZON", SimulationStatus.RUNNING, message="Computing horizon angles...")
                try:
                    mp.compute_horizon()
                    self._update_step("COMPUTE_HORIZON", SimulationStatus.COMPLETED, progress=100, message="Horizon angles computed")
                except Exception as e:
                    self._update_step("COMPUTE_HORIZON", SimulationStatus.FAILED, error=str(e))
                    raise

                # Step 6: Downscale climate
                if self._check_stop():
                    return
                self._update_step("DOWNSCALE_CLIMATE", SimulationStatus.RUNNING, message="Downscaling climate data...")
                try:
                    mp.downscale_climate()
                    self._update_step("DOWNSCALE_CLIMATE", SimulationStatus.COMPLETED, progress=100, message="Climate data downscaled")
                except Exception as e:
                    self._update_step("DOWNSCALE_CLIMATE", SimulationStatus.FAILED, error=str(e))
                    raise

                # Step 7: Export (optional)
                if not skip_export:
                    if self._check_stop():
                        return
                    self._update_step("EXPORT", SimulationStatus.RUNNING, message="Exporting results...")
                    try:
                        # Default export to NetCDF
                        mp.to_netcdf()
                        self._update_step("EXPORT", SimulationStatus.COMPLETED, progress=100, message="Results exported")
                    except Exception as e:
                        self._update_step("EXPORT", SimulationStatus.FAILED, error=str(e))
                        raise
                else:
                    self._update_step("EXPORT", SimulationStatus.COMPLETED, progress=100, message="Skipped")

                # Simulation completed successfully
                self.state.status = SimulationStatus.COMPLETED
                self.state.end_time = datetime.now()
                self._log("Simulation completed successfully!")

            finally:
                os.chdir(original_dir)

        except Exception as e:
            self.state.status = SimulationStatus.FAILED
            self.state.error = str(e)
            self.state.end_time = datetime.now()
            self._log(f"Simulation failed: {str(e)}")
            self._log(traceback.format_exc())

        finally:
            self._save_status()


def check_prerequisites() -> Dict[str, bool]:
    """
    Check system prerequisites for running simulations.

    Returns:
        Dictionary with prerequisite names and their status
    """
    results = {}

    # Check CDS API credentials
    cdsapirc = Path.home() / '.cdsapirc'
    results['cds_credentials'] = cdsapirc.exists()

    # Check TopoPyScale installation
    try:
        import TopoPyScale
        results['topopyscale_installed'] = True
    except ImportError:
        results['topopyscale_installed'] = False

    # Check optional dependencies
    try:
        import rasterio
        results['rasterio_installed'] = True
    except ImportError:
        results['rasterio_installed'] = False

    try:
        import xarray
        results['xarray_installed'] = True
    except ImportError:
        results['xarray_installed'] = False

    return results
