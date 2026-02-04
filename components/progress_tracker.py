"""
Progress tracker component for the TopoPyScale webapp.

Provides real-time visualization of simulation progress.
"""

import streamlit as st
from typing import Dict, Any, Optional
from datetime import datetime


def render_progress_tracker(status: Dict[str, Any], show_logs: bool = True):
    """
    Render the simulation progress tracker.

    Args:
        status: Simulation status dictionary from SimulationRunner
        show_logs: Whether to show the log output
    """
    overall_status = status.get('status', 'pending')
    overall_progress = status.get('overall_progress', 0.0)
    steps = status.get('steps', {})
    current_step = status.get('current_step')

    # Status indicator
    status_colors = {
        'pending': '🔵',
        'running': '🟡',
        'completed': '🟢',
        'failed': '🔴',
        'stopped': '🟠',
    }

    status_emoji = status_colors.get(overall_status, '⚪')

    # Header with overall status
    col1, col2 = st.columns([3, 1])
    with col1:
        st.subheader(f"{status_emoji} Simulation Status: {overall_status.title()}")
    with col2:
        if status.get('start_time'):
            start = datetime.fromisoformat(status['start_time'])
            if status.get('end_time'):
                end = datetime.fromisoformat(status['end_time'])
                duration = end - start
                st.caption(f"Duration: {str(duration).split('.')[0]}")
            else:
                elapsed = datetime.now() - start
                st.caption(f"Elapsed: {str(elapsed).split('.')[0]}")

    # Overall progress bar
    st.progress(overall_progress / 100.0, text=f"Overall Progress: {overall_progress:.1f}%")

    # Error message if failed
    if overall_status == 'failed' and status.get('error'):
        st.error(f"Error: {status['error']}")

    st.divider()

    # Step-by-step progress
    st.subheader("Workflow Steps")

    # Define step order
    step_order = [
        'GET_ERA5',
        'COMPUTE_DEM_PARAM',
        'EXTRACT_TOPO_PARAM',
        'COMPUTE_SOLAR_GEOM',
        'COMPUTE_HORIZON',
        'DOWNSCALE_CLIMATE',
        'EXPORT',
    ]

    for step_name in step_order:
        step = steps.get(step_name, {})
        step_status = step.get('status', 'pending')
        step_progress = step.get('progress', 0.0)
        description = step.get('description', step_name)
        message = step.get('message', '')
        error = step.get('error', '')

        # Determine icon and color
        if step_status == 'completed':
            icon = '✅'
            color = 'green'
        elif step_status == 'running':
            icon = '🔄'
            color = 'orange'
        elif step_status == 'failed':
            icon = '❌'
            color = 'red'
        else:  # pending
            icon = '⬜'
            color = 'gray'

        # Create expandable section for each step
        is_current = step_name == current_step

        with st.container():
            col1, col2, col3 = st.columns([0.5, 3, 1])

            with col1:
                st.write(icon)

            with col2:
                if is_current:
                    st.markdown(f"**{description}**")
                else:
                    st.write(description)

                if step_status == 'running':
                    st.progress(step_progress / 100.0)

                if message and step_status in ['running', 'completed']:
                    st.caption(message)

                if error:
                    st.error(error)

            with col3:
                if step_status == 'completed':
                    st.caption("Done")
                elif step_status == 'running':
                    st.caption(f"{step_progress:.0f}%")
                elif step_status == 'failed':
                    st.caption("Failed")

    # Log output
    if show_logs:
        st.divider()
        st.subheader("Log Output")

        logs = status.get('logs', [])
        if logs:
            # Show last 50 log entries
            log_text = '\n'.join(logs[-50:])
            st.code(log_text, language='text')
        else:
            st.caption("No log output yet")


def render_preflight_checklist(checks: Dict[str, bool]):
    """
    Render a pre-flight checklist before running simulation.

    Args:
        checks: Dictionary of check names and their status (True/False)
    """
    st.subheader("Pre-flight Checklist")

    all_passed = True

    for check_name, passed in checks.items():
        if passed:
            st.write(f"✅ {check_name}")
        else:
            st.write(f"❌ {check_name}")
            all_passed = False

    if all_passed:
        st.success("All checks passed! Ready to run simulation.")
    else:
        st.warning("Some checks failed. Please resolve issues before running.")

    return all_passed


def render_step_details(step: Dict[str, Any]):
    """
    Render detailed information about a single step.

    Args:
        step: Step dictionary with status information
    """
    status = step.get('status', 'pending')
    progress = step.get('progress', 0.0)
    message = step.get('message', '')
    error = step.get('error', '')
    start_time = step.get('start_time')
    end_time = step.get('end_time')

    # Status badge
    status_badges = {
        'pending': ('info', 'Pending'),
        'running': ('warning', 'Running'),
        'completed': ('success', 'Completed'),
        'failed': ('error', 'Failed'),
    }

    badge_type, badge_text = status_badges.get(status, ('info', status))

    if badge_type == 'success':
        st.success(badge_text)
    elif badge_type == 'warning':
        st.warning(badge_text)
    elif badge_type == 'error':
        st.error(badge_text)
    else:
        st.info(badge_text)

    # Progress
    if status == 'running':
        st.progress(progress / 100.0, text=f"{progress:.1f}%")

    # Times
    if start_time:
        start = datetime.fromisoformat(start_time)
        st.caption(f"Started: {start.strftime('%H:%M:%S')}")

    if end_time:
        end = datetime.fromisoformat(end_time)
        st.caption(f"Ended: {end.strftime('%H:%M:%S')}")

        if start_time:
            duration = end - start
            st.caption(f"Duration: {str(duration).split('.')[0]}")

    # Message
    if message:
        st.write(message)

    # Error
    if error:
        st.error(error)


def render_mini_progress(status: Dict[str, Any]) -> str:
    """
    Render a minimal progress indicator for the sidebar.

    Args:
        status: Simulation status dictionary

    Returns:
        Status string for display
    """
    overall_status = status.get('status', 'pending')
    overall_progress = status.get('overall_progress', 0.0)

    status_icons = {
        'pending': '⬜',
        'running': '🔄',
        'completed': '✅',
        'failed': '❌',
        'stopped': '🛑',
    }

    icon = status_icons.get(overall_status, '⬜')

    if overall_status == 'running':
        return f"{icon} Running ({overall_progress:.0f}%)"
    elif overall_status == 'completed':
        return f"{icon} Completed"
    elif overall_status == 'failed':
        return f"{icon} Failed"
    elif overall_status == 'stopped':
        return f"{icon} Stopped"
    else:
        return f"{icon} Ready"
