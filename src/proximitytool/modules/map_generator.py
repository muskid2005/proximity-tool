
"""
Map Generation Module.

Generates and saves a PNG map showing building proximity
and facility coverage analysis results.

Contributor: Olaribigbe Olamiposi
Task 7: Map Generation
"""

import logging
import math
from pathlib import Path

import geopandas as gpd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from mpl_toolkits.axes_grid1.anchored_artists import AnchoredSizeBar


logger = logging.getLogger(__name__)


def generate_map(
    layer,
    proximity_results,
    threshold_distance,
    study_area="Study Area"
):
    """
    Generate a PNG map of building proximity results.

    Parameters
    ----------
    layer : list
        Prepared layer dictionaries containing facility
        and optional boundary layers.

    proximity_results : geopandas.GeoDataFrame
        Results returned by building_proximity().

    threshold_distance : float
        Facility coverage distance in metres.

    output_path : str
        Destination of the generated PNG map.

    study_area : str
        Name of the study area.

    Returns
    -------
    pathlib.Path
        Path to the saved PNG map.
    """

    logger.info("Starting map generation")

    target_layer = None
    boundary_layer = None
    output_path= f"outputs/maps/{study_area}_proximity_map.png"
    # Retrieve facilities and study area boundary.
    for item in layer:

        if item["label"] == "TARGET_LAYER":
            target_layer = item["data"]

        elif item["label"] == "BOUNDARY_LAYER":
            boundary_layer = item["data"]

    # Validate analysis results.
    if not isinstance(proximity_results, gpd.GeoDataFrame):
        raise ValueError("Invalid proximity analysis results")

    if proximity_results.empty:
        raise ValueError("No building results available to map")

    if not isinstance(target_layer, gpd.GeoDataFrame):
        raise ValueError("Facility layer is missing or invalid")

    if target_layer.empty:
        raise ValueError("No facilities available to map")

    required_columns = {
        "distance_m",
        "within_reach",
        "coverage_status"
    }

    missing = required_columns - set(proximity_results.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    if proximity_results["within_reach"].isna().any():
        raise ValueError("Coverage classifications contain missing values")

    if not proximity_results["within_reach"].isin([True, False]).all():
        raise ValueError("Invalid building coverage classifications")

    # Validate the distance threshold.
    threshold_distance = float(threshold_distance)

    if not math.isfinite(threshold_distance) or threshold_distance < 0:
        raise ValueError("Invalid threshold distance")

    # Validate the CRS.
    if proximity_results.crs is None or target_layer.crs is None:
        raise ValueError("Map layers must have a defined CRS")

    if not proximity_results.crs.is_projected:
        raise ValueError("Map generation requires a projected CRS")

    axes = proximity_results.crs.axis_info[:2]

    if len(axes) != 2 or not all(
        math.isclose(axis.unit_conversion_factor, 1.0)
        for axis in axes
    ):
        raise ValueError("Map CRS must use metres")

    # Ensure matching coordinate systems.
    if target_layer.crs != proximity_results.crs:
        target_layer = target_layer.to_crs(
            proximity_results.crs
        )

    if boundary_layer is not None:

        if boundary_layer.crs is None:
            raise ValueError("Boundary layer has no CRS")

        if boundary_layer.crs != proximity_results.crs:
            boundary_layer = boundary_layer.to_crs(
                proximity_results.crs
            )

    # Separate covered and uncovered buildings.
    within_reach = proximity_results[
        proximity_results["within_reach"] == True
    ]

    beyond_reach = proximity_results[
        proximity_results["within_reach"] == False
    ]

    total_buildings = len(proximity_results)
    within_count = len(within_reach)
    beyond_count = len(beyond_reach)

    coverage_percentage = (
        within_count / total_buildings * 100
    )

    # Create the output folder.
    output_path = Path(output_path)

    if output_path.suffix.lower() != ".png":
        raise ValueError("Map output must be a PNG file")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Create the map figure.
    fig = Figure(figsize=(12, 10))
    ax = fig.subplots()

    ax.set_facecolor("#f5f5f5")

    # Plot the study area boundary.
    if boundary_layer is not None and not boundary_layer.empty:

        boundary_layer.plot(
            ax=ax,
            facecolor="#eeeeee",
            edgecolor="#333333",
            linewidth=1.2,
            zorder=1
        )

    # Create a visual coverage buffer for the map.
    if threshold_distance > 0:

        coverage = gpd.GeoDataFrame(
            geometry=target_layer.geometry.buffer(
                threshold_distance
            ),
            crs=target_layer.crs
        ).dissolve()

        coverage.plot(
            ax=ax,
            color="#90caf9",
            edgecolor="#1976d2",
            alpha=0.25,
            linewidth=0.8,
            zorder=2
        )

    # Plot buildings within reach.
    if not within_reach.empty:

        within_reach.plot(
            ax=ax,
            color="#2e7d32",
            edgecolor="#1b5e20",
            linewidth=0.3,
            markersize=15,
            zorder=3
        )

    # Plot buildings beyond reach.
    if not beyond_reach.empty:

        beyond_reach.plot(
            ax=ax,
            color="#d32f2f",
            edgecolor="#b71c1c",
            linewidth=0.3,
            markersize=15,
            zorder=4
        )

    # Plot facility locations.
    target_layer.plot(
        ax=ax,
        color="#1565c0",
        marker="^",
        markersize=60,
        edgecolor="white",
        linewidth=0.7,
        zorder=5
    )

    # Add the map title.
    ax.set_title(
        f"Building Proximity and Facility Coverage Analysis\n"
        f"{study_area.title()} | "
        f"{threshold_distance:g} m Coverage Distance",
        fontsize=16,
        fontweight="bold",
        pad=20
    )

    # Create the legend.
    legend_items = [
        Patch(
            facecolor="#2e7d32",
            label="Buildings Within Reach"
        ),
        Patch(
            facecolor="#d32f2f",
            label="Buildings Beyond Reach"
        ),
        Line2D(
            [0],
            [0],
            marker="^",
            color="none",
            markerfacecolor="#1565c0",
            markeredgecolor="white",
            markersize=10,
            label="Facilities"
        )
    ]

    if threshold_distance > 0:

        legend_items.append(
            Patch(
                facecolor="#90caf9",
                edgecolor="#1976d2",
                alpha=0.5,
                label=f"{threshold_distance:g} m Coverage Buffer"
            )
        )

    if boundary_layer is not None and not boundary_layer.empty:

        legend_items.append(
            Patch(
                facecolor="#eeeeee",
                edgecolor="#333333",
                label="Study Area Boundary"
            )
        )

    ax.legend(
        handles=legend_items,
        loc="lower left",
        title="Legend",
        fontsize=10,
        frameon=True
    )

    # Add analysis statistics.
    summary = (
        f"Total Buildings: {total_buildings:,}\n"
        f"Within Reach: {within_count:,}\n"
        f"Beyond Reach: {beyond_count:,}\n"
        f"Coverage: {coverage_percentage:.1f}%"
    )

    ax.text(
        0.02,
        0.98,
        summary,
        transform=ax.transAxes,
        fontsize=10,
        verticalalignment="top",
        bbox={
            "boxstyle": "round",
            "facecolor": "white",
            "edgecolor": "#555555",
            "alpha": 0.95
        },
        zorder=10
    )

    # Add a grid north arrow.
    ax.annotate(
        "N",
        xy=(0.95, 0.96),
        xytext=(0.95, 0.86),
        xycoords="axes fraction",
        textcoords="axes fraction",
        arrowprops={
            "facecolor": "black",
            "edgecolor": "black",
            "width": 4,
            "headwidth": 12
        },
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold"
    )

    # Calculate an appropriate scale bar length.
    xmin, xmax = ax.get_xlim()
    map_width = xmax - xmin

    desired_length = map_width / 5

    if desired_length > 0:

        magnitude = 10 ** math.floor(
            math.log10(desired_length)
        )

        scale_length = max(
            value * magnitude
            for value in [1, 2, 5]
            if value * magnitude <= desired_length
        )

        if scale_length >= 1000:
            scale_label = f"{scale_length / 1000:g} km"
        else:
            scale_label = f"{scale_length:g} m"

        scale_bar = AnchoredSizeBar(
            ax.transData,
            scale_length,
            scale_label,
            "lower right",
            pad=0.6,
            color="black",
            frameon=True
        )

        ax.add_artist(scale_bar)

    # Complete the map layout.
    ax.set_aspect("equal")
    ax.set_axis_off()

    fig.text(
        0.5,
        0.03,
        f"GeoDev Lab Africa | Pod 5 | "
        f"CRS: {proximity_results.crs.to_string()}\n"
        f"Straight-line proximity analysis | Grid north",
        ha="center",
        fontsize=9,
        color="#555555"
    )

    # Export the final PNG map.
    fig.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    fig.clear()

    logger.info(
        "Map successfully saved to %s",
        output_path
    )

    return output_path
