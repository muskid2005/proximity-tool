import logging
from proximitytool.modules.statistics_generator import statistics
from pathlib import Path
from proximitytool.modules.statistics_generator import statistics


logger = logging.getLogger(__name__)

def convert_crs(data, epsg):
    
    projceted_datas=[]
    epsg_num = epsg.split(":")[1]

    if epsg.strip() == "":
        logger.error("ANALYSIS_CRS cannot be empty")
        raise ValueError("ANALYSIS_CRS cannot be empty")
    
    if len(epsg_num) > 5 or len(epsg_num) < 5:
        logger.error(f"{epsg} is not supported, the supported format is {"EPSG:326**"}, ** representing your zone")
        raise ValueError(f"{epsg} is not supported, the supported format is {"EPSG:326**"}, ** representing your zone")
    elif not epsg_num.isdigit():
        logger.error(f"invalid {epsg} value, type of {epsg} should be a number")
        raise ValueError(f"invalid {epsg} value, type of {epsg} should be a number")
    for i in data:
        name = Path(i["name"]).stem
        projected_crs = i["data"].to_crs(epsg)
        projceted_datas.append({
            "name": i["name"],
            "data": projected_crs,
            "label": i["label"]
        })
        statistics({
            "name": "data_used",
            "content": f"{name} has been converted to {epsg}"
        })
        logger.info(f"successfully converted {name} to {epsg}")

    return projceted_datas