# City build progress

Read this first when resuming.

## Areas

| Area | Planned | In Unreal | Checked | Measured in the running game |
| --- | --- | --- | --- | --- |
| St Marks block (first version, `/Game/Maps/StMarksPlace`) | yes | yes | yes | 14.2 to 14.5 ms average, still camera |
| East 7th to 9th St, 1st to 3rd Ave (`/Game/Maps/EastVillage`, 24 cells) | yes | yes | St Marks, both directions | 57 fps average, slowest 1% 21 fps, 3.8 GB memory, 3.7 GB video memory, with people and traffic |
| Whole East Village (185 cells, same map) | yes | yes | St Marks, 2nd Ave at East 6th and 7th St | 2.6 km drive at 30 mph: 55 fps average, slowest 1% 14 fps, 112 pauses over 50 ms while blocks load, 4.4 GB memory, 4.0 GB video memory |

Measured on 2026-12-29 at 1920 x 1080 with `Tools/city/perf.ps1`: 420 m along St Marks at 30 mph, after the first 5 s of loading.
Without people and cars it was 58 fps with a slowest 1% of 11 fps; turning off collision on small facade parts removed most pauses.
The 24 cells use about 1.2 MB of disk each, plus the shared parts, people and cars.

The same drive in a packaged build (part of it cuts through buildings between two routes): 60.5 fps average, slowest 1% 44 fps, no pause over 50 ms, 2.4 GB memory, 4.0 GB video memory, 13 s to load, 1.73 GB on disk. Judge speed on packaged builds; the raw project loads blocks on the main thread and pauses.

To package: `RunUAT BuildCookRun -project=<uproject> -platform=Win64 -clientconfig=Development -cook -map=/Game/Maps/EastVillage -stage -pak -iostore -installed -nocompile -stagingdirectory=<repo>/Saved/StagedBuilds`, then `perf.ps1 -Packaged`. The project file must not contain the word "Modules", and editor add-ons need a TargetAllowList, or Unreal asks for a C++ compiler.

## Lower East Side (joined to the East Village, same map)

189 blocks from Houston Street to the Manhattan Bridge: 156 new, 33 border blocks redone. Packaged drive across both neighborhoods: 61 fps average, slowest 1% 51 fps, no pause over 50 ms, 2.7 GB memory, 3.9 GB video memory, 1.89 GB on disk (measured before the ground fix below).

How to add an area next to finished ones:
1. `fetch_area.py <name> <south> <west> <north> <east>`, and once more for a strip across each shared edge (the city service leaves out shapes that cross the box).
2. In its `area.json` add `"with": ["finished_area", "strip"]`. It then uses the same frame, and redoes only border blocks that change.
3. `plan_area`, `plan_props`, `plan_streets`, `plan_people`, `make_ground`, then `build_batches.ps1 -Area <name>`.
4. `traffic.py`, `traffic_check.py --drop`, then `fill_area.ps1 -Area <name> -Refill <neighbours>`. Traffic is planned over all joined areas together.
5. `package.ps1`, `plan_drive.py`, `perf.ps1 -Packaged`.

Survey points on bridge decks made false hills; `plan_area.py` now drops points far above the ground level of nearby buildings. Bridge roads are left out until there are bridges.

Lawns: `green.py` turns mapped parks, gardens and grass into grass with paths, courts and buildings cut out; `plan_props.py` adds park trees. `fill_area.ps1 -Only ground` imports changed ground meshes.

## Greenwich Village and SoHo (joined on, same map)

240 blocks: 197 new, 43 border blocks redone. 3,234 people (308 dogs), 1,982 cars over all three areas. Packaged drive: 59.8 fps average, slowest 1% 49 fps, no pause over 50 ms, 2.8 GB memory, 2.07 GB on disk.

List the newest neighbour first in `fill_area.ps1 -Refill`, and list areas oldest first in `area.json` "with".

## Rivers and far banks

