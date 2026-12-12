import pandas as pd

def clean_csv(data_path):
    lat = ["latitude", "lat", "y"]
    lon = ["longitude", "lon", "long", "x"]
    columns = data_path.columns


    lat_col = None
    for col in lat:
        if col in columns:
            lat_col = col
            break

    lon_col = None
    for col in lon:
        if col in columns:
            lon_col = col
            break

    id_col = None
    for col in ["unique_id", "id", "ID", "Unique_ID", "UNIQUE_ID"]:
        if col in columns:
            id_col = col
            break
        
    
    if lat_col is None or lon_col is None:
        raise ValueError(f"there is no identified columns to indicate latitude & longitude supported are ({lat}, {lon})")

    data_path[lat_col] = is_num(data_path[lat_col])
    data_path[lon_col] = is_num(data_path[lon_col])

    ready = data_path[data_path[lat_col].notna() & data_path[lon_col].notna()]

    if id_col is None:
        cleaned = ready.drop_duplicates(subset=[lon_col, lat_col], keep="first")
    else:
        cleaned = ready.drop_duplicates(subset=[id_col], keep="first") 

    return cleaned


def is_num(val):
    to_num = pd.to_numeric(val, errors="coerce")
    return to_num