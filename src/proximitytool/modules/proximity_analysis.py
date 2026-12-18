
"""
Building Proximity Analysis Module.

Calculates the nearest facility distance for each building
and classifies buildings according to a specified distance
threshold.

Contributor: Olaribigbe Olamiposi
Task 5: Building Proximity Analysis
"""

import logging
import math

import geopandas as gpd

from proximitytool.modules.statistics_generator import statistics


logger = logging.getLogger(__name__)


def building_proximity(layer, threshold_distance):
    """
    Calculate building proximity to the nearest facility.

    Parameters
    ----------
    layer : list
        Prepared layer dictionaries containing SOURCE_LAYER
        (buildings) and TARGET_LAYER (facilities).

    threshold_distance : float
        Maximum straight-line coverage distance in metres.

    Returns
    -------
    geopandas.GeoDataFrame
        Buildings with nearest facility distances and
        coverage classifications.
    """

    source_layer = None
    target_layer = None

    logger.info("Starting building proximity analysis")

    # Retrieve buildings and facilities.
    for item in layer:
        if item["label"] == "SOURCE_LAYER":
            source_layer = item["data"]

        elif item["label"] == "TARGET_LAYER":
            target_layer = item["data"]

    # Validate the required layers.
    if not isinstance(source_layer, gpd.GeoDataFrame):
        raise ValueError("Building source layer is missing or invalid")

    if not isinstance(target_layer, gpd.GeoDataFrame):
        raise ValueError("Facility target layer is missing or invalid")

    # Validate the distance threshold.
    threshold_distance = float(threshold_distance)

    if not math.isfinite(threshold_distance) or threshold_distance < 0:
        raise ValueError(
            "Threshold distance must be a finite, non-negative number"
        )

    # Validate coordinate reference systems.
    if source_layer.crs is None or target_layer.crs is None:
        raise ValueError("Both layers must have a defined CRS")

    if source_layer.crs != target_layer.crs:
        raise ValueError("Building and facility layers have different CRS")

    if not source_layer.crs.is_projected:
        raise ValueError(
            "Proximity analysis requires a projected CRS"
        )

    axes = source_layer.crs.axis_info[:2]

    if len(axes) != 2 or not all(
        math.isclose(axis.unit_conversion_factor, 1.0)
        for axis in axes
    ):
        raise ValueError(
            "The projected CRS must use metres"
        )

    # Validate geometries.
    for name, data in [
        ("Building", source_layer),
        ("Facility", target_layer)
    ]:
        if (
            data.geometry.isna().any()
            or data.geometry.is_empty.any()
            or not data.geometry.is_valid.all()
        ):
            raise ValueError(
                f"{name} layer contains invalid or empty geometries"
            )

    # Preserve original building data.
    result = source_layer.copy()

    total_buildings = len(result)

    # Handle empty datasets.
    if source_layer.empty or target_layer.empty:

        result["distance_m"] = float("nan")

        logger.warning(
            "Building or facility layer contains no features"
        )

    else:

        # Use temporary positional indices to avoid duplicate
        # records and conflicting attribute names.
        buildings = gpd.GeoDataFrame(
            geometry=source_layer.geometry.reset_index(drop=True),
            crs=source_layer.crs
        )

        facilities = gpd.GeoDataFrame(
            geometry=target_layer.geometry.reset_index(drop=True),
            crs=target_layer.crs
        )

        # Find the nearest facility for each building.
        nearest = gpd.sjoin_nearest(
            buildings,
            facilities,
            how="left",
            distance_col="distance_m"
        )

        # Keep one minimum distance per building.
        distances = (
            nearest.groupby(level=0)["distance_m"]
            .min()
            .reindex(range(total_buildings))
        )

        result["distance_m"] = distances.to_numpy()

    # Classify buildings using the configured threshold.
    result["within_reach"] = (
        result["distance_m"] <= threshold_distance
    )

    result["coverage_status"] = result["within_reach"].map(
        {
            True: "Within Reach",
            False: "Beyond Reach"
        }
    )

    # Calculate analysis totals.
    within_count = int(result["within_reach"].sum())

    beyond_count = total_buildings - within_count

    # Record results using the existing statistics module.
    statistics({
        "name": "building_proximity",
        "content": f"Total buildings analysed: {total_buildings}"
    })

    statistics({
        "name": "building_proximity",
        "content": f"Buildings within {threshold_distance:g}m: {within_count}"
    })

    statistics({
        "name": "building_proximity",
        "content": f"Buildings beyond {threshold_distance:g}m: {beyond_count}"
    })

    logger.info(
        "Total buildings analysed: %s",
        total_buildings
    )

    logger.info(
        "Buildings within %sm: %s",
        threshold_distance,
        within_count
    )

    logger.info(
        "Buildings beyond %sm: %s",
        threshold_distance,
        beyond_count
    )

    logger.info(
        "Building proximity analysis completed successfully"
    )

    return result
