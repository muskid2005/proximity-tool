from proximitytool.modules.data_loader import load_data
from proximitytool.modules.data_cleaning import clean_data
from config import SOURCE_LAYER, TARGET_LAYER, NETWORK_LAYER, BOUNDARY_LAYER, ANALYSIS_CRS, THRESHOLD_DISTANCE, OUTPUT_FORMAT
from proximitytool.modules.export_results import export_results
from proximitytool.modules.logs_configuration import configure_logging
from proximitytool.extras.logging_start import start_logger
from proximitytool.modules.crs_manager import convert_crs
from config import ANALYSIS_CRS, THRESHOLD_DISTANCE, TARGET_LAYER_CRS, CLIP_BOUNDARY, STUDY_AREA
from proximitytool.modules.statistics_generator import stats
from proximitytool.modules.proximity_analysis import building_proximity
from proximitytool.modules.data_cliper import clip_data
from proximitytool.modules.map_generator import generate_map
from proximitytool.modules.road_network import road_analysis
from proximitytool.modules.road_distance_analysis import road_distance_analysis
import logging
logger = logging.getLogger("main")


layers = [
    {"layer": "source",
     "path": SOURCE_LAYER
    },
    {"layer": "boundary",
     "path": BOUNDARY_LAYER
    },
    {"layer": "target",
     "path": TARGET_LAYER
    },
    {"layer": "network",
        "path": NETWORK_LAYER
    },
]

def run_main(layers, analysis_crs, target_crs, buffer_dist, check, area, output_format):
    configure_logging()
    start_logger()

    logger.info("Loadiing data")
    respond = load_data(layers)

    logger.info("Cleaning data")
    data = clean_data(respond, target_crs)

    logger.info("Converting data crs")
    reprojected_datas = convert_crs(data, analysis_crs)
    
    logger.info("Clipping data")
    clipped = clip_data(reprojected_datas, check, area)
    
    logger.info("Creating buffer around target data")
    proximity = building_proximity(clipped, buffer_dist)

    logger.info("Analysing network data")
    road_ana= road_analysis(clipped)

    logger.info("Running final analysis on network data")
    road_distance_analysis(road_ana, buffer_dist)

    logger.info("Generating map")
    generate_map(clipped, proximity, buffer_dist, area)

    logger.info("Generating report")
    export_results(stats, area, output_format)


run_main(layers, ANALYSIS_CRS, TARGET_LAYER_CRS, THRESHOLD_DISTANCE, CLIP_BOUNDARY, STUDY_AREA, OUTPUT_FORMAT)



