# Escape New York

An open-world survival game for PC. New York City has been sealed off as a prison. You start with nothing, find gear, do quests, deal with gangs, and try to escape to the mainland.

## What is here so far

One city block at true scale: St Marks Place between 2nd and 1st Avenue in Manhattan. Buildings, trees and lamps are placed from open map data. Shop names are made up. There are no cars, people, quests or buildings to enter yet.

## Opening it

1. Install Unreal Engine **5.9**. The project uses Blueprints and Python only, so Visual Studio is not needed.
2. Put this folder at `D:\EscapeNewYork`. The scripts and the cache setting in `Config/DefaultEngine.ini` (`[Zen.AutoLaunch]`, `DataPath`) use that path. To use another place, change those paths first.
3. Open `EscapeNewYork.uproject`. The first start is slow because Unreal rebuilds its cache.
4. The map is `/Game/Maps/StMarksPlace`.

It was built on an RTX 2060 SUPER (8 GB) with 16 GB of memory.

## Folders

| Folder | Contents |
| --- | --- |
| `Config` | Unreal project settings |
| `Content` | The map, meshes, materials and textures |
| `Content/Python` | Scripts that run inside the Unreal editor |
| `SourceData` | Open map data, and `block.json` made from it |
| `Tools` | Scripts that run outside Unreal |
| `Screenshots` | Progress pictures |

`SourceAssets` is left out except for `dimensions.json`. You only need the rest of it to import the models, surfaces or meshes again.

## Getting the source assets back

In PowerShell, from the project folder:

```powershell
.\Tools\download_assets.ps1 -Kind texture -Names "asphalt_02,brown_brick_02,concrete_floor_02,concrete_pavement,grey_plaster_02,painted_brick,red_brick_03,red_bricks_04,red_sandstone_wall,rusty_metal_shutter,rusty_painted_metal,yellow_brick"
```

```powershell
.\Tools\download_assets.ps1 -Kind model -Names "cardboard_box_01,fire_hydrant,metal_trash_can,modular_fire_escape,rollershutter_door,street_lamp_01,trashbag,tree_small_02,utility_box_01"
```

`Tools/prepare_block.py` turns the map data into `block.json`, and `Tools/generate_meshes.py` turns that into the building and street meshes.

## Credits

- Map data © OpenStreetMap contributors, available under the [Open Database License (ODbL) 1.0](https://www.openstreetmap.org/copyright). This credit must also appear in the game. `SourceData/osm_stmarks.json` is an extract of that data, and `SourceData/block.json` is partly derived from it.
- Building footprints and heights, PLUTO lots and the 2015 Street Tree Census: [NYC Open Data](https://opendata.cityofnewyork.us/).
- The models and surfaces listed above: [Poly Haven](https://polyhaven.com/), [CC0](https://polyhaven.com/license).

Dataset numbers and a link to each Poly Haven item are in [CREDITS.md](CREDITS.md).
