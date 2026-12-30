# Escape New York: first browser version

The first playable version, set in all of Manhattan at real scale. It is parked: the game is now being rebuilt in Unreal Engine for realism.

- `game/`: the game itself, plain JavaScript and three.js, with no build step. Serve the folder with any web server and open `index.html`, for example `cd game && python -m http.server 8000`.
- `dl.py`, `build.py`: download the map data and turn it into `game/data/`.

Map data from Overture Maps and OpenStreetMap contributors, under the Open Database License (ODbL).
