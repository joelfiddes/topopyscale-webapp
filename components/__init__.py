"""UI components for the TopoPyScale webapp."""

# Lazy imports
def __getattr__(name):
    if name in ["render_project_tab", "render_climate_tab", "render_dem_tab",
                "render_sampling_tab", "render_toposcale_tab", "render_outputs_tab"]:
        from . import config_forms
        return getattr(config_forms, name)
    elif name == "render_progress_tracker":
        from . import progress_tracker
        return progress_tracker.render_progress_tracker
    elif name == "render_output_viewer":
        from . import output_viewer
        return output_viewer.render_output_viewer
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "render_project_tab",
    "render_climate_tab",
    "render_dem_tab",
    "render_sampling_tab",
    "render_toposcale_tab",
    "render_outputs_tab",
    "render_progress_tracker",
    "render_output_viewer",
]
