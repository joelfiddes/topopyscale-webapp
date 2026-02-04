"""
Interactive map picker component for the TopoPyScale webapp.

Provides map-based selection of:
- Geographic extent (bounding box)
- Point locations for sampling
"""

import streamlit as st
import folium
from folium.plugins import Draw
from streamlit_folium import st_folium
from typing import Dict, Any, Optional, List, Tuple
import json


def render_extent_map(
    initial_extent: Optional[Tuple[float, float, float, float]] = None,
    center: Optional[Tuple[float, float]] = None,
    zoom: int = 5,
    height: int = 500,
    key: str = "extent_map",
) -> Optional[Dict[str, float]]:
    """
    Render an interactive map for selecting a geographic extent.

    Users can draw a rectangle to define the bounding box.

    Args:
        initial_extent: Initial extent as (lat_n, lat_s, lon_w, lon_e)
        center: Map center as (lat, lon). If None, uses initial_extent center or defaults
        zoom: Initial zoom level
        height: Map height in pixels
        key: Unique key for the Streamlit component

    Returns:
        Dictionary with keys 'latN', 'latS', 'lonW', 'lonE' or None if no selection
    """
    # Determine map center
    if center is not None:
        map_center = center
    elif initial_extent is not None:
        lat_n, lat_s, lon_w, lon_e = initial_extent
        map_center = ((lat_n + lat_s) / 2, (lon_w + lon_e) / 2)
    else:
        map_center = (60.0, 10.0)  # Default: Norway

    # Create folium map
    m = folium.Map(
        location=map_center,
        zoom_start=zoom,
        tiles="OpenStreetMap",
    )

    # Add additional tile layers
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Esri',
        name='Satellite',
    ).add_to(m)

    folium.TileLayer(
        tiles='https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
        attr='OpenTopoMap',
        name='Topographic',
    ).add_to(m)

    # Add layer control
    folium.LayerControl().add_to(m)

    # Add drawing tools (only rectangle)
    draw = Draw(
        draw_options={
            'polyline': False,
            'polygon': False,
            'circle': False,
            'marker': False,
            'circlemarker': False,
            'rectangle': {
                'shapeOptions': {
                    'color': '#ff7800',
                    'weight': 2,
                    'fillOpacity': 0.2,
                }
            },
        },
        edit_options={'edit': True, 'remove': True},
    )
    draw.add_to(m)

    # Add initial extent rectangle if provided
    if initial_extent is not None:
        lat_n, lat_s, lon_w, lon_e = initial_extent
        if all(v != 0 for v in [lat_n, lat_s, lon_w, lon_e]):
            folium.Rectangle(
                bounds=[[lat_s, lon_w], [lat_n, lon_e]],
                color='#3388ff',
                weight=2,
                fill=True,
                fillOpacity=0.2,
                popup='Current Extent',
            ).add_to(m)

    # Render map
    st.caption("Draw a rectangle on the map to define the extent")
    output = st_folium(
        m,
        width=None,
        height=height,
        key=key,
        returned_objects=["all_drawings"],
    )

    # Process drawn rectangle
    if output and output.get("all_drawings"):
        drawings = output["all_drawings"]
        # Get the last drawn rectangle
        for drawing in reversed(drawings):
            if drawing.get("geometry", {}).get("type") == "Polygon":
                coords = drawing["geometry"]["coordinates"][0]
                # Extract bounds from polygon coordinates
                lons = [c[0] for c in coords]
                lats = [c[1] for c in coords]
                return {
                    'latN': max(lats),
                    'latS': min(lats),
                    'lonW': min(lons),
                    'lonE': max(lons),
                }

    return None


