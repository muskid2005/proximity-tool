from proximitytool.modules.data_loader import load_source, load_boundary, load_network, load_target
from proximitytool.modules.data_cleaning import clean_csv
from config import SOURCE_LAYER, TARGET_LAYER, NETWORK_LAYER, BOUNDARY_LAYER, ANALYSIS_CRS, THRESHOLD_DISTANCE


test = load_target(TARGET_LAYER)

check = clean_csv(test)
print (check)

# def check():
#     if test[test["latitude"].all()]:
#         pass
#     length = test[test["latitude"]].length
#     return length

# check()