import logging
import geopandas as gpd
from proximitytool.modules.statistics_generator import statistics

logger = logging.getLogger("__name__")


# we can get name, data, label

def clip_boundary(data, check, area, level, state_col, lga_col):
    if check.lower() == "no":
        return
    elif check.lower() == "yes":
        for i in data:
            if i["label"] == "BOUNDARY_LAYER":
                table = i["data"]
                if level.lower() == "state":
                    column = state_col
                elif level.lower() == "lga":
                    column = lga_col
                else:
                    raise ValueError("STUDY_AREALEVEL must be 'lga' or 'state'")
                
                if column not in table.columns:
                    logger.error(f"Boundary file has no '{column}' column")
                    raise ValueError(f"Your boundary file has no '{column}' column, so it cannot be used for {level} level. Use a {level} boundary file")
                
                clip = table.loc[table[column].str.lower().str.strip() == area.lower().strip()]

                if clip.empty:
                    logger.error(f"Study area '{area}' was not found in the boundary layer")
                    raise ValueError(f"Study area '{area}' was not found in the boundary layer")
                
                logger.info(f"Extracted the boundary area: {area}")
                statistics({
                                    "name": "clip",
                                    "content": f"Extracted the boundary area: {area}"
                                })
                return {
                     "name": i["name"],
                     "data": clip,
                     "label": i["label"]
                }
                
        
    else:
        logger.error("Invalid input for CLIP_BOUNDARY. Please use 'yes' or 'no'.")
        raise ValueError("Invalid input for CLIP_BOUNDARY. Please use 'yes' or 'no'.")

def clip_data(data, check, area, level, state_col, lga_col):
    if check.lower() == "no":
        return data
    boundary = clip_boundary(data, check, area, level, state_col, lga_col)
    filtered_data = []
    filtered_data.append(boundary)
    for i in data:
        if i["label"] == "NETWORK_LAYER":

            layer = i["data"]

            boundary_geometry = boundary["data"].geometry.unary_union

            roads_filtered = gpd.clip(
                layer,
                boundary_geometry
            )

            filtered_data.append({
                "name": i["name"],
                "data": roads_filtered,
                "label": i["label"]
            })

            statistics({
                "name": "clip",
                "content": f"{len(roads_filtered)} network features within the boundary area: {area}"
            })

            logger.info(
                f"Clipped the network data to fit the boundary area: {area}"
            )

        elif i["label"] == "SOURCE_LAYER":
            source_filtered = gpd.clip(i["data"], boundary["data"].geometry)
            filtered_data.append({
                    "name": i["name"],
                    "data": source_filtered,
                    "label": i["label"]
            })

            statistics({
                "name": "clip",
                "content": f"{len(source_filtered)} source features within the boundary area: {area}"
            })
            logger.info(f"Clipped the source area to fit the boundary area: {area}")
        elif i["label"] == "TARGET_LAYER":
                    target_filtered = gpd.clip(i["data"], boundary["data"].geometry) 
                    filtered_data.append({
                            "name": i["name"],
                            "data": target_filtered,
                            "label": i["label"]
                    })
                    statistics({
                        "name": "clip",
                        "content": f"{len(target_filtered)} target features within the boundary area: {area}"
                    })
                    logger.info(f"Clipped the target area to fit the boundary area: {area}")

    return filtered_data