def render_points_map(
    initial_points: Optional[List[Dict[str, Any]]] = None,
    extent: Optional[Tuple[float, float, float, float]] = None,
    center: Optional[Tuple[float, float]] = None,
    zoom: int = 8,
    height: int = 500,
    key: str = "points_map",
) -> List[Dict[str, Any]]:
    """
    Render an interactive map for selecting point locations.

    Users can click to add points or draw markers.

    Args:
        initial_points: List of initial points as [{'name': str, 'x': lon, 'y': lat}, ...]
        extent: Extent to fit map to as (lat_n, lat_s, lon_w, lon_e)
        center: Map center as (lat, lon)
        zoom: Initial zoom level
        height: Map height in pixels
        key: Unique key for the Streamlit component

    Returns:
        List of points as [{'name': str, 'x': lon, 'y': lat, 'id': int}, ...]
    """
    # Determine map center
    if center is not None:
        map_center = center
    elif extent is not None:
        lat_n, lat_s, lon_w, lon_e = extent
        map_center = ((lat_n + lat_s) / 2, (lon_w + lon_e) / 2)
    elif initial_points:
        avg_lat = sum(p.get('y', p.get('lat', 0)) for p in initial_points) / len(initial_points)
        avg_lon = sum(p.get('x', p.get('lon', 0)) for p in initial_points) / len(initial_points)
        map_center = (avg_lat, avg_lon)
    else:
        map_center = (60.0, 10.0)

    # Create folium map
    m = folium.Map(
        location=map_center,
        zoom_start=zoom,
        tiles="OpenStreetMap",
    )

    # Add tile layers
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Esri',
        name='Satellite',
    ).add_to(m)

    folium.TileLayer(
        tiles='https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
        attr='OpenTopoMap',
        name='Topographic',
    ).add_to(m)

    folium.LayerControl().add_to(m)

    # Add drawing tools (only markers)
    draw = Draw(
        draw_options={
            'polyline': False,
            'polygon': False,
            'circle': False,
            'marker': True,
            'circlemarker': False,
            'rectangle': False,
        },
        edit_options={'edit': True, 'remove': True},
    )
    draw.add_to(m)

    # Add extent rectangle if provided
    if extent is not None:
        lat_n, lat_s, lon_w, lon_e = extent
        if all(v != 0 for v in [lat_n, lat_s, lon_w, lon_e]):
            folium.Rectangle(
                bounds=[[lat_s, lon_w], [lat_n, lon_e]],
                color='#3388ff',
                weight=2,
                fill=False,
                popup='Project Extent',
            ).add_to(m)

    # Add existing points
    if initial_points:
        for i, pt in enumerate(initial_points):
            lat = pt.get('y', pt.get('lat', 0))
            lon = pt.get('x', pt.get('lon', 0))
            name = pt.get('name', pt.get('point_name', f'Point {i+1}'))

            folium.Marker(
                location=[lat, lon],
                popup=f"{name}<br>Lat: {lat:.4f}<br>Lon: {lon:.4f}",
                tooltip=name,
                icon=folium.Icon(color='blue', icon='info-sign'),
            ).add_to(m)

    # Render map
    st.caption("Click the marker tool and click on the map to add points. Use the edit/delete tools to modify.")
    output = st_folium(
        m,
        width=None,
        height=height,
        key=key,
        returned_objects=["all_drawings"],
    )

    # Collect all points
    points = []

    # Add initial points
    if initial_points:
        for i, pt in enumerate(initial_points):
            points.append({
                'id': i + 1,
                'name': pt.get('name', pt.get('point_name', f'Point {i+1}')),
                'x': pt.get('x', pt.get('lon', 0)),
                'y': pt.get('y', pt.get('lat', 0)),
            })

    # Add newly drawn points
    if output and output.get("all_drawings"):
        existing_ids = {p['id'] for p in points}
        next_id = max(existing_ids) + 1 if existing_ids else 1

        for drawing in output["all_drawings"]:
            geom = drawing.get("geometry", {})
            if geom.get("type") == "Point":
                lon, lat = geom["coordinates"]
                points.append({
                    'id': next_id,
                    'name': f'Point {next_id}',
                    'x': lon,
                    'y': lat,
                })
                next_id += 1

    return points


