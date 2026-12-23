# GeoReach NG

**What is close to what, and who does it affect?**

Something can look close on a map and still be a long way off once you follow the roads. GeoReach NG checks both. Give it a set of places, the points you care about and a travel network, choose a distance, and it tells you which places are within reach.

Built by **Pod 5, GeoDev Lab Africa**.

## The four layers

| Layer | What it means | Examples |
|---|---|---|
| **Source** | The places you are counting | Buildings, homes |
| **Target** | What you measure the distance to | Clinics, schools, an outbreak point |
| **Network** | The way to travel | Roads, waterways |
| **Boundary** | Your study area | A state or LGA |

## What you can ask

- **Health:** how many buildings are within 500 m of a clinic by road?
- **Education:** are schools spread fairly, or bunched in one part of an area?
- **Outbreaks:** which buildings are within 500 m or 1,000 m of where it started?
- **Water:** which places are close to an affected point along a waterway?

## What you get

- Straight-line coverage and network coverage for your distance
- How many targets each source can reach
- How many sources are near each target, with its location
- A map (PNG) of straight-line coverage
- A report (PDF, TXT or both)

## Install

You need Python 3.12 or newer. The package list lives in `pyproject.toml`.

**With [uv](https://docs.astral.sh/uv/) (recommended):**

```bash
uv sync
```

**With pip:**

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
```

## Your data

Put these in a `data/` folder:

| Layer | Format | Notes |
|---|---|---|
| Source | `.gpkg` or `.shp` | |
| Target | `.csv` with latitude and longitude, or `.gpkg` / `.shp` | |
| Network | `.gpkg` or `.shp` lines | |
| Boundary | `.gpkg` or `.shp` | Needs a `NAME_2` column (LGA name) if you want clipping |

Our health test used the GRID3 Nigeria health facility dataset.

## Run it

1. Open `run/config.py` and set your file paths, layer names, study area, distance (in metres) and report format.
2. Choose a CRS in metres for your area `EPSG:32631`.
3. From the project folder, run:

```bash
uv run python run/main.py      # if you used uv
python run/main.py             # if you used pip
```

## Where to find your results

| Folder | What is inside |
|---|---|
| `outputs/reports/` | The report |
| `outputs/maps/` | The map |
| `outputs/tables/` | One row per source with its network distance |
| `logs/` | What happened during the run, useful when something breaks |

## Read the results with care

- The answers are only as good as the data. A missing road can make a near place look far away.
- Where the network data does not give a direction, we assume both ways.
- Each place is joined to the nearest part of the network, even if it is some distance off.
- Only targets inside the study area are counted.
- Outbreak use is a first screening by distance. It does not model how a disease spreads. For airborne spread, look at the straight-line result too, since air does not follow roads.

## What is next

We are still learning and improving. On our list: a network-distance map, targets just across the boundary, and faster loading.

Found a bug or have an idea? Tell us. We would love to hear it.