`shore.py` holds the real shoreline (`fetch_shore.py`); `make_ground.py` cuts the ground there and adds a seawall and piers. `make_water.py` + `water_place.py` make the rivers, `fetch_banks.py` + `make_banks.py` + `banks_place.py` the backdrop of New Jersey, Brooklyn and Queens (14,686 real footprints, no access). Packaged Village drive with all of it: 59.8 fps, slowest 1% 47 fps, no pauses, 2.9 GB memory.

People are placed in parts of about 50 cells, each in a fresh editor: all at once filled the page file on C:.

## Chelsea (joined on, same map)

192 blocks: 174 new, 18 redone. About 2,100 people (210 dogs); 2,572 cars over all four areas. Packaged drive: 60.9 fps average, slowest 1% 48 fps, no pause over 50 ms, 3.2 GB memory.

## Gramercy and Kips Bay (joined on, same map)

153 blocks: 137 new, 16 redone. About 1,680 people (156 dogs); 3,002 cars over all five areas. Packaged drive: 59.2 fps average, slowest 1% 45 fps, no pause over 50 ms, 3.4 GB memory, 2.32 GB on disk.

Next: western Midtown (planned, not built). Still missing: bridges, shop signs, park benches and fences, driving. Continue only above about 45 fps.

## Street life (asked for on 2026-12-29)

- 203 walkers on loops round finished blocks, 27 with dogs, 60 people standing, 18 people living outside (sitting, or asleep under a blanket). Portray them as residents, with dignity.
- Parked cars along the kerbs, facing the traffic. 123 moving cars that follow street directions and a shared 90 second signal clock. `traffic_check.py` must report "no cars touch".
- Walkers and cars work out where they are from the game clock, so nothing has to be stored when they stream in or out.
- Crosswalks and signals stand where the map says (`plan_streets.py`, `street_kit.py`). Lights follow the clock in `traffic.py`. 131 people walk round two blocks and cross on the walk light. 42 routes turn from an avenue into a street after people have crossed.
- Wheels spin on moving cars (`split_cars.py`, `car_split_import.py`). Front wheels do not steer yet.
- Beyond 250 m (cars) and 110 m (people) an actor updates about once a second, each at its own moment. People have four levels of detail (`people_lods.py`).
- To rebuild a mover Blueprint, close the editor, move its file away and open another map first. Unreal will not replace one that the open map uses.
- Not done: turns from a street into an avenue, people reacting to the player, driving, shopping carts, phones in hands.
- `Male_Adult_17` is left out because the jacket shows a real brand's logo.
## How to build an area

Python is Unreal's own, run with `-I`.

1. `Tools/city/fetch_area.py <name> <south> <west> <north> <east>` downloads the map data.
2. `Tools/city/plan_area.py <name>` chooses parts for every building.
3. `Tools/city/plan_props.py <name>` adds trees, lamps, parked cars and trash. Run it again after every `plan_area.py`.
4. `Tools/city/make_kit.py` and `Tools/city/make_ground.py <name>` write the meshes.
5. Write `Saved/city.json` with the area, map and cells, open the editor, then run `Tools/city/ue.ps1 -Scripts "city\city_materials.py,city\city_props.py,city\city_import.py,city\city_level.py,city\city_light.py"`.

Street life, after step 3: `plan_people.py <name>`, `traffic.py <name>`, `traffic_check.py <name>`. Once per PC: `fetch_people.py` and `car_textures.py`, then in the editor `people_import.py`, `people_props.py`, `people_anim.py`, `dog_walk.py`, `car_import.py`, `mover_blueprint.py`, `traffic_blueprint.py`. For each area: `people_place.py`, `traffic_place.py`.

Steps 2 to 4 take under a minute for the East Village.

## Known problems

