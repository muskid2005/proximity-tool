import pandas as pd


def is_num(val):
    to_num = pd.to_numeric(val, errors="coerce")
    return to_num

def clean_csv(data):
    lat = ["latitude", "lat", "y"]
    lon = ["longitude", "lon", "long", "x"]
    columns = data.columns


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

    data[lat_col] = is_num(data[lat_col])
    data[lon_col] = is_num(data[lon_col])

    ready = data[data[lat_col].notna() & data[lon_col].notna()]

    if id_col is None:
        cleaned = ready.drop_duplicates(subset=[lon_col, lat_col], keep="first")
    else:
        cleaned = ready.drop_duplicates(subset=[id_col], keep="first") 

    return cleaned


def clean_geodata(data):

    complete = data[data["geometry"].notna()]
    duplicate = complete.drop_duplicates(subset=["geometry"], keep= "first")

    return duplicate
    
