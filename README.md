# Escape New York

An open-world survival game for PC. New York City has been sealed off as a prison. You start with nothing, find gear, do quests, deal with gangs, and try to escape to the mainland.

## What is here so far

Lower Manhattan at true scale, from the Manhattan Bridge up to about 55th Street on the west side: the East Village, Lower East Side, Greenwich Village, SoHo, Chelsea, Gramercy, Kips Bay and Midtown, with the Empire State Building and up to Grand Central. That is 1,156 squares of 128 m in one joined map.

- Building footprints, heights, street trees, curbs and ground levels come from open city data. Fronts are built from shared parts by rules, so they are not copies of the real fronts.
- People walk, stand, cross with the lights and walk dogs. Some live on the street.
- About 3,800 moving cars follow the real street directions and stop at the traffic lights.
- The Hudson and East River have a seawall and piers. New Jersey, Brooklyn and Queens are a backdrop.

- St Marks Place, 2nd Avenue and the blocks around them are being made more realistic first: made-up shop names, shop interiors, awnings, posters, graffiti, worn streets, new street trees, a dusk version, about 4,100 extra people, nearly full kerbs, cafe tables, and city buses that stop on 2nd Avenue. The other neighborhoods follow.

- The East Village can fall apart in six stages, from a normal day to gangs holding the blocks. One number drives lights, people, traffic, shops, fires and barricades.
- A few parked cars can be driven.

There are no quests, bridges or buildings to enter yet. [PROGRESS.md](PROGRESS.md) has measurements and known problems.

**The big city map is not stored here.** The scripts below rebuild it from open data. What opens straight away is the first version of one block, `/Game/Maps/StMarksPlace`.

## Playing the packaged build

Double-click `Play Escape New York.bat` after step 9 below. Mouse to look, W A S D to walk, Shift to jog, Space to jump, F to fly (E up, Q down), T for day or dusk, L for a torch, Alt+F4 to quit.

G next to one of the four drivable cars gets in and out: W A S D to drive, Space for the handbrake. C goes to the next stage of the collapse, 1 to 6 pick a stage, and V lets the city fall slowly by itself. For tests, start the game with `-stage=80` (percent) or `-fall`.

## Opening it

