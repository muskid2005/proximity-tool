from proximitytool.modules.data_loader import load_data
from proximitytool.modules.data_cleaning import clean_data
from config import SOURCE_LAYER, TARGET_LAYER, NETWORK_LAYER, BOUNDARY_LAYER, ANALYSIS_CRS, THRESHOLD_DISTANCE
from proximitytool.modules.logs_configuration import configure_logging
from proximitytool.extras.logging_start import start_logger
from proximitytool.modules.crs_manager import convert_crs
from config import ANALYSIS_CRS
from config import TARGET_LAYER_CRS
from proximitytool.modules.statistics_generator import stats
# import path_analysis from data loader to check extension

# print (check)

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

def run_main(layers, analysis_crs, target_crs):
    configure_logging()
    start_logger()
    
    respond = load_data(layers)
    data = clean_data(respond, target_crs)
    reprojected_datas = convert_crs(data, analysis_crs)
    # print(reprojected_datas)

run_main(layers, ANALYSIS_CRS, TARGET_LAYER_CRS)
print(stats)


