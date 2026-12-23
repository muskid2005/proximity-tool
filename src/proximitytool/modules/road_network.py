
import geopandas as gpd
import pandas as pd
import networkx as nx
import logging

from shapely.geometry import (
    LineString,
    MultiLineString,
    GeometryCollection,
    Point,
    MultiPoint
)
from shapely.ops import unary_union, split

from proximitytool.modules.statistics_generator import statistics


logger = logging.getLogger(__name__)


# ============================================================
# HELPER: RECORD STATISTICS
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
# SECTION 1: DETECT AVAILABLE ROAD ATTRIBUTES
# ============================================================

def detect_road_columns(roads):

    aliases = {
        "highway": ["highway", "road_type", "roadtype", "road_class"],
        "bridge": ["bridge", "bridge_type", "is_bridge"],
        "tunnel": ["tunnel", "tunnel_type", "is_tunnel"],
        "layer": ["layer", "elevation_level", "level"],
        "oneway": ["oneway", "one_way", "direction", "travel_direction"],
        "surface": ["surface", "road_surface"],
        "name": ["name", "road_name"]
    }

    available = {
        str(column).strip().lower(): column
        for column in roads.columns
    }

    detected = {}

    for standard_name, alternatives in aliases.items():

        for alternative in alternatives:

            if alternative in available:
                detected[standard_name] = available[alternative]
                break

    logger.info(
        "Detected %s recognised road attribute columns",
        len(detected)
    )

    if detected:
        logger.info(
            "Available road attributes: %s",
            ", ".join(detected.keys())
        )

    missing = set(aliases.keys()) - set(detected.keys())

    if missing:
        logger.info(
            "Optional road attributes not found: %s",
            ", ".join(sorted(missing))
        )

    record_statistics(
        "road_analysis",
        f"Detected {len(detected)} road attribute columns. "
        f"Available attributes: {', '.join(detected.keys()) if detected else 'None'}."
    )

    return detected


# ============================================================
# SECTION 2: NORMALISE ROAD ATTRIBUTE VALUES
# ============================================================

def normalise_road_attributes(roads, detected):

    if roads is None or roads.empty:
        logger.warning("Cannot normalise road attributes: road layer is empty")
        return roads

    roads = roads.copy()

    def get_values(attribute):

        if attribute in detected:
            return roads[detected[attribute]]

        return pd.Series(None, index=roads.index)

    def normalise_boolean(value):

        if pd.isna(value):
            return None

        value = str(value).strip().lower()

        if value in ["yes", "true", "1", "y"]:
            return True

        if value in ["no", "false", "0", "n"]:
            return False

        return None

    def normalise_oneway(value):

        if pd.isna(value):
            return "unknown"

        value = str(value).strip().lower()

        if value in ["yes", "true", "1", "oneway"]:
            return "forward"

        if value in ["-1", "reverse"]:
            return "reverse"

        if value in ["no", "false", "0", "both", "two-way", "twoway"]:
            return "both"

        return "unknown"

    roads["_bridge"] = get_values("bridge").apply(normalise_boolean)

    roads["_tunnel"] = get_values("tunnel").apply(normalise_boolean)

    roads["_layer"] = pd.to_numeric(
        get_values("layer"),
        errors="coerce"
    )

    roads["_oneway"] = get_values("oneway").apply(normalise_oneway)

    logger.info(
        "Road attributes normalised for %s road features",
        len(roads)
    )

    unknown_directions = int(
        (roads["_oneway"] == "unknown").sum()
    )

    logger.info(
        "%s road features have unknown travel direction",
        unknown_directions
    )

    record_statistics(
        "road_analysis",
        f"Normalised road attributes for {len(roads)} features. "
        f"{unknown_directions} features have unknown travel direction."
    )

    return roads


# ============================================================
# SECTION 3: EXTRACT INDIVIDUAL ROAD FEATURES
# ============================================================

def extract_road_lines(geometry):

    lines = []

    if geometry is None or geometry.is_empty:
        return lines

    if isinstance(geometry, LineString):

        lines.append(geometry)

    elif isinstance(geometry, (MultiLineString, GeometryCollection)):

        for part in geometry.geoms:
            lines.extend(extract_road_lines(part))

    return lines