def render_combined_map(
    mode: str = "extent",  # "extent", "points", or "both"
    initial_extent: Optional[Tuple[float, float, float, float]] = None,
    initial_points: Optional[List[Dict[str, Any]]] = None,
    center: Optional[Tuple[float, float]] = None,
    zoom: int = 6,
    height: int = 500,
    key: str = "combined_map",
) -> Dict[str, Any]:
    """
    Render an interactive map that can handle both extent selection and point placement.

    Args:
        mode: "extent" for rectangle drawing, "points" for markers, "both" for all
        initial_extent: Initial extent as (lat_n, lat_s, lon_w, lon_e)
        initial_points: List of initial points
        center: Map center as (lat, lon)
        zoom: Initial zoom level
        height: Map height in pixels
        key: Unique key for the Streamlit component

    Returns:
        Dictionary with 'extent' and/or 'points' depending on mode
    """
    # Determine map center
    if center is not None:
        map_center = center
    elif initial_extent is not None:
        lat_n, lat_s, lon_w, lon_e = initial_extent
        map_center = ((lat_n + lat_s) / 2, (lon_w + lon_e) / 2)
    elif initial_points:
        avg_lat = sum(p.get('y', p.get('lat', 0)) for p in initial_points) / len(initial_points)
        avg_lon = sum(p.get('x', p.get('lon', 0)) for p in initial_points) / len(initial_points)
        map_center = (avg_lat, avg_lon)
    else:
        map_center = (60.0, 10.0)

    # Create map
    m = folium.Map(
        location=map_center,
        zoom_start=zoom,
        tiles="OpenStreetMap",
    )

    # Add tile layers
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Esri',
        name='Satellite',
    ).add_to(m)

    folium.TileLayer(
        tiles='https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
        attr='OpenTopoMap',
        name='Topographic',
    ).add_to(m)

    folium.LayerControl().add_to(m)

    # Configure draw options based on mode
    draw_options = {
        'polyline': False,
        'polygon': False,
        'circle': False,
        'marker': mode in ['points', 'both'],
        'circlemarker': False,
        'rectangle': mode in ['extent', 'both'],
    }

    if draw_options['rectangle']:
        draw_options['rectangle'] = {
            'shapeOptions': {
                'color': '#ff7800',
                'weight': 2,
                'fillOpacity': 0.2,
            }
        }

    draw = Draw(
        draw_options=draw_options,
        edit_options={'edit': True, 'remove': True},
    )
    draw.add_to(m)

    # Add initial extent
    if initial_extent is not None:
        lat_n, lat_s, lon_w, lon_e = initial_extent
        if all(v != 0 for v in [lat_n, lat_s, lon_w, lon_e]):
            folium.Rectangle(
                bounds=[[lat_s, lon_w], [lat_n, lon_e]],
                color='#3388ff',
                weight=2,
                fill=True,
                fillOpacity=0.1,
                popup='Current Extent',
            ).add_to(m)

    # Add initial points
    if initial_points:
        for i, pt in enumerate(initial_points):
            lat = pt.get('y', pt.get('lat', 0))
            lon = pt.get('x', pt.get('lon', 0))
            name = pt.get('name', pt.get('point_name', f'Point {i+1}'))

            folium.Marker(
                location=[lat, lon],
                popup=f"{name}<br>Lat: {lat:.4f}<br>Lon: {lon:.4f}",
                tooltip=name,
                icon=folium.Icon(color='blue', icon='info-sign'),
            ).add_to(m)

    # Instructions
    if mode == "extent":
        st.caption("Use the rectangle tool to draw the project extent")
    elif mode == "points":
        st.caption("Use the marker tool to add sampling points")
    else:
        st.caption("Use rectangle for extent, markers for sampling points")

    # Render map
    output = st_folium(
        m,
        width=None,
        height=height,
        key=key,
        returned_objects=["all_drawings"],
    )

    result = {'extent': None, 'points': []}

    if output and output.get("all_drawings"):
        for drawing in output["all_drawings"]:
            geom = drawing.get("geometry", {})

            # Handle rectangle (extent)
            if geom.get("type") == "Polygon" and mode in ['extent', 'both']:
                coords = geom["coordinates"][0]
                lons = [c[0] for c in coords]
                lats = [c[1] for c in coords]
                result['extent'] = {
                    'latN': max(lats),
                    'latS': min(lats),
                    'lonW': min(lons),
                    'lonE': max(lons),
                }

            # Handle marker (point)
            elif geom.get("type") == "Point" and mode in ['points', 'both']:
                lon, lat = geom["coordinates"]
                point_id = len(result['points']) + 1
                result['points'].append({
                    'id': point_id,
                    'name': f'Point {point_id}',
                    'x': lon,
                    'y': lat,
                })

    # Add initial points to result if no new ones drawn
    if not result['points'] and initial_points:
        for i, pt in enumerate(initial_points):
            result['points'].append({
                'id': i + 1,
                'name': pt.get('name', pt.get('point_name', f'Point {i+1}')),
                'x': pt.get('x', pt.get('lon', 0)),
                'y': pt.get('y', pt.get('lat', 0)),
            })

    return result