1. Install Unreal Engine **5.9**. The project uses Blueprints and Python only, so Visual Studio is not needed.
2. Put this folder at `D:\EscapeNewYork`. The scripts and the cache setting in `Config/DefaultEngine.ini` (`[Zen.AutoLaunch]`, `DataPath`) use that path. To use another place, change those paths first.
3. Install [Git LFS](https://git-lfs.com/) before cloning, or run `git lfs pull` afterwards.
4. Open `EscapeNewYork.uproject`. The first start is slow because Unreal rebuilds its cache.

It was built on an RTX 2060 SUPER (8 GB) with 16 GB of memory. At 2560 x 1080, driving down the two busy streets, the packaged city averages about 57 frames per second there; the slowest 1% of frames run at about 46.

## Folders

| Folder | Contents |
| --- | --- |
| `Config` | Unreal project settings |
| `Content` | The first map, meshes, materials and textures |
| `Content/Python` | Scripts that run inside the Unreal editor |
| `Content/Python/city` | The same, for the big city map |
| `SourceData` | Open map data for the first block, and `block.json` made from it |
| `Tools` | Scripts that run outside Unreal |
| `Tools/city` | Scripts that plan and build the big city |
| `Screenshots` | Progress pictures |

## Rebuilding the city

This is a developer workflow, not an installer. It takes many hours, about 3 GB of downloads for people and cars, and plenty of free disk space. Nobody has yet run it from an empty copy, so expect to fix small things.

Python here means the one that comes with Unreal, always run with `-I`:

```powershell
$py = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
```

### 1. Once per PC

1. Get the Poly Haven models and surfaces with `Tools\download_assets.ps1`. The two commands are under "Source assets" below.
2. Outside Unreal, run `fetch_people.py`, `car_textures.py`, `split_cars.py` and `make_kit.py` from `Tools/city`.
3. Open the editor and run these from `Content/Python/city`, in this order. `Tools\city\ue.ps1 -Scripts "city\first.py,city\second.py"` runs them for you.
   - Surfaces and props: `city_materials.py`, `quiet_stone.py`, `city_props.py`, `grass_material.py`, `street_kit.py`
   - People and dogs: `people_import.py` (six people a run, repeat until none are left), `people_props.py`, `people_anim.py`, `dog_walk.py`, `people_talk.py`, `people_bump.py`, `people_moves.py`, `people_lods.py`, `people_look.py`
   - Cars: `car_import.py`, `car_split_import.py`, `car_tint.py`, `taxi_join.py`
   - Movement: `mover_blueprint.py`, `traffic_blueprint.py`, `talk_blueprint.py` (run `make_voices.py` outside Unreal and `city_sound.py` first)

### 2. For each neighborhood

[Tools/city/areas.json](Tools/city/areas.json) lists the boxes, oldest first. The `seam_` entries are strips across shared borders. They only need step 1, and must be there before the areas that use them.

1. `fetch_area.py <name> <south> <west> <north> <east>` downloads the map data. For an area with a `with` list, copy that list into `SourceData/areas/<name>/area.json`.
2. Once, `fetch_shore.py` downloads the shoreline.
3. Run in this order, each with `<name>`: `plan_area.py`, `plan_props.py`, `clear_walls.py` (once, for all areas), `plan_streets.py`, `plan_people.py`, `make_ground.py`.
4. `build_batches.ps1 -Area <name> -Map EastVillage` puts the buildings into the map.
5. `traffic.py <name>`, then `traffic_check.py <name> --drop`, then `traffic_check.py <name>`. The last one must say "no cars touch".
6. `plan_drive.py` sets up a test drive. Then run `fill_area.ps1 -Area <name> -Refill <neighbours, newest first> -Only refill,people,traffic,drive`.

### 3. The rivers

1. `make_water.py <name>`, `fetch_banks.py` and `make_banks.py <name>`, with any finished area as the name.
2. `fill_area.ps1 -Area <name> -Only water,banks`

### 4. Making the streets look used

1. Outside Unreal: `draw_signs.ps1`, `draw_plates.ps1`, `make_dress.py`, `make_trees.py`, `plan_parks.py <name>`, then `dress.py <name> pilot` or `dress.py <name> all`. The fonts named in [CREDITS.md](CREDITS.md) must be in `SourceAssets/fonts`.
2. `edit.ps1 -Area <name> -List dress_<name> -Only dress` runs editor scripts on those squares. Give it `city_materials.py`, `quiet_stone.py`, `dress_import.py`, `tree_import.py`, `tree_boxes.py`, `people_look.py`, `walker_blueprint.py`, `city_look.py`, `lamp_lights.py` and `city_level.py` with `-Scripts`. Run `city_level.py` again with `-Only props` for the trees.
3. `spots.ps1 -Name <label>` photographs the packaged game from fixed places, for before and after pictures. `motion.ps1` takes several in a row, to check how people and cars move.

### 5. Busy streets

The streets named in `BUSY` in `plan_busy.py` and `traffic.py` get many more people, parked cars and moving cars.

1. Outside Unreal: `plan_people.py <name> --busy`, then `plan_busy.py <name>`, then `traffic.py <name>` and `traffic_check.py` as in step 2.
2. In Unreal, once: `shared_values.py`, `mover_blueprint.py` and `traffic_blueprint.py` with `edit.ps1`.
3. `edit.ps1 -Area <name> -List placed_<name> -Only props -Scripts "city\crowd_place.py" -Part "0,5"`, then `"1,5"` up to `"4,5"`. Do the same with `traffic_place.py`. Small shares keep memory use down.
4. `edit.ps1 -Area <name> -List busy_<name> -Only props -Scripts "city\city_level.py"` puts in the parked cars.

5. Cafe tables: `plan_tables.py <name>` outside Unreal, then `edit.ps1 -Area <name> -List tables_<name> -Only dress -Scripts "city\dress_import.py,city\city_level.py,city\sit_place.py"`. Run it again after `dress.py`.
6. Buses: `make_bus.py` outside Unreal, then `bus_import.py` with `edit.ps1`, before `traffic_place.py`. `BUS` in `traffic.py` names the avenues that have them.
7. Counting people who walk through each other: `watch_crowd.py <busy.json> <x> <y> <seconds> --steer` on paper, and the launch flag `-count` in the game.
8. Cyclists: `make_bike.py` outside Unreal, then `bike_import.py` and `traffic_blueprint.py` with `edit.ps1`, after `bus_import.py` and before `traffic_place.py`. `BIKES` in `traffic.py` names the avenues that have them, `RIDERS` the side streets. With `-Only riders`, `traffic_place.py` changes only the side streets' cyclists.

9. Shop visitors: `plan_visits.py <name>` outside Unreal, then `crowd_place.py` with `-Only visits`. The same plan chooses where the drivable cars stand.

To test a smaller crowd, start the packaged game with `-crowd=50` (percent).

### 6. Detailed cars

The better cars are light copies of Epic's free "City Sample Vehicles". They are not in this repository, and Epic's licence does not allow them to be. Add that item to the project yourself from [Fab](https://www.fab.com/) first.

1. `sample_cars.py` builds the light copies, one vehicle at a time. It needs about 6 GB of free memory.
   Then run `car_boxes.py`, which gives them something to bump into.
2. `use_cars.py` outside Unreal makes the parked cars use them (`--back` undoes it). Then run `city_level.py` with `-Only props`, `traffic_place.py` in twelve shares, and `drive_car.py`.

### 7. The fall of the city

1. Outside Unreal: `make_collapse.py`, `make_sounds.py`, `draw_notes.ps1`, `plan_collapse.py <name>`.
2. In Unreal, in this order: `shared_values.py`, `collapse_import.py`, `city_sound.py`, `collapse_blueprint.py`, `power.py`, `city_materials.py`, `quiet_stone.py`, `dress_import.py`, `drive_car.py`, `walker_blueprint.py`, `collapse_place.py`.

### 8. Rooms you can walk into

So far a pizza place, a pharmacy, a grocery and an apartment lobby with stairs, all on St Marks Place.

1. Outside Unreal: `draw_goods.ps1` (labels and price tags from `goods.txt`), `make_rooms.py east_village` and `draw_rooms.ps1`.
2. In Unreal: `rooms_import.py`, then `city_level.py` with `-Only all` for the square `0_0`, then `rooms_place.py`, then `collapse_place.py` again.

`keys.ps1` starts the packaged game and presses real keys, to test doors, stairs and traffic. It stops if someone is using the PC.

### 9. Landmarks and the skyline

Twelve towers, three bridges and the Statue of Liberty have their own models at their true places and sizes. About 1,880 other buildings over 60 m stand around them as light shapes that are always loaded. About 26,600 lower buildings and the ground fill the space between, also always loaded.

1. Outside Unreal, in this order: `fetch_towers.py`, `fetch_bridges.py`, `make_landmarks.py`, `make_bridges.py`, `make_skyline.py`, then `fetch_lowrise.py` and `make_farcity.py` (all lower buildings of Manhattan and the ground under them, for views from roofs). `view_obj.ps1 -Name chrysler -Views '35,5,1'` draws a model without starting Unreal.
2. `clear_lots.py --save` takes the generated building off each landmark's plot in areas that are already planned, and lists the squares to place again in `Saved/landmark_<name>.txt`. New plans leave those plots free.
3. In Unreal: `landmarks_import.py`, then `landmarks_place.py` with the city map open.

### 10. A game you can run

`Tools\city\package.ps1` makes a packaged build in `Saved/StagedBuilds`. `perf.ps1 -Map EastVillage -Packaged` measures it. `promote.ps1` then makes it the one the shortcut opens. Judge speed on that build: the raw project pauses while it loads blocks.

## Source assets

`SourceAssets` is left out except for `dimensions.json`. In PowerShell, from the project folder:

```powershell
.\Tools\download_assets.ps1 -Kind texture -Names "asphalt_02,brown_brick_02,concrete_floor_02,concrete_pavement,grey_plaster_02,leafy_grass,painted_brick,red_brick_03,red_bricks_04,red_sandstone_wall,rusty_metal_shutter,rusty_painted_metal,yellow_brick"
```

```powershell
.\Tools\download_assets.ps1 -Kind model -Names "cardboard_box_01,covered_car,fire_hydrant,island_tree_02,jacaranda_tree,metal_trash_can,modular_fire_escape,rollershutter_door,street_lamp_01,trashbag,tree_small_02,utility_box_01"
```

For the first block only, `Tools/prepare_block.py` turns the map data into `block.json`, and `Tools/generate_meshes.py` turns that into meshes.

## Credits

- Map data © OpenStreetMap contributors, available under the [Open Database License (ODbL) 1.0](https://www.openstreetmap.org/copyright). This credit must also appear in the game. `SourceData/osm_stmarks.json` is an extract of that data, and `SourceData/block.json` is partly derived from it.
- Building footprints and heights, PLUTO lots, curbs, ground levels and the 2015 Street Tree Census: [NYC Open Data](https://opendata.cityofnewyork.us/).
- People, dogs and movement clips: [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), copyright (c) 2020 Microsoft, MIT licence. The full licence text is in [CREDITS.md](CREDITS.md).
- Cars: [Mint free 3D models](https://mint.gg/free-3d-models), CC0, and Epic's "City Sample Vehicles" in the packaged game only.
- Sounds, tents, barricades and hand-lettered signs are made by scripts in `Tools/city`.
- Models and surfaces listed above: [Poly Haven](https://polyhaven.com/), [CC0](https://polyhaven.com/license).

People, dogs and cars are downloaded by the scripts and are not stored here. Dataset numbers and a link to each Poly Haven item are in [CREDITS.md](CREDITS.md).
