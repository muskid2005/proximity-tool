import heapq
from collections import Counter
from itertools import count

import geopandas as gpd
import networkx as nx
import logging

from shapely.geometry import Point, LineString
from shapely.ops import substring

from proximitytool.modules.statistics_generator import statistics
from pathlib import Path
import pandas as pd

logger = logging.getLogger(__name__)


# ============================================================
# HELPER: RECORD STATISTICS
# Keep statistics failures from interrupting the analysis.
# ============================================================

def record_statistics(name, content):
    try:
        statistics({
            "name": name,
            "content": content
        })
    except Exception:
        logger.exception(
            "Failed to record statistics for %s",
            name
        )


# ============================================================
# SECTION 1: IDENTIFY FEATURE ID COLUMNS
# ============================================================

def get_feature_id(row, index):

    possible_ids = [
        "unique_id",
        "osm_id",
        "full_id",
        "id",
        "ID"
    ]

    for column in possible_ids:

        if column in row.index:

            value = row[column]

            if (
                value is not None
                and str(value).strip() not in ["", "nan", "None"]
            ):
                return value

    return index


# ============================================================
# SECTION 2: CONVERT FEATURES INTO ACCESS POINTS
# ============================================================

def prepare_access_points(layer, feature_type):

    if layer is None or layer.empty:
        logger.warning(
            "Cannot prepare %s access points: layer is empty",
            feature_type
        )
        return []

    records = []
    skipped = 0
    used_ids = set()

    for index, row in layer.iterrows():

        geometry = row.geometry

        if geometry is None or geometry.is_empty:
            skipped += 1
            continue

        if geometry.geom_type == "Point":
            point = geometry
        else:
            point = geometry.representative_point()

        feature_id = get_feature_id(row, index)

        # Two features must never share an ID.
        if str(feature_id) in used_ids:
            feature_id = f"{feature_id}_{index}"

        used_ids.add(str(feature_id))

        records.append({
            "feature_type": feature_type,
            "feature_id": feature_id,
            "point": point,
            "geometry": point
        })

    logger.info(
        "Prepared %s access points: %s successful, %s skipped",
        feature_type,
        len(records),
        skipped
    )

    record_statistics(
        "road_distance_analysis",
        f"Prepared {len(records)} {feature_type} access points. "
        f"Skipped {skipped} features with invalid geometries."
    )

    return records


# ============================================================
# SECTION 3: FIND THE NEAREST ROAD SEGMENT
# ============================================================

def find_nearest_road(point, edges, spatial_index):

    if point is None or edges is None or edges.empty:
        logger.warning("Cannot find nearest road: missing point or roads")
        return None, None

    nearest_result = spatial_index.nearest(
        point,
        return_all=False
    )

    if nearest_result is None or len(nearest_result) < 2:
        logger.warning("No nearest road was found")
        return None, None

    edge_position = int(nearest_result[1][0])

    edge = edges.iloc[edge_position]

    road_geometry = edge.geometry

    if road_geometry is None or road_geometry.is_empty:
        logger.warning("Nearest road has invalid geometry")
        return None, None

    distance_along = road_geometry.project(point)

    projected_point = road_geometry.interpolate(
        distance_along
    )

    return edge, projected_point


# ============================================================
# SECTION 4: CREATE A UNIQUE ROAD ACCESS NODE
# ============================================================

def create_road_access_node(point):

    x = round(point.x, 3)
    y = round(point.y, 3)

    return ("road_access", x, y)


# ============================================================
# SECTION 5: INSERT ACCESS POINTS INTO THE ROAD GRAPH
# ============================================================

