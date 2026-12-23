
"""
Map Generation Module.

Generates a professional GIS cartographic layout showing
building proximity and facility coverage analysis.

Contributor: Olaribigbe Olamiposi
Task 7: Map Generation
"""

import logging
import math
from pathlib import Path

import geopandas as gpd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
from mpl_toolkits.axes_grid1.anchored_artists import AnchoredSizeBar


logger = logging.getLogger(__name__)


def generate_map(
    layer,
    proximity_results,
    threshold_distance,
    study_area="Study Area",
    output_path=None,
    data_source="Supplied analysis layers"
):
    """
    Generate a professional PNG map of proximity analysis.

    Parameters
    ----------
    layer : list
        Prepared geographic layer dictionaries.

    proximity_results : geopandas.GeoDataFrame
        Results returned by building_proximity().

    threshold_distance : float
        Coverage distance in metres.

    study_area : str
        Name of the study area.

    output_path : str or Path, optional
        Custom destination for the PNG map.

    data_source : str
        Description of the input data source.

    Returns
    -------
    pathlib.Path
        Path to the generated PNG map.
    """

    logger.info("Starting map generation")

    target_layer = None
    boundary_layer = None
    network_layer = None

    # Retrieve facility and boundary layers.
    for item in layer:

        if item["label"] == "TARGET_LAYER":
            target_layer = item["data"]

        elif item["label"] == "BOUNDARY_LAYER":
            boundary_layer = item["data"]

        elif item["label"] == "NETWORK_LAYER":
            network_layer = item["data"]

    # Validate the analysis results.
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
        raise ValueError("Missing coverage classifications")

    if not proximity_results["within_reach"].isin([True, False]).all():
        raise ValueError("Invalid coverage classifications")

    # Validate the threshold distance.
    threshold_distance = float(threshold_distance)

    if not math.isfinite(threshold_distance) or threshold_distance < 0:
        raise ValueError("Invalid threshold distance")

    # Validate coordinate reference systems.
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

    # Match coordinate reference systems.
    if target_layer.crs != proximity_results.crs:

        target_layer = target_layer.to_crs(
            proximity_results.crs
        )

    if boundary_layer is not None:

        if not isinstance(boundary_layer, gpd.GeoDataFrame):
            raise ValueError("Invalid boundary layer")

        if boundary_layer.crs is None:
            raise ValueError("Boundary layer has no CRS")

        if boundary_layer.crs != proximity_results.crs:

            boundary_layer = boundary_layer.to_crs(
                proximity_results.crs
            )

    has_boundary = (
        boundary_layer is not None
        and not boundary_layer.empty
    )

    # Separate covered and uncovered buildings.
    within_reach = proximity_results[
        proximity_results["within_reach"] == True
    ]

    beyond_reach = proximity_results[
        proximity_results["within_reach"] == False
    ]

    # Calculate map summary statistics.
    total_buildings = len(proximity_results)
    within_count = len(within_reach)
    beyond_count = len(beyond_reach)

    coverage_percentage = (
        within_count / total_buildings * 100
    )

    # ==========================================
    # OUTPUT DIRECTORY AND FILE NAMING
    # ==========================================

    # Use Mustapha's automatic study-area filename
    # unless a custom output path is provided.
    if output_path is None:

        output_path = (
            f"outputs/maps/{study_area}_proximity_map.png"
        )

    output_path = Path(output_path)

    if output_path.suffix.lower() != ".png":
        raise ValueError("Map output must be a PNG file")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # ==========================================
    # MAP COLOURS
    # ==========================================

    GREEN = "#238443"
    RED = "#cb3737"
    BLUE = "#174a8b"
    BUFFER = "#9ecae1"
    BOUNDARY = "#eeeeee"
    DARK = "#183b32"

    # Create landscape map layout.
    fig = Figure(
        figsize=(14, 10),
        facecolor="white"
    )

    # ==========================================
    # MAIN MAP
    # ==========================================

    ax = fig.add_axes([
        0.075, 0.12, 0.615, 0.74
    ])

    ax.set_facecolor("#fafafa")

    # Plot study area boundary.
    if has_boundary:

        boundary_layer.plot(
            ax=ax,
            facecolor=BOUNDARY,
            edgecolor=DARK,
            linewidth=1.5,
            zorder=1
        )

    # Generate coverage buffers for visualisation.
    if threshold_distance > 0:

        coverage = gpd.GeoDataFrame(
            geometry=target_layer.geometry.buffer(
                threshold_distance
            ),
            crs=target_layer.crs
        ).dissolve()

        coverage.plot(
            ax=ax,
            facecolor=BUFFER,
            edgecolor="#3182bd",
            linewidth=0.8,
            alpha=0.45,
            zorder=2
        )

        # Plot network Layer if available.
        if network_layer is not None and not network_layer.empty:
    
            # Match the map's CRS.
            if network_layer.crs != target_layer.crs:
                network_layer = network_layer.to_crs(target_layer.crs)
    
            network_layer.plot(
                ax=ax,
                color="#777777",
                linewidth=0.4,
                alpha=0.7,
                zorder=3
            )

    # Plot buildings within reach.
    if not within_reach.empty:

        within_reach.plot(
            ax=ax,
            color=GREEN,
            edgecolor="#145a32",
            markersize=20,
            linewidth=0.3,
            zorder=4
        )

    # Plot buildings beyond reach.
    if not beyond_reach.empty:

        beyond_reach.plot(
            ax=ax,
            color=RED,
            edgecolor="#922b21",
            markersize=20,
            linewidth=0.3,
            zorder=5
        )

    # Plot facility locations.
    target_layer.plot(
        ax=ax,
        color=BLUE,
        marker="^",
        markersize=60,
        edgecolor="white",
        linewidth=0.8,
        zorder=6
    )

    # ==========================================
    # MAP EXTENT AND COORDINATE GRID
    # ==========================================

    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()

    width = max(xmax - xmin, 1.0)
    height = max(ymax - ymin, 1.0)

    centre_x = (xmin + xmax) / 2
    centre_y = (ymin + ymax) / 2

    layout_ratio = (
        (14 * 0.615) / (10 * 0.74)
    )

    if width / height > layout_ratio:
        height = width / layout_ratio

    else:
        width = height * layout_ratio

    ax.set_xlim(
        centre_x - width / 2,
        centre_x + width / 2
    )

    ax.set_ylim(
        centre_y - height / 2,
        centre_y + height / 2
    )

    ax.set_aspect(
        "equal",
        adjustable="box"
    )

    ax.xaxis.set_major_locator(
        MaxNLocator(nbins=5)
    )

    ax.yaxis.set_major_locator(
        MaxNLocator(nbins=6)
    )

    ax.xaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax.yaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax.grid(
        True,
        color="#aaaaaa",
        linewidth=0.5,
        linestyle="-",
        alpha=0.55
    )

    ax.tick_params(
        axis="both",
        labelsize=8,
        top=True,
        right=True,
        direction="out"
    )

    ax.set_xlabel(
        "Easting (m)",
        fontsize=9
    )

    ax.set_ylabel(
        "Northing (m)",
        fontsize=9
    )

    # Main map frame.
    for spine in ax.spines.values():

        spine.set_visible(True)
        spine.set_color("#222222")
        spine.set_linewidth(1.2)

    # ==========================================
    # SCALE BAR
    # ==========================================

    xmin, xmax = ax.get_xlim()

    desired_length = (
        (xmax - xmin) / 5
    )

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

            scale_label = (
                f"{scale_length / 1000:g} km"
            )

        else:

            scale_label = (
                f"{scale_length:g} m"
            )

        scale_bar = AnchoredSizeBar(
            ax.transData,
            scale_length,
            scale_label,
            "lower right",
            pad=0.7,
            color="black",
            frameon=True,
            size_vertical=height * 0.004
        )

        ax.add_artist(scale_bar)

    # ==========================================
    # RIGHT INFORMATION PANEL
    # ==========================================

    panel = fig.add_axes([
        0.72, 0.12, 0.245, 0.74
    ])

    panel.set_xlim(0, 1)
    panel.set_ylim(0, 1)

    panel.set_xticks([])
    panel.set_yticks([])
    panel.set_facecolor("white")

    for spine in panel.spines.values():

        spine.set_color("#222222")
        spine.set_linewidth(1.2)

    # Project branding.
    panel.text(
        0.5, 0.96,
        "GeoReach NG",
        fontsize=18,
        fontweight="bold",
        color=DARK,
        ha="center",
        va="center"
    )

    panel.text(
        0.5, 0.91,
        "PROXIMITY ANALYSIS TOOL",
        fontsize=10,
        fontweight="bold",
        ha="center"
    )

    panel.text(
        0.5, 0.87,
        "GeoDev Lab Africa | Pod 5",
        fontsize=9,
        ha="center"
    )

    # ==========================================
    # NORTH ARROW
    # ==========================================

    panel.text(
        0.5, 0.82,
        "N",
        ha="center",
        fontsize=13,
        fontweight="bold"
    )

    panel.annotate(
        "",
        xy=(0.5, 0.81),
        xytext=(0.5, 0.745),
        arrowprops={
            "facecolor": "black",
            "edgecolor": "black",
            "width": 5,
            "headwidth": 15
        }
    )

    panel.text(
        0.5, 0.715,
        "Grid North",
        fontsize=8,
        ha="center"
    )

    panel.axhline(
        0.695,
        color="#888888",
        linewidth=0.8
    )

    # ==========================================
    # STUDY AREA OVERVIEW
    # ==========================================

    overview_title = (
        "STUDY AREA OVERVIEW"
        if has_boundary
        else "FACILITY OVERVIEW"
    )

    panel.text(
        0.5, 0.672,
        overview_title,
        fontsize=10,
        fontweight="bold",
        ha="center"
    )

    inset = panel.inset_axes([
        0.08, 0.49, 0.84, 0.16
    ])

    inset.set_facecolor("#fafafa")

    if has_boundary:

        boundary_layer.plot(
            ax=inset,
            facecolor="#a8c4b5",
            edgecolor=DARK,
            linewidth=0.8
        )

    target_layer.plot(
        ax=inset,
        color=BLUE,
        marker="^",
        markersize=10,
        zorder=2
    )

    # Remove unnecessary inset coordinate labels.
    inset.set_aspect("equal")
    inset.set_xticks([])
    inset.set_yticks([])
    inset.set_xlabel("")
    inset.set_ylabel("")

    for spine in inset.spines.values():

        spine.set_color("#555555")
        spine.set_linewidth(0.8)

    panel.axhline(
        0.47,
        color="#888888",
        linewidth=0.8
    )

    # ==========================================
    # MAP LEGEND
    # ==========================================

    panel.text(
        0.5, 0.445,
        "LEGEND",
        ha="center",
        fontsize=11,
        fontweight="bold"
    )

    legend_items = [

        Patch(
            facecolor=GREEN,
            label="Buildings Within Reach"
        ),

        Patch(
            facecolor=RED,
            label="Buildings Beyond Reach"
        ),

        Line2D(
            [0], [0],
            marker="^",
            linestyle="none",
            markerfacecolor=BLUE,
            markeredgecolor=BLUE,
            markersize=8,
            label="Facilities"
        )
    ]

    if threshold_distance > 0:

        legend_items.append(
            Patch(
                facecolor=BUFFER,
                edgecolor="#3182bd",
                label=f"{threshold_distance:g} m Coverage Buffer"
            )
        )

    if network_layer is not None and not network_layer.empty:
        legend_items.append(
            Line2D(
                [0], [0],
                color="#777777",
                linewidth=1.5,
                label="Network Layer"
            )
        )

    if has_boundary:

        legend_items.append(
            Patch(
                facecolor=BOUNDARY,
                edgecolor=DARK,
                label="Study Area Boundary"
            )
        )

    panel.legend(
        handles=legend_items,
        loc="upper left",
        bbox_to_anchor=(0.035, 0.43),
        fontsize=9,
        frameon=False,
        labelspacing=0.55
    )

    panel.axhline(
        0.235,
        color="#888888",
        linewidth=0.8
    )


    # ==========================================
    # COVERAGE STATISTICS
    # ==========================================

    panel.text(
        0.5, 0.208,
        "COVERAGE SUMMARY",
        ha="center",
        fontsize=11,
        fontweight="bold"
    )

    summary_rows = [
        ("Total Buildings", total_buildings),
        ("Total Facilities", len(target_layer)),
        ("Within Reach", within_count),
        # ("Within Reach", within_count),=============================================================================================================================
        # ("Within Reach", within_count),=============================================================================================================================
        ("Beyond Reach", beyond_count)
    ]

    for i, (label, value) in enumerate(summary_rows):

        position = 0.174 - (i * 0.033)

        panel.text(
            0.08,
            position,
            label,
            fontsize=9.5,
            ha="left"
        )

        panel.text(
            0.92,
            position,
            f"{value:,}",
            fontsize=9.5,
            fontweight="bold",
            ha="right"
        )

    panel.text(
        0.5, 0.025,
        f"Coverage: {coverage_percentage:.1f}%",
        fontsize=12,
        fontweight="bold",
        color=GREEN,
        ha="center"
    )

    # ==========================================
    # MAP TITLE
    # ==========================================

    fig.text(
        0.5, 0.945,
        "BUILDING PROXIMITY AND FACILITY COVERAGE",
        fontsize=20,
        fontweight="bold",
        color=DARK,
        ha="center"
    )

    fig.text(
        0.5, 0.905,
        f"{study_area.title()} | "
        f"{threshold_distance:g} m Coverage Distance",
        fontsize=12,
        color="#444444",
        ha="center"
    )

    # ==========================================
    # MAP FOOTER
    # ==========================================

    fig.text(
        0.04, 0.055,
        "Created by: GeoDev Lab Africa - Pod 5",
        fontsize=9,
        fontweight="bold",
        ha="left"
    )

    fig.text(
        0.04, 0.035,
        f"Data Source: {data_source}",
        fontsize=8,
        ha="left"
    )

    fig.text(
        0.96, 0.055,
        f"CRS: {proximity_results.crs.to_string()}",
        fontsize=9,
        ha="right"
    )

    fig.text(
        0.96, 0.035,
        "Straight-line Proximity Analysis",
        fontsize=8,
        ha="right"
    )

    # ==========================================
    # OUTER CARTOGRAPHIC FRAME
    # ==========================================

    outer_frame = Rectangle(
        (0.012, 0.012),
        0.976,
        0.976,
        transform=fig.transFigure,
        fill=False,
        edgecolor="#222222",
        linewidth=1.4
    )

    fig.add_artist(outer_frame)

    # ==========================================
    # EXPORT FINAL MAP
    # ==========================================

    fig.savefig(
        output_path,
        dpi=300,
        facecolor="white"
    )

    fig.clear()

    logger.info(
        "Map successfully saved to %s",
        output_path
    )

    return output_path
