"""Service modules for the TopoPyScale webapp."""

# Lazy imports to avoid circular import issues
def __getattr__(name):
    if name == "ConfigManager":
        from .config_manager import ConfigManager
        return ConfigManager
    elif name == "SimulationRunner":
        from .simulation_runner import SimulationRunner
        return SimulationRunner
    elif name == "SimulationStatus":
        from .simulation_runner import SimulationStatus
        return SimulationStatus
    elif name == "DEMService":
        from .dem_service import DEMService
        return DEMService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ["ConfigManager", "SimulationRunner", "SimulationStatus", "DEMService"]