def insert_access_points(G, edges, access_records):

    if G is None or edges is None or edges.empty:
        logger.warning("Cannot insert access points: graph or roads missing")
        return None, {}

    if not access_records:
        logger.warning("No access records were provided")
        return G.copy(), {}

    graph = G.copy()

    spatial_index = edges.sindex

    access_groups = {}
    access_mapping = {}

    logger.info(
        "Inserting %s building and facility access points into road graph",
        len(access_records)
    )

    # --------------------------------------------------------
    # Find the nearest road for every building and facility.
    # --------------------------------------------------------

    for record in access_records:

        point = record["point"]

        edge, projected_point = find_nearest_road(
            point,
            edges,
            spatial_index
        )

        if edge is None or projected_point is None:
            logger.warning(
                "Could not connect %s feature %s to a road",
                record["feature_type"],
                record["feature_id"]
            )
            continue

        start_node = edge["start_node"]
        end_node = edge["end_node"]
        edge_key = edge["edge_key"]

        physical_id = (
            frozenset([start_node, end_node]),
            edge_key
        )

        road_node = create_road_access_node(
            projected_point
        )

        access_groups.setdefault(
            physical_id,
            []
        ).append({
            "point": projected_point,
            "road_node": road_node
        })

        access_mapping[
            (record["feature_type"], record["feature_id"])
        ] = {
            "road_node": road_node,
            "point": point,
            "projected_point": projected_point
        }

    if not access_mapping:
        logger.warning("No features could be connected to the road network")
        return graph, {}

    # --------------------------------------------------------
    # Split each affected physical road edge.
    # --------------------------------------------------------

    snapped = {}

    for physical_id, access_locations in access_groups.items():

        endpoint_pair, edge_key = physical_id

        # Look up this road directly (both directions).
        ends = tuple(endpoint_pair)
        a, b = ends[0], ends[-1]

        matching_edges = [
            (u, v, edge_key, graph[u][v][edge_key])
            for u, v in {(a, b), (b, a)}
            if graph.has_edge(u, v, edge_key)
        ]

        for u, v, key, attributes in matching_edges:

            road = attributes["geometry"]

            if road is None or road.is_empty:
                logger.warning(
                    "Skipping road edge %s -> %s: invalid geometry",
                    u,
                    v
                )
                continue

            locations = []

            for access in access_locations:

                distance_along = road.project(
                    access["point"]
                )

                locations.append({
                    "distance": distance_along,
                    "node": access["road_node"]
                })

            locations.sort(
                key=lambda item: item["distance"]
            )

            # Remove duplicate access nodes and positions.
            unique_locations = []
            seen_locations = set()

            for location in locations:

                location_key = location["node"]

                if location_key not in seen_locations:
                    seen_locations.add(location_key)
                    unique_locations.append(location)

            locations = unique_locations

            graph.remove_edge(u, v, key)

            path_nodes = [u]

            positions = [0.0]

            for location in locations:

                node = location["node"]
                distance = location["distance"]

                if node in path_nodes:
                    continue

                if distance <= 0.001:
                    snapped[node] = u
                    continue

                if road.length - distance <= 0.001:
                    snapped[node] = v
                    continue

                path_nodes.append(node)
                positions.append(distance)

                graph.add_node(
                    node,
                    x=node[1],
                    y=node[2]
                )

            path_nodes.append(v)
            positions.append(road.length)

            # Reconstruct the directed edges.
            for i in range(len(path_nodes) - 1):

                start_distance = positions[i]
                end_distance = positions[i + 1]

                part = substring(
                    road,
                    start_distance,
                    end_distance
                )

                if part.is_empty:
                    continue

                new_attributes = attributes.copy()

                new_attributes.update({
                    "geometry": part,
                    "length": part.length,
                    "weight": part.length
                })

                graph.add_edge(
                    path_nodes[i],
                    path_nodes[i + 1],
                    **new_attributes
                )

    # --------------------------------------------------------
    # Connect buildings and facilities to their road nodes.
    # --------------------------------------------------------

    connected = 0

    for access in access_mapping.values():
        access["road_node"] = snapped.get(
            access["road_node"], access["road_node"]
        )

    for record in access_records:

        key = (
            record["feature_type"],
            record["feature_id"]
        )

        if key not in access_mapping:
            continue

        access = access_mapping[key]

        road_node = access["road_node"]
        point = access["point"]
        projected_point = access["projected_point"]

        feature_node = (
            record["feature_type"],
            str(record["feature_id"])
        )

        graph.add_node(
            feature_node,
            x=point.x,
            y=point.y
        )

        distance = point.distance(projected_point)

        if distance <= 0.001:

            access_mapping[key]["graph_node"] = road_node
            connected += 1
            continue

        connector = LineString([
            (point.x, point.y),
            (projected_point.x, projected_point.y)
        ])

        connector_attributes = {
            "weight": distance,
            "length": distance,
            "geometry": connector,
            "edge_type": "access_connector"
        }

        # Access connectors allow travel in both directions.
        graph.add_edge(
            feature_node,
            road_node,
            **connector_attributes
        )

        graph.add_edge(
            road_node,
            feature_node,
            **{
                **connector_attributes,
                "geometry": LineString(
                    list(connector.coords)[::-1]
                )
            }
        )

        access_mapping[key]["graph_node"] = feature_node

        connected += 1

    # --------------------------------------------------------
    # Finalize access mapping.
    # --------------------------------------------------------

    for record in access_records:

        key = (
            record["feature_type"],
            record["feature_id"]
        )

        if key not in access_mapping:
            continue

        if "graph_node" not in access_mapping[key]:

            access_mapping[key]["graph_node"] = (
                access_mapping[key]["road_node"]
            )

    logger.info(
        "Road access insertion completed: %s of %s features connected",
        connected,
        len(access_records)
    )

    record_statistics(
        "road_distance_analysis",
        f"Inserted road access points. "
        f"{connected} of {len(access_records)} features connected."
    )

    return graph, access_mapping


