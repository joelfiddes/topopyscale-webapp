#!/usr/bin/env python
"""
TopoPyScale Web Application Launcher

This script launches the Streamlit-based web interface for TopoPyScale.

Usage:
    python run_webapp.py [--port PORT] [--no-browser]

Options:
    --port PORT       Port to run the server on (default: 8501)
    --no-browser      Don't open the browser automatically
"""

import sys
import os
import argparse
import subprocess
from pathlib import Path


def find_app_path():
    """Find the path to the main app.py file."""
    # First, try relative to this script
    script_dir = Path(__file__).parent
    app_path = script_dir / 'TopoPyScale' / 'webapp' / 'app.py'

    if app_path.exists():
        return app_path

    # Try if TopoPyScale is installed as a package
    try:
        import TopoPyScale
        package_dir = Path(TopoPyScale.__file__).parent
        app_path = package_dir / 'webapp' / 'app.py'
        if app_path.exists():
            return app_path
    except ImportError:
        pass

    return None


def check_dependencies():
    """Check if required dependencies are installed."""
    missing = []

    try:
        import streamlit
    except ImportError:
        missing.append('streamlit')

    try:
        import plotly
    except ImportError:
        missing.append('plotly')

    if missing:
        print("Missing required dependencies:")
        for dep in missing:
            print(f"  - {dep}")
        print("\nInstall them with:")
        print(f"  pip install {' '.join(missing)}")
        return False

    return True


def main():
    parser = argparse.ArgumentParser(
        description='Launch the TopoPyScale web interface',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        '--port',
        type=int,
        default=8501,
        help='Port to run the server on (default: 8501)',
    )
    parser.add_argument(
        '--no-browser',
        action='store_true',
        help="Don't open the browser automatically",
    )
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Run in debug mode',
    )

    args = parser.parse_args()

    # Check dependencies
    if not check_dependencies():
        sys.exit(1)

    # Find app path
    app_path = find_app_path()
    if app_path is None:
        print("Error: Could not find TopoPyScale webapp app.py")
        print("Make sure TopoPyScale is installed or run from the repository root.")
        sys.exit(1)

    print(f"Starting TopoPyScale Web Interface...")
    print(f"App path: {app_path}")
    print(f"Port: {args.port}")
    print()

    # Build streamlit command
    cmd = [
        sys.executable, '-m', 'streamlit', 'run',
        str(app_path),
        '--server.port', str(args.port),
    ]

    if args.no_browser:
        cmd.extend(['--server.headless', 'true'])

    if args.debug:
        cmd.extend(['--logger.level', 'debug'])

    # Set up environment
    env = os.environ.copy()

    # Add the project root to PYTHONPATH so imports work
    project_root = str(app_path.parent.parent.parent)
    if 'PYTHONPATH' in env:
        env['PYTHONPATH'] = f"{project_root}:{env['PYTHONPATH']}"
    else:
        env['PYTHONPATH'] = project_root

    print(f"URL: http://localhost:{args.port}")
    print()
    print("Press Ctrl+C to stop the server")
    print("-" * 50)

    try:
        subprocess.run(cmd, env=env)
    except KeyboardInterrupt:
        print("\nShutting down...")


if __name__ == '__main__':
    main()
