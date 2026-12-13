from proximitytool.modules.data_loader import load_source, load_boundary, load_network, load_target
from proximitytool.modules.data_cleaning import clean_csv, clean_geodata
from config import SOURCE_LAYER, TARGET_LAYER, NETWORK_LAYER, BOUNDARY_LAYER, ANALYSIS_CRS, THRESHOLD_DISTANCE

# import path_analysis from data loader to check extension

test = load_target(SOURCE_LAYER)

check = clean_geodata(test)
print (check)

