# ADJUST THE FILE PATHS BELOW TO MATCH YOUR SYSTEM

BOUNDARY_LAYER = "data/NGA_adm/NGA_adm2.shp"
# BOUNDARY_LAYER = "data/ogbomosho_north.gpkg"
SOURCE_LAYER = "data/buildings_ogbomosho_north.gpkg" # building layer
TARGET_LAYER = "data/GRID3_NGA_health_facility_v3_0_-1424872455449557578.csv" # facilities layer: mosque, church hospitals etc 
TARGET_LAYER_CRS = "EPSG:4326"

NETWORK_LAYER = "data/ogbomosho_north_roads.gpkg" # road layer, water layer etc
# NETWORK_LAYER = None # road layer, water layer etc

CLIP_BOUNDARY = "yes" # if your data exceed your study area you can clip to a specific area
STUDY_AREA = "oyo" # name your study area if the data you want to work with exceed your study area
STUDY_AREALEVEL = "state" # LGA or STATE


ANALYSIS_CRS = "EPSG:32631" # the refrence system your study area falls in
THRESHOLD_DISTANCE = 500 # your buffer distance
OUTPUT_FORMAT = "pdf" # can be txt pdf or both


STATE_COLUMN = "NAME_1"   # column with state names in your boundary file
LGA_COLUMN = "NAME_2"     # column with LGA names