def prepare_road_features(roads):

    if roads is None or roads.empty:
        logger.warning("Cannot prepare road features: road layer is empty")
        return []

    features = []
    skipped = 0

    for feature_id, row in roads.iterrows():

        geometry = row.geometry

        if geometry is None or geometry.is_empty:
            skipped += 1
            continue

        attributes = row.drop(
            labels=["geometry"]
        ).to_dict()

        lines = extract_road_lines(geometry)

        if not lines:
            skipped += 1
            continue

        for line in lines:

            if line.length == 0:
                skipped += 1
                continue

            features.append({
                "feature_id": feature_id,
                "geometry": line,
                "attributes": attributes
            })

    logger.info(
        "Road feature extraction completed: %s lines extracted, %s skipped",
        len(features),
        skipped
    )

    record_statistics(
        "road_analysis",
        f"Extracted {len(features)} individual road lines. "
        f"Skipped {skipped} invalid or empty geometries."
    )

    return features


# ============================================================
# SECTION 4: IDENTIFY INTERSECTION POINTS
# ============================================================

def extract_intersection_points(geometry):

    points = []

    if geometry is None or geometry.is_empty:
        return points

    if isinstance(geometry, Point):

        points.append(geometry)

    elif isinstance(geometry, (MultiPoint, GeometryCollection)):

        for part in geometry.geoms:
            points.extend(extract_intersection_points(part))

    return points


# ============================================================
# SECTION 5: DETERMINE WHETHER TWO ROADS CAN CONNECT
# ============================================================

def roads_can_connect(attributes_a, attributes_b):

    layer_a = attributes_a.get("_layer")
    layer_b = attributes_b.get("_layer")

    if pd.notna(layer_a) and pd.notna(layer_b):

        if layer_a != layer_b:
            return False

    bridge_a = attributes_a.get("_bridge")
    bridge_b = attributes_b.get("_bridge")

    tunnel_a = attributes_a.get("_tunnel")
    tunnel_b = attributes_b.get("_tunnel")

    if bridge_a is True and bridge_b is False:
        return False

    if bridge_b is True and bridge_a is False:
        return False

    if tunnel_a is True and tunnel_b is False:
        return False

    if tunnel_b is True and tunnel_a is False:
        return False

    if bridge_a is True and tunnel_b is True:
        return False

    if bridge_b is True and tunnel_a is True:
        return False

    return True


# ============================================================
# SECTION 6: FIND VALID ROAD INTERSECTIONS
# ============================================================

def find_valid_intersections(features):

    if not features:
        logger.warning("Cannot identify intersections: no road features found")
        return {}

    logger.info(
        "Identifying valid intersections among %s road features",
        len(features)
    )

    split_points = {
        index: []
        for index in range(len(features))
    }

    feature_geometries = [
        feature["geometry"]
        for feature in features
    ]

    spatial_index = gpd.GeoSeries(
        feature_geometries
    ).sindex

    comparisons = 0
    valid_intersections = 0
    rejected_intersections = 0

    for index_a, feature_a in enumerate(features):

        line_a = feature_a["geometry"]

        candidates = spatial_index.query(line_a)

        for index_b in candidates:

            index_b = int(index_b)

            if index_b <= index_a:
                continue

            feature_b = features[index_b]

            line_b = feature_b["geometry"]

            comparisons += 1

            intersection = line_a.intersection(line_b)

            points = extract_intersection_points(intersection)

            if not points:
                continue

            if not roads_can_connect(
                feature_a["attributes"],
                feature_b["attributes"]
            ):

                rejected_intersections += 1
                continue

            for point in points:

                split_points[index_a].append(point)
                split_points[index_b].append(point)

                valid_intersections += 1

    total_split_points = sum(
        len(points)
        for points in split_points.values()
    )

    logger.info(
        "Intersection identification completed: "
        "%s valid intersection points, %s rejected crossings",
        valid_intersections,
        rejected_intersections
    )

    logger.info(
        "Road pairs examined: %s | Split points recorded: %s",
        comparisons,
        total_split_points
    )

    record_statistics(
        "road_analysis",
        f"Intersection identification completed. "
        f"Road pairs examined: {comparisons}. "
        f"Valid intersection points: {valid_intersections}. "
        f"Rejected crossings: {rejected_intersections}."
    )

    return split_points


