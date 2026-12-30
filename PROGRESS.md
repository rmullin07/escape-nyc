# City build progress

Read this first when resuming.

## Areas

| Area | Planned | In Unreal | Checked | Measured in the running game |
| --- | --- | --- | --- | --- |
| St Marks block (first version, `/Game/Maps/StMarksPlace`) | yes | yes | yes | 14.2 to 14.5 ms average, still camera |
| East 7th to 9th St, 1st to 3rd Ave (`/Game/Maps/EastVillage`, 24 cells) | yes | yes | one view only | not yet |
| Rest of the East Village (185 cells in all) | yes | no | no | no |

Next: check the 24 cells from several streets, then measure at driving speed (average and slowest 1% frame rate, memory, video memory, hitches, disk per block). Continue only if it stays above about 45 fps.

## How to build an area

Python is Unreal's own, run with `-I`.

1. `Tools/city/fetch_area.py <name> <south> <west> <north> <east>` downloads the map data.
2. `Tools/city/plan_area.py <name>` chooses parts for every building.
3. `Tools/city/plan_props.py <name>` adds trees, lamps, parked cars and trash. Run it again after every `plan_area.py`.
4. `Tools/city/make_kit.py` and `Tools/city/make_ground.py <name>` write the meshes.
5. Write `Saved/city.json` with the area, map and cells, open the editor, then run `Tools/city/ue.ps1 -Scripts "city\city_materials.py,city\city_props.py,city\city_import.py,city\city_level.py,city\city_light.py"`.

Steps 2 to 4 take under a minute for the East Village.

## Known problems

- Importing large tree models makes Windows grow its page file on C: by about 11 GB until the editor closes. Import in small batches and restart the editor. `ue.ps1` stops below 13.5 GB free.
- Unreal writes an Android `SecurityToken` into `Config/DefaultEngine.ini` whenever it opens. Do not commit it.
- About 19% of surveyed kerb length does not close into outlines, so some pavement may be missing. Not checked on screen yet.
- Leaves cast no shadow in the running game in the first St Marks map. Cause unknown, not retested.
- Rear walls use about two thirds of all parts. Merge them if instance counts become the limit.
- No distant stand-in meshes (HLOD) yet, so cells vanish beyond the loading range.
- Shop interiors are bare rooms, and shops have no name signs in the new map.
- Building fronts follow rules based on age, height and use. They are not copies of the real fronts.
