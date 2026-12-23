import pandas as pd
import geopandas as gpd
from pathlib import Path
import pyogrio
from proximitytool.modules.statistics_generator import statistics
import logging


logger = logging.getLogger(__name__)

def path_analysis(file_path):
    path = Path(file_path)

    if not path.exists():
        logger.error(f"{file_path} does not exist")
        raise ValueError(f"{file_path} does not exist")
        

    if not path.is_file():
        logger.error(f"The provided path is not a file path")
        raise ValueError(f"The provided path is not a file path")
        
    
    extension = path.suffix.lower()

    if extension not in [".shp", ".gpkg", ".csv"]:
        logger.error(f"The uploaded file is not surported ({extension})")
        raise ValueError(f"The uploaded file is not surported ({extension})")
    


    return extension

def data_reader(data_path):
   test = path_analysis(data_path)
   layer = pyogrio.list_layers(data_path)
   read_data = None
   data_len = 0
   if test == ".csv":
       read_data = pd.read_csv(data_path)
       data_len = len(read_data)
       logger.info(f"Completed reading {data_path}")
       return {"data": read_data, "length": data_len}
   elif test == ".gpkg":
       read_data = gpd.read_file(data_path, layer=layer[0][0])
       data_len = len(read_data)
       logger.info(f"Completed reading {data_path}")
       return {"data": read_data, "length": data_len}
   elif test == ".shp":
        read_data = gpd.read_file(data_path)
        data_len = len(read_data)
        logger.info(f"Completed reading {data_path}")
        return {"data": read_data, "length": data_len}

def report_sorter(path):
    len = data_reader(path)["length"]
    name = Path(path).stem
    data = {
        "name": "data_used",
        "content": f"File {name} Loaded with {len} {('record' if len == 1 else 'records')}"
    } 
    logger.info(f"File {name} Loaded with {len} {('record' if len == 1 else 'records')}")
    return data



def load_source(source_path):
    res = report_sorter(source_path)
    source = data_reader(source_path)["data"]
    statistics(res)
    logger.info(f"Loaded {source_path} Successfully")
    return {"data": source, "path": source_path, "label": "SOURCE_LAYER"}

def load_boundary(boundary_path):
    res = report_sorter(boundary_path)
    boundary = data_reader(boundary_path)["data"]
    statistics(res)
    logger.info(f"Loaded {boundary_path} Successfully")
    return {"data": boundary, "path": boundary_path, "label": "BOUNDARY_LAYER"}

def load_target(target_path):
    res = report_sorter(target_path)
    target = data_reader(target_path)["data"]
    statistics(res)
    logger.info(f"Loaded {target_path} Successfully")
    return {"data": target, "path": target_path, "label": "TARGET_LAYER"}

def load_network(network_path):
    if network_path == None:
        return
    res = report_sorter(network_path)
    network = data_reader(network_path)["data"]
    statistics(res)
    logger.info(f"Loaded {network_path} Successfully")
    return {"data": network, "path": network_path, "label": "NETWORK_LAYER"}

# ".shp", ".gpkg", ".csv"
def load_data(layers):
    data_list = []
    
    for i in layers:
        path = i["path"]
        layer = i["layer"]

        if not path: 
            logger.warning(f"Skipped unavailable data: {layer}")
        elif layer == "boundary":
            result = load_boundary(path)
            data_list.append(result)
        elif layer == "source":
            result =load_source(path)
            data_list.append(result)
        elif layer == "target":
            result =load_target(path)
            data_list.append(result)
        elif layer == "network":
            result =load_network(path)
            data_list.append(result)
        else:
            logging.error(f"INVALID LAYER INPUT: {path} has an invalid refrence name")
            raise ValueError(f"INVALID LAYER INPUT: {path} has an invalid refrence name")
    return data_list