# ============================================================
# SECTION 7: SPLIT ROADS INTO INDIVIDUAL SEGMENTS
# ============================================================

def split_road_features(features, split_points):

    if not features:
        logger.warning("Cannot split roads: no road features found")
        return []

    segments = []
    unsplit_count = 0

    for index, feature in enumerate(features):

        road = feature["geometry"]

        points = split_points.get(index, [])

        if points:

            try:

                result = split(
                    road,
                    MultiPoint(points)
                )

                road_parts = extract_road_lines(result)

                if not road_parts:
                    road_parts = [road]

            except Exception:

                logger.warning(
                    "Could not split road feature %s; retaining original geometry",
                    feature["feature_id"],
                    exc_info=True
                )

                road_parts = [road]
                unsplit_count += 1

        else:

            road_parts = [road]

        for part in road_parts:

            if part.length == 0:
                continue

            segments.append({
                "geometry": part,
                "feature_id": feature["feature_id"],
                "attributes": feature["attributes"]
            })

    logger.info(
        "Road splitting completed: %s segments generated, %s roads retained unsplit",
        len(segments),
        unsplit_count
    )

    record_statistics(
        "road_analysis",
        f"Road splitting completed. "
        f"Generated {len(segments)} road segments. "
        f"{unsplit_count} roads were retained unsplit after splitting errors."
    )

    return segments


# ============================================================
# SECTION 8: BUILD THE ROAD GRAPH
# ============================================================

def build_road_graph(segments):

    if not segments:
        logger.warning("Cannot build road graph: no road segments found")
        return nx.MultiDiGraph()

    G = nx.MultiDiGraph()

    def make_node(coordinate):

        return (
            round(coordinate[0], 3),
            round(coordinate[1], 3)
        )

    unknown_direction_count = 0

    for segment in segments:

        road = segment["geometry"]

        attributes = segment["attributes"]

        start_node = make_node(road.coords[0])
        end_node = make_node(road.coords[-1])

        G.add_node(
            start_node,
            x=start_node[0],
            y=start_node[1]
        )

        G.add_node(
            end_node,
            x=end_node[0],
            y=end_node[1]
        )

        distance = road.length

        direction = attributes.get("_oneway", "unknown")

        if direction == "unknown":
            unknown_direction_count += 1

        edge_attributes = {
            key: value
            for key, value in attributes.items()
            if not key.startswith("_")
        }

        edge_attributes.update({
            "source_feature_id": segment["feature_id"],
            "weight": distance,
            "length": distance,
            "geometry": road,
            "direction_assumed": direction == "unknown"
        })

        # Add the permitted forward direction.
        if direction in ["forward", "both", "unknown"]:

            G.add_edge(
                start_node,
                end_node,
                **edge_attributes
            )

        # Add the reverse direction where permitted.
        if direction in ["reverse", "both", "unknown"]:

            reverse_geometry = LineString(
                list(road.coords)[::-1]
            )

            reverse_attributes = {
                **edge_attributes,
                "geometry": reverse_geometry
            }

            G.add_edge(
                end_node,
                start_node,
                **reverse_attributes
            )

    logger.info(
        "Road graph construction completed: %s nodes, %s directed edges",
        G.number_of_nodes(),
        G.number_of_edges()
    )

    logger.info(
        "%s road segments had unknown direction and were treated as two-way",
        unknown_direction_count
    )

    record_statistics(
        "road_analysis",
        f"Road graph constructed. "
        f"Nodes: {G.number_of_nodes()}. "
        f"Directed edges: {G.number_of_edges()}. "
        f"Unknown-direction segments treated as two-way: {unknown_direction_count}."
    )

    return G