- Importing large tree models makes Windows grow its page file on C: by about 11 GB until the editor closes. Import in small batches and restart the editor. The scripts start Unreal only with 11 GB free or more, begin no new step below 9.5 GB, and save and close it at 8 GB.
- Unreal writes an Android `SecurityToken` into `Config/DefaultEngine.ini` whenever it opens. Do not commit it.
- About 19% of surveyed kerb length does not close into outlines, so some pavement may be missing. Not checked on screen yet.
- Values set on the components of a placed Blueprint actor are lost. Use Blueprint variables.
- `city_level.py` must load earlier cells before replacing them, or the map holds two copies.
- Rear walls use about two thirds of all parts. Merge them if instance counts become the limit.
- No distant stand-in meshes (HLOD) yet, so cells vanish beyond the loading range.
- Shop interiors are bare rooms, and shops have no name signs in the new map.
- Building fronts follow rules based on age, height and use. They are not copies of the real fronts.

## Realism pass (St Marks Place and 2nd Avenue first)

No new neighborhoods for now. Compare the same six spots with `spots.ps1 -Name <label> [-Dusk]`, then drive with `perf.ps1 -Packaged` at 2560 x 1080.

| Round | Average on the drive | Slowest 1% | What changed |
| --- | --- | --- | --- |
| 3 | 60.4 fps | 39.8 fps | leaves, skin, shopfront paint |
| 4 | 60.6 fps | 38.8 fps | fuller trees, 492 street lamps at dusk |
| 5 | 60.1 fps | 41.4 fps | drive cut short at 79 s; memory clean-up spread out |
| 6 | 52.3 fps | 21.0 fps | about 4,100 more people, 386 parked cars, four lanes on 2nd Avenue |
| 7 | 57.2 fps | 42.8 fps | blocks start a few people per frame; far people and cars move in larger steps |
| 8 | 57.4 fps | 44.8 fps | people and cars that are out of range wake up less often |
| 9 | 57.7 fps | 47.6 fps | daytime crowd set to 90%; at dusk (80%) 57.3 and 45.9 fps |

Round 4's slowest frames were mainly two pauses (188 and 107 ms) near 66 s; the first is marked GC, Unreal's memory clean-up. Without the pauses over 50 ms, the slowest 1% was 46.8 fps. Memory clean-up now runs every 15 minutes instead of every minute.

Round 6 at half and quarter crowd still dipped to 22.9 and 24.3 fps: the dips came from blocks loading, not from the number of people. Round 7 at dusk: 55.9 fps average, 41.6 fps in the slowest 1%.

Kerbs in the other neighborhoods are probably too empty as well: the simplified kerb lines make the road check reject good parking places. `plan_busy.py` measures from the middle of the road instead; use it for the rollout.

People step around the player and each other (`avoid.py`, see "People" below; the first version only knew the player). Moving cars do not react to the player yet.

Cafe tables (71, with 81 people sitting) and 8 city buses with 7 stops each are in. With them, after far people and cars were made to update less often: 57.4 fps average and 48.1 in the slowest 1% by day, 57.9 and 46.7 at dusk (dusk crowd 70%).

After a jump of several hundred metres the ground can arrive a few seconds late, because blocks now load gently. Not seen at walking speed.

Cars, parked and moving, are now light copies of Epic's "City Sample Vehicles" (`sample_cars.py`; never commit them). 249 people walk between shop doors, and cyclists ride down 2nd Avenue. Four parked cars can be driven (`drive_car.py`).

Not there yet: crowd sizes from pedestrian counts, moving cars that react to the player.

Still weak: repeated window frames, rough stone bases, shop signs partly hidden by lamp posts.

Memory rules learned the hard way: build one vehicle at a time without a window (`-run=pythonscript`), place traffic in twelve shares and the collapse in five. Larger shares make Windows grow the page file on C: by several gigabytes.

## Collapse: from a normal city to a broken one

Built on St Marks Place and 2nd Avenue. `plan_collapse.py` gives every piece its own moment, so a street changes one shutter, one bag and one car at a time. Out of sight of the player where possible: far off or behind.

| Value | Stage | What you see |
| --- | --- | --- |
| 0 | A normal day | |
| .2 | The announcement | queues, notes on doors, suitcases, a jam on the avenue, sirens, a helicopter |
| .4 | Shortages | empty shelves, shutters down, rubbish piling up, fewer people |
| .6 | Blackout | no street lights, signals or signs; a few candles; abandoned cars, road blocks |
| .8 | Looting and fire | broken glass, boards, burnt cars, tents, barrels, smoke over the roofs |
| 1 | The gangs hold the blocks | barricades, lookouts, crew tags. Four crews named by trade: Tollmen, Dockhands, Boilermen, Night Market |

