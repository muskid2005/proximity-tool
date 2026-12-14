from proximitytool.modules.data_loader import load_data
from proximitytool.modules.data_cleaning import clean_data
from config import SOURCE_LAYER, TARGET_LAYER, NETWORK_LAYER, BOUNDARY_LAYER, ANALYSIS_CRS, THRESHOLD_DISTANCE
from proximitytool.modules.logs_configuration import configure_logging
from proximitytool.extras.logging_start import start_logger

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

def run_main(layers):
    configure_logging()
    start_logger()
    
    respond = load_data(layers)
    clean_data(respond)

run_main(layers)

# def func_run():

#     
#     clean_geodata(test1["data"], test1["path"])
#     clean_geodata(test2["data"], test2["path"])
#     # clean_geodata(test3["data"], test3["path"])
#     clean_csv(test4["data"], test4["path"])

# func_run()