# ============================================================
# SECTION 9: CONVERT GRAPH NODES INTO A GEODATAFRAME
# ============================================================

def extract_graph_nodes(G, crs):

    if G is None or G.number_of_nodes() == 0:
        logger.warning("Cannot extract graph nodes: graph is empty")

        return gpd.GeoDataFrame(
            columns=["node_id", "x", "y", "geometry"],
            geometry="geometry",
            crs=crs
        )

    records = []

    for node_id, attributes in G.nodes(data=True):

        records.append({
            "node_id": node_id,
            "x": attributes["x"],
            "y": attributes["y"],
            "geometry": Point(
                attributes["x"],
                attributes["y"]
            )
        })

    nodes_gdf = gpd.GeoDataFrame(
        records,
        geometry="geometry",
        crs=crs
    )

    logger.info(
        "Extracted %s graph nodes into GeoDataFrame",
        len(nodes_gdf)
    )

    return nodes_gdf


# ============================================================
# SECTION 10: CONVERT GRAPH EDGES INTO A GEODATAFRAME
# ============================================================

def extract_graph_edges(G, crs):

    if G is None or G.number_of_edges() == 0:
        logger.warning("Cannot extract graph edges: graph has no edges")

        return gpd.GeoDataFrame(
            columns=[
                "start_node",
                "end_node",
                "edge_key",
                "geometry"
            ],
            geometry="geometry",
            crs=crs
        )

    records = []

    for start_node, end_node, key, attributes in G.edges(
        keys=True,
        data=True
    ):

        records.append({
            "start_node": start_node,
            "end_node": end_node,
            "edge_key": key,
            **attributes
        })

    edges_gdf = gpd.GeoDataFrame(
        records,
        geometry="geometry",
        crs=crs
    )

    logger.info(
        "Extracted %s directed road edges into GeoDataFrame",
        len(edges_gdf)
    )

    return edges_gdf


# ============================================================
# SECTION 11: VALIDATE THE ROAD GRAPH
# ============================================================

def validate_road_graph(G, nodes, edges):

    if G is None:
        logger.warning("Road graph is missing")
        return False

    if G.number_of_nodes() == 0:
        logger.warning("The road graph contains no nodes")
        return False

    if G.number_of_edges() == 0:
        logger.warning("The road graph contains no edges")
        return False

    if nodes is None or nodes.empty:
        logger.warning("Node GeoDataFrame is empty")
        return False

    if edges is None or edges.empty:
        logger.warning("Edge GeoDataFrame is empty")
        return False

    logger.info("Road graph validation successful")

    logger.info(
        "Final network: %s nodes, %s directed edges",
        G.number_of_nodes(),
        G.number_of_edges()
    )

    record_statistics(
        "road_analysis",
        f"Road graph validation successful. "
        f"Final network contains {G.number_of_nodes()} nodes "
        f"and {G.number_of_edges()} directed edges."
    )

    return True


# ============================================================
# SECTION 12: MAIN ROAD ANALYSIS FUNCTION
# ============================================================

