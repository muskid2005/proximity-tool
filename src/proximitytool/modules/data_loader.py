import pandas as pd
import geopandas as gpd
from pathlib import Path
import pyogrio

def path_analysis(file_path):
    path = Path(file_path)

    if not path.exists():
        raise ValueError(f"{file_path} does not exist")

    if not path.is_file():
        raise ValueError(f"The provided path is not a file path")
    
    extension = path.suffix.lower()

    if extension not in [".shp", ".gpkg", ".csv"]:
        raise ValueError(f"The uploaded file is not surported ({extension})")


    return extension

def data_reader(data_path):
   test = path_analysis(data_path)
   layer = pyogrio.list_layers(data_path)
   read_data = None
   if test == ".csv":
       read_data = pd.read_csv(data_path)
       return read_data
   elif test == ".gpkg":
       read_data = gpd.read_file(data_path, layer=layer[0][0])
       return read_data
   elif test == ".shp":
        read_data = gpd.read_file(data_path)
        return read_data

def load_source(source_path):
    source = data_reader(source_path)
    return source


def load_boundary(boundary_path):
    boundary = data_reader(boundary_path)
    return boundary


def load_target(target_path):
    target = data_reader(target_path)
    return target

def load_network(network_path):
    if network_path == None:
        return
    network = data_reader(network_path)
    return network