# ============================================================
# SECTION 6: CALCULATE NEAREST FACILITY BY ROAD DISTANCE
# ============================================================

def nearest_source(graph, sources):
    """Road distance from every node TO its closest facility."""

    distances = {}
    nearest = {}
    order = count()

    queue = [
        (0.0, next(order), node, facility_id)
        for node, facility_id in sources.items()
    ]

    while queue:
        distance, _, node, facility_id = heapq.heappop(queue)

        if node in distances:
            continue

        distances[node] = distance
        nearest[node] = facility_id

        # Walk incoming edges, so one-way roads are respected.
        for previous, parallel in graph.pred[node].items():
            if previous not in distances:
                step = min(d["weight"] for d in parallel.values())
                heapq.heappush(
                    queue,
                    (distance + step, next(order), previous, facility_id)
                )

    return distances, nearest


def find_facilities_within(graph, facilities, access_mapping, distance):
    """For every node, list the facilities within the road distance."""

    reversed_graph = graph.reverse(copy=False)
    within = {}

    for facility in facilities:

        key = ("facility", facility["feature_id"])

        if key not in access_mapping:
            continue

        reached = nx.single_source_dijkstra_path_length(
            reversed_graph,
            access_mapping[key]["graph_node"],
            cutoff=distance,
            weight="weight"
        )

        for node in reached:
            within.setdefault(node, []).append(facility["feature_id"])

    return within


def summarise_results(result_gdf, facilities, access_mapping, distance, crs, area):

    total = len(result_gdf)
    within = int(result_gdf["within_distance"].sum())
    no_route = int((result_gdf["reachable"] == False).sum())
    outside = total - within - no_route

    statistics({
        "name": "network_distance",
        "content": f"Total sources analysed: {total}"
    })

    statistics({
        "name": "network_distance",
        "content": f"Sources within {distance:g}m: {within}"
    })

    statistics({
        "name": "network_distance",
        "content": f"Sources beyond {distance:g}m: {outside}"
    })

    statistics({
        "name": "network_distance",
        "content": f"Sources with no route in the network data: {no_route}"
    })

    # how many sources can reach 1 target, 2 targets and so on
    numbers = result_gdf["facilities_within_distance"]

    for number in range(1, int(numbers.max()) + 1):
        amount = int((numbers == number).sum())

        statistics({
            "name": "network_distance",
            "content": f"Number of targets within reach: {number}, sources: {amount}"
        })

    # how many sources are close to each target
    target_list = []

    for facility in facilities:
        facility_id = facility["feature_id"]

        if ("facility", facility_id) not in access_mapping:
            continue

        count = 0
        for ids in result_gdf["_facility_ids"]:
            if facility_id in ids:
                count = count + 1

        # change the point to latitude and longitude
        point = gpd.GeoSeries([facility["point"]], crs=crs).to_crs("EPSG:4326").iloc[0]

        target_list.append({
            "target_id": facility_id,
            "latitude": round(point.y, 5),
            "longitude": round(point.x, 5),
            "sources": count
        })

    # full list goes to a CSV file, highest first
    table = pd.DataFrame(target_list).sort_values("sources", ascending=False)

    Path("outputs/tables").mkdir(parents=True, exist_ok=True)
    table.to_csv(f"outputs/tables/{area}_road_distance.csv", index=False)

    # the report only shows a summary
    zero = int((table["sources"] == 0).sum())

    statistics({
        "name": "each_target",
        "content": f"Total targets: {len(table)}"
    })

    statistics({
        "name": "each_target",
        "content": f"Targets with no source within {distance:g}m: {zero}"
    })

    statistics({
        "name": "each_target",
        "content": f"Top 10 targets with the most sources (full list in outputs/tables/{area}_road_distance.csv):"
    })

    for index, row in table[table["sources"] > 0].head(10).iterrows():
        statistics({
            "name": "each_target",
            "content": f"Target {row['target_id']} [location: {row['latitude']}, {row['longitude']}] has {row['sources']} sources"
        })


    logger.info("Summary of the network distance analysis recorded")

