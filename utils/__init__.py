"""Utility functions for the TopoPyScale webapp."""

# Lazy imports
def __getattr__(name):
    if name in ["validate_date_range", "validate_extent", "validate_epsg",
                "validate_n_clusters", "validate_pressure_levels", "validate_config"]:
        from . import validators
        return getattr(validators, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "validate_date_range",
    "validate_extent",
    "validate_epsg",
    "validate_n_clusters",
    "validate_pressure_levels",
    "validate_config",
]
