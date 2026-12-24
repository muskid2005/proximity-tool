from proximitytool.modules.index import run_main
from config import ANALYSIS_CRS, NETWORK_LAYER, TARGET_LAYER, THRESHOLD_DISTANCE, OUTPUT_FORMAT, TARGET_LAYER_CRS, CLIP_BOUNDARY, STUDY_AREA, SOURCE_LAYER, BOUNDARY_LAYER, STUDY_AREALEVEL, STATE_COLUMN, LGA_COLUMN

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

run_main(layers, ANALYSIS_CRS, TARGET_LAYER_CRS, THRESHOLD_DISTANCE, CLIP_BOUNDARY, STUDY_AREA, OUTPUT_FORMAT, STUDY_AREALEVEL, STATE_COLUMN, LGA_COLUMN)