def calculate_nearest_facilities(
    graph,
    buildings,
    facilities,
    access_mapping,
    distance
):

    if graph is None or not access_mapping:
        logger.warning("Cannot calculate nearest facilities: graph or access mapping missing")
        return []

    if not buildings or not facilities:
        logger.warning("Buildings or facilities list is empty")
        return []

    facility_nodes = {}
    facility_records = {}

    # --------------------------------------------------------
    # Register all facility graph nodes.
    # --------------------------------------------------------

    for facility in facilities:

        key = (
            "facility",
            facility["feature_id"]
        )

        if key not in access_mapping:
            continue

        node = access_mapping[key]["graph_node"]

        facility_nodes[node] = facility["feature_id"]

        facility_records[
            facility["feature_id"]
        ] = facility

    if not facility_nodes:

        logger.warning("No usable facility access points found")
        return []

    logger.info(
        "Calculating road distances to %s facilities",
        len(facility_nodes)
    )

    # --------------------------------------------------------
    # Reverse the directed graph.
    # --------------------------------------------------------

    distances, nearest = nearest_source(graph, facility_nodes)

    within = find_facilities_within(
        graph,
        facilities,
        access_mapping,
        distance
    )

    results = []

    reachable_count = 0
    unreachable_count = 0

    # --------------------------------------------------------
    # Find the nearest reachable facility for each building.
    # --------------------------------------------------------

    for building in buildings:

        key = (
            "building",
            building["feature_id"]
        )

        if key not in access_mapping:

            results.append({
                "building_id": building["feature_id"],
                "nearest_facility_id": None,
                "road_distance_m": None,
                "reachable": False,
                "geometry": building["point"]
            })

            unreachable_count += 1
            continue

        building_node = access_mapping[key]["graph_node"]

        if building_node not in distances:

            results.append({
                "building_id": building["feature_id"],
                "nearest_facility_id": None,
                "road_distance_m": None,
                "reachable": False,
                "geometry": building["point"]
            })

            unreachable_count += 1
            continue

        nearest_facility_id = nearest[building_node]

        results.append({
            "building_id": building["feature_id"],
            "nearest_facility_id": nearest_facility_id,
            "road_distance_m": distances[building_node],
            "reachable": True,
            "geometry": building["point"]
        })

        reachable_count += 1

    # --------------------------------------------------------
    # Add the threshold distance details to every building.
    # --------------------------------------------------------

    for building, result in zip(buildings, results):

        key = ("building", building["feature_id"])
        ids = []

        if key in access_mapping:
            ids = within.get(access_mapping[key]["graph_node"], [])

        result["within_distance"] = bool(ids)
        result["facilities_within_distance"] = len(ids)
        result["facility_ids_within_distance"] = ", ".join(map(str, ids))
        result["_facility_ids"] = ids

    logger.info(
        "Nearest facility calculation completed: "
        "%s reachable, %s unreachable",
        reachable_count,
        unreachable_count
    )

    record_statistics(
        "road_distance_analysis",
        f"Nearest facility calculation completed. "
        f"{reachable_count} buildings are reachable and "
        f"{unreachable_count} buildings are unreachable."
    )

    return results


# ============================================================
# SECTION 7: MAIN ROAD DISTANCE ANALYSIS FUNCTION
# ============================================================

