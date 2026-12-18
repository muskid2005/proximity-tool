import geopandas as gpd
import logging
from proximitytool.modules.statistics_generator import statistics

logger = logging.getLogger(__name__)

def buffer(layer, buffer):

    target_layer = None
    source_layer = None

    for i in layer:
        if i["label"] == "TARGET_LAYER":
            target_layer = i["data"]
        elif i["label"] == "SOURCE_LAYER":
            source_layer = i["data"]

    layer_copy = target_layer.copy()
    count = len(layer_copy)
    layer_copy["geometry"] = target_layer.buffer(buffer)
    statistics({
        "name": "buffer",
        "content": f"Buffered {count} target points"
    })
    logging.info(f"Buffered {count} target points")

    joined = gpd.sjoin(
        source_layer,
        layer_copy,
        how="inner",
        predicate="within"
    )
    id_col = None
    for col in ["unique_id", "id", "ID", "Unique_ID", "UNIQUE_ID"]:
        if col in joined.columns:
            id_col = col
            break

    count = joined.groupby(id_col).size().reset_index(name="building_count")
    logging.info(f"generated building that fall within {buffer}m of each target area")
    # statistics({
    #         "name": "buffer",
    #         "content": f""
    #     })
    return count