def road_analysis(data):

    # --------------------------------------------------------
    # SAFETY CHECK
    # Stop immediately if no data is passed.
    # --------------------------------------------------------

    if data is None:

        logger.warning(
            "Road analysis skipped: no input data was provided"
        )

        record_statistics(
            "road_analysis",
            "Analysis skipped because no input data was provided."
        )

        return None

    if not isinstance(data, (list, tuple)) or len(data) == 0:

        logger.warning(
            "Road analysis skipped: input data is empty or invalid"
        )

        record_statistics(
            "road_analysis",
            "Analysis skipped because input data was empty or invalid."
        )

        return None

    logger.info("Starting road network analysis")

    try:

        # ----------------------------------------------------
        # Retrieve the input layers.
        # ----------------------------------------------------

        network_layer = None
        source_layer = None
        target_layer = None

        for layer in data:

            if not isinstance(layer, dict):
                logger.warning("Skipping invalid input layer entry")
                continue

            label = layer.get("label")
            layer_data = layer.get("data")

            if label == "NETWORK_LAYER":
                network_layer = layer_data

            elif label == "SOURCE_LAYER":
                source_layer = layer_data

            elif label == "TARGET_LAYER":
                target_layer = layer_data

        # ----------------------------------------------------
        # Validate the road network.
        # ----------------------------------------------------

        if network_layer is None or network_layer.empty:

            logger.warning("No road network data was provided")

            record_statistics(
                "road_analysis",
                "Road analysis stopped because the network layer was missing or empty."
            )

            return None

        if network_layer.crs is None:

            logger.warning("Road network has no CRS")

            record_statistics(
                "road_analysis",
                "Road analysis stopped because the road network has no CRS."
            )

            return None

        if not network_layer.crs.is_projected:

            logger.warning(
                "Road network must use a projected CRS"
            )

            record_statistics(
                "road_analysis",
                f"Road analysis stopped because the network CRS "
                f"({network_layer.crs}) is not projected."
            )

            return None

        logger.info(
            "Road network retrieved successfully: %s features",
            len(network_layer)
        )

        logger.info(
            "Road network CRS: %s",
            network_layer.crs
        )

        record_statistics(
            "road_analysis",
            f"Road network retrieved successfully. "
            f"Features: {len(network_layer)}. "
            f"CRS: {network_layer.crs}."
        )

        # ----------------------------------------------------
        # Identify and normalise available road attributes.
        # ----------------------------------------------------

        detected = detect_road_columns(
            network_layer
        )

        roads = normalise_road_attributes(
            network_layer,
            detected
        )

        # ----------------------------------------------------
        # Extract individual road features.
        # ----------------------------------------------------

        features = prepare_road_features(
            roads
        )

        if not features:

            logger.warning("No usable road geometries found")

            record_statistics(
                "road_analysis",
                "Road analysis stopped because no usable road geometries were found."
            )

            return None

        # ----------------------------------------------------
        # Identify valid road intersections.
        # ----------------------------------------------------

        split_points = find_valid_intersections(
            features
        )

        # ----------------------------------------------------
        # Split roads at valid intersection points.
        # ----------------------------------------------------

        segments = split_road_features(
            features,
            split_points
        )

        if not segments:

            logger.warning("No usable road segments found")

            record_statistics(
                "road_analysis",
                "Road analysis stopped because no usable road segments were generated."
            )

            return None

        # ----------------------------------------------------
        # Construct the directed road graph.
        # ----------------------------------------------------

        G = build_road_graph(
            segments
        )

        # ----------------------------------------------------
        # Convert graph elements into GeoDataFrames.
        # ----------------------------------------------------

        nodes = extract_graph_nodes(
            G,
            network_layer.crs
        )

        edges = extract_graph_edges(
            G,
            network_layer.crs
        )

        # ----------------------------------------------------
        # Validate the generated graph.
        # ----------------------------------------------------

        if not validate_road_graph(
            G,
            nodes,
            edges
        ):

            logger.warning(
                "Road analysis stopped: generated graph failed validation"
            )

            return None

        # ----------------------------------------------------
        # Store original input layers and CRS in graph metadata.
        # ----------------------------------------------------

        G.graph["source_layer"] = source_layer
        G.graph["target_layer"] = target_layer
        G.graph["crs"] = network_layer.crs

        # ----------------------------------------------------
        # Final logging and statistics.
        # ----------------------------------------------------

        logger.info("Road analysis completed successfully")

        logger.info(
            "Final output: %s nodes, %s directed edges",
            len(nodes),
            len(edges)
        )

        record_statistics(
            "road_analysis",
            f"Road analysis completed successfully. "
            f"Input road features: {len(network_layer)}. "
            f"Extracted road lines: {len(features)}. "
            f"Generated road segments: {len(segments)}. "
            f"Graph nodes: {len(nodes)}. "
            f"Directed graph edges: {len(edges)}."
        )

        return G, nodes, edges

    except Exception:

        logger.exception(
            "An unexpected error occurred during road analysis"
        )

        record_statistics(
            "road_analysis",
            "Road analysis failed due to an unexpected error. "
            "Check the application log for details."
        )

        return None