def road_distance_analysis(response, distance, area):

    # --------------------------------------------------------
    # SAFETY CHECK
    # Stop immediately if no road analysis response is passed.
    # --------------------------------------------------------

    if response is None:

        logger.warning(
            "Road distance analysis skipped: no road network response provided"
        )

        record_statistics(
            "road_distance_analysis",
            "Analysis skipped because no road network response was provided."
        )

        return None

    logger.info("Starting road distance analysis")

    try:

        # ----------------------------------------------------
        # Check the threshold distance (in metres).
        # ----------------------------------------------------

        distance = float(distance)

        if not 0 < distance < float("inf"):

            logger.warning(
                "Invalid threshold distance: %s",
                distance
            )

            record_statistics(
                "road_distance_analysis",
                "Analysis skipped because the threshold distance "
                "must be a number greater than zero."
            )

            return None

        # ----------------------------------------------------
        # Retrieve graph, nodes and edges.
        # ----------------------------------------------------

        if not isinstance(response, (tuple, list)) or len(response) != 3:

            logger.warning(
                "Invalid road network response. Expected graph, nodes and edges."
            )

            return None

        G, nodes, edges = response

        if G is None or edges is None or edges.empty:

            logger.warning(
                "Road distance analysis stopped: graph or road edges missing"
            )

            return None

        # ----------------------------------------------------
        # Retrieve original building and facility layers.
        # ----------------------------------------------------

        source_layer = G.graph.get("source_layer")
        target_layer = G.graph.get("target_layer")

        if source_layer is None or target_layer is None:

            logger.warning(
                "Building or facility layer is missing from graph metadata"
            )

            return None

        if source_layer.empty or target_layer.empty:

            logger.warning(
                "Building or facility layer contains no features"
            )

            return None

        logger.info(
            "Input layers retrieved: %s buildings and %s facilities",
            len(source_layer),
            len(target_layer)
        )

        record_statistics(
            "road_distance_analysis",
            f"Retrieved input layers. "
            f"Buildings: {len(source_layer)}. "
            f"Facilities: {len(target_layer)}."
        )

        # ----------------------------------------------------
        # Prepare building and facility access points.
        # ----------------------------------------------------

        buildings = prepare_access_points(
            source_layer,
            "building"
        )

        facilities = prepare_access_points(
            target_layer,
            "facility"
        )

        if not buildings or not facilities:

            logger.warning(
                "Road distance analysis stopped: "
                "no usable building or facility geometries found"
            )

            return None

        # ----------------------------------------------------
        # Insert all access locations into a working graph.
        # ----------------------------------------------------

        access_records = buildings + facilities

        access_graph, access_mapping = insert_access_points(
            G,
            edges,
            access_records
        )

        if access_graph is None or not access_mapping:

            logger.warning(
                "Road distance analysis stopped: "
                "access points could not be inserted into the graph"
            )

            return None

        # ----------------------------------------------------
        # Calculate nearest reachable facilities.
        # ----------------------------------------------------

        results = calculate_nearest_facilities(
            access_graph,
            buildings,
            facilities,
            access_mapping,
            distance
        )

        if not results:

            logger.warning(
                "Road distance analysis produced no results"
            )

            return None

        # ----------------------------------------------------
        # Convert results into a GeoDataFrame.
        # ----------------------------------------------------

        result_gdf = gpd.GeoDataFrame(
            results,
            geometry="geometry",
            crs=G.graph["crs"]
        )

        # ----------------------------------------------------
        # Final statistics and logging.
        # ----------------------------------------------------

        summarise_results(
            result_gdf,
            facilities,
            access_mapping,
            distance,
            G.graph["crs"],
            area
        )

        result_gdf = result_gdf.drop(columns="_facility_ids")

        Path("outputs/tables").mkdir(parents=True, exist_ok=True)
        result_gdf.to_csv(f"outputs/tables/{area}_road_distance.csv", index=False)

        return result_gdf

    except Exception:

        logger.exception(
            "An unexpected error occurred during road distance analysis"
        )

        record_statistics(
            "road_distance_analysis",
            "Road distance analysis failed due to an unexpected error. "
            "Check the application log for details."
        )

        return None