Keys: C next stage, 1 to 6 pick one, V slow fall (about 30 minutes). `-stage=80` or `-fall` on the command line.

The rules behind it:

One number, `Collapse` in `MPC_City`, 0 (normal) to 1 (collapsed), changes the same streets without rebuilding them. Each neighborhood can add its own offset (`Collapse_<area>`), so one can fall before another.

- Everything placed carries a fixed random rank 0 to 1. A thing is there while its rank is inside the band for the current values, so changes are gradual and repeatable.
- People: `Crowd` (0 to 1) sets how many walk. It comes from the time of day and falls with Collapse; people living outside and, later, gangs rise with it.
- Traffic: the share of moving cars falls; some stay as abandoned or burnt cars.
- Lights and power: `Night` times `Power`; windows, shops and lamps drop out by rank, a block at a time.
- Shops: open, shuttered, looted, burnt, picked by rank. Litter, damage and graffiti use the same rank in their materials.
- Smoke, fires and sky: placed switched off, turned on above their own threshold.

Rule for new work: read the shared values, never bake in "normal".

### Packaged versions of 2026-12-31 (2560 x 1080, drive along St Marks Place and 2nd Avenue, after the first 5 s)

| Version | Day | Dusk | Fire stage | Last stage | What changed |
| --- | --- | --- | --- | --- | --- |
| 1 | 54.8 / 40.6 | 53.7 / 39.8 | 56.4 / 45.2 | not measured | detailed cars, shop visitors, six stages |
| 2 | not noted | 53.9 / 42.2 | 55.7 / 44.1 | 57.0 / 44.4 | pieces of the collapse wake up at different moments |
| 3 | 55.8 / 47.7 | 55.6 / 46.0 | 56.6 / 47.8 | 56.8 / 49.0 | unseen routes no longer drawn; new cars and shop fronts in the other five neighborhoods |
| 4 | 56.0 / 47.9 | 55.5 / 45.4 | 56.7 / 48.6 | 57.2 / 48.8 | car stops at walls, trees and cars; calmer stone; thicker smoke |
| 6 | 56.1 / 47.5 | 54.6 / 44.6 | 56.8 / 48.6 | 57.0 / 49.3 | street fronts are solid everywhere |
| 7 | 56.3 / 46.6 | 55.1 / 44.1 | 57.2 / 49.3 | not measured | softer evening in the blackout, darker smoke at night, dusk crowd 65% |
| 8 | 56.6 / 47.0 | 55.6 / 46.3 | 57.2 / 49.1 | not measured | four rooms to walk into, traffic that stops for people, a torch, a wider mix of parked cars |
| 9 | 56.5 / 43.9 | 55.0 / 44.7 | 57.1 / 49.9 | not measured | people who make way, talk, jog and walk as couples; cyclists; labelled goods in the shops |
| 10 | 47.1 / 38.5 | 47.1 / 38.3 | 48.5 / 39.4 | not measured | landmarks, bridges, the skyline and the far city; Midtown up to Grand Central |

Version 10 was measured while a browser was using the graphics card. Under the same conditions version 9 gave 47.5 / 38.2 by day and version 10 gave 47.5 / 38.4. An almost identical build three hours earlier gave 55.4 / 43.4, 54.5 / 44.0 and 56.4 / 47.2. Always compare two builds back to back.

Version 9 by day a second time: 56.0 / 45.6. Without the recording of tick counts, which only tests do (`-dpcvars=csv.RecordTickCounts=0`): 55.3 / 46.9. Two runs of one build differ by up to 2 fps in the slowest 1%.

Average fps / slowest 1%. No pause over 50 ms from version 2 on. Only the St Marks and 2nd Avenue drive was timed: the other neighborhoods were photographed, not measured.

