from proximitytool.modules.data_loader import load_source, load_boundary, load_network, load_target
from proximitytool.modules.data_cleaning import clean_csv, clean_geodata
from config import SOURCE_LAYER, TARGET_LAYER, NETWORK_LAYER, BOUNDARY_LAYER, ANALYSIS_CRS, THRESHOLD_DISTANCE
from proximitytool.modules.statistics_generator import stats
from proximitytool.modules.logs_configuration import configure_logging


# import path_analysis from data loader to check extension

# print (check)

def func_run():
    configure_logging()
    test1 = load_source(SOURCE_LAYER)
    test2 = load_boundary(BOUNDARY_LAYER)
    # test3 = load_network(NETWORK_LAYER)
    test4 = load_target(TARGET_LAYER)
    clean_geodata(test1["data"], test1["path"])
    clean_geodata(test2["data"], test2["path"])
    # clean_geodata(test3["data"], test3["path"])
    clean_csv(test4["data"], test4["path"])

func_run()
print (stats)