Known: people look average up close; window frames repeat; the collapse exists on St Marks Place and 2nd Avenue only.

Street fronts: the facade pieces have no collision and the shells have no wall behind them. `city_level.py -Only props` therefore adds one unseen box per front. Until version 6 people and cars could go through every shop window. Buildings have no rooms inside yet, so nothing can be entered.

Test with real keys, not only with the camera drive: the drive never touches a wall.

### Rooms (St Marks Place)

A pizza place, a pharmacy, a grocery and an apartment lobby with stairs to a second-floor hallway open straight from the street. Four looks follow the collapse: stocked, thinning, dark, looted.

### Traffic

`give_way.py`: a car within 90 m of the player looks ahead for people and vehicles, brakes, waits, sounds its horn and makes up the lost time. It looks eight times a second until something is in the way.

### Known in the rooms

Driving a car in front of traffic is not tested, and the horn was never listened to.

### People who make way

`avoid.py`: everyone within 34 m of the player looks ahead, eases sideways early, turns the shoulders, slows a little and recovers with a small stagger after a bump. Farther away people only follow their planned routes, which `plan_busy.py` keeps apart. Groups of two to four stand and talk in turns (`talk_blueprint.py`).

### Learned

- Work out a walker's place completely, then move the body once. Moving it three times per frame (place, sidestep, turn) cost 8 ms a frame and dropped the slowest moments to 33 fps.
- A pure Blueprint node is worked out again for every node that asks. Store the place on the route in a variable first (`avoid.keep`).
- When a block streams in, its walkers and cars all thought for the first time in the same frame. Each now waits up to 0.6 s (`avoid.wake`).
- Give a body its animation once. Three quarters of the people who got a clip first and a standing-to-walking blend right after it kept the clip, so they walked on the spot whenever they stopped. Pictures taken a quarter second apart hid it. `getall AnimSingleNodeInstance CurrentAsset` in the running game showed it.
- The unpackaged game (`spots.ps1 -Quick`) can take over 4 GB of C: while loading. Test in the packaged game.
- About 820 people had their pose updated on every frame, near or far. Pacing them by distance (`BP_CityHUD` for those who stand or sit, the movers for the rest) took about 2 ms off the game thread and lifted the slowest moments from 43 to 46-47 fps.
- The white light after a jump to a late stage is old daylight in Lumen's memory. It fades by itself after some seconds. Wait before taking pictures (`spots.ps1 -Wait 2600`).
- `BugItGo` leaves the player a ghost: send `Walk` afterwards or every wall test is void.
- Packaging: many new materials start many shader compilers, and Windows then grows its page file by over 1 GB. `package.ps1` allows two at a time.

### Landmarks (31 December, in the map)

- Empire State, One World Trade Center, Chrysler, Flatiron, Woolworth, 30 Rockefeller Plaza, MetLife, One Vanderbilt, 432 Park Avenue, Central Park Tower, 10 and 30 Hudson Yards; Brooklyn, Manhattan and Williamsburg Bridges; Statue of Liberty. All own models, about 0.6 million triangles together. Skyline 85,000 triangles.
- The city's data lists MetLife and 10 Hudson Yards only by their bases (48 and 45 m). Check a landmark's plot against OpenStreetMap before clearing it: 15 Hudson Yards was taken for its neighbour once.
- The Empire State stood in a hole of the walkable map. New area `midtown_east` (77 new squares) closes it, up to Grand Central and the Chrysler Building, with 1,108 people and its share of the traffic.
- Between the loaded streets and the towers there was nothing, which showed from every roof. `make_farcity.py` fills it: 26,586 low buildings and the ground, 930,000 triangles, always there, a little smaller than the real thing so the detailed city hides them.
- Light from inside needs real strength: a lit room at dusk is 20 to 60 in Unreal's units. The first landmarks had 1 to 3 and stayed dark.
- The city's building record lists some grounds wrong, one tower 76 m too high: it hung in the air. `level()` in `make_skyline.py` puts such buildings on the ground of their neighbours.
