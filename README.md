# Gamut demo projects

Demo projects for the [Gamut engine](https://github.com/FenXtD/gamut), kept outside the engine
repository the way Godot keeps its demos in
[godot-demo-projects](https://github.com/godotengine/godot-demo-projects). Each folder is an
ordinary Gamut project. Open it in Gamut Studio, or run it with the `gamut` command-line tool.

| Project | What it shows |
|---|---|
| [arena](arena/) | A third-person fight against five waves of navmesh-driven robots: melee, hand IK, an announcer, quick save and load |
| [dungeon_crawler](dungeon_crawler/) | A top-down maze over three generated floors, with tilemaps, dialogue and accessibility options |
| [platformer](platformer/) | Three 2D platformer levels in grassy ruins, on Box2D physics |
| [ridge_run](ridge_run/) | A hike over generated terrain, along a cairn-lined trail past procedurally placed boulders, to light five beacons, also playable as networked co-op |
| [rush_hour](rush_hour/) | A taxi shift through a city of traffic lights, roadworks and rush hour |
| [monument](monument/) | A sculpture in a lake at sunset: sky, clouds, volumetric light, water and scanned stone |
| [showcase](showcase/) | The Foundry: a robot in a lit sci-fi hangar with reflective floors |

## Running a demo

```bash
gamut run arena                        # play it in a window
gamut_editor arena                     # open it in Gamut Studio
```

Studio's Samples page lists these projects when `GAMUT_SAMPLES_DIR` points at a checkout of this
repository. Opening a sample makes a copy, so the original stays as it is. Release packages
of Gamut include `arena`, `dungeon_crawler`, `platformer` and `ridge_run` in their `samples/`
folder.

## Tests

Every demo has an autoplay scene that plays it to the end headless. These are the end-to-end
tests the engine's releases are checked against:

```bash
cmake -S . -B build -DGAMUT_CLI=/path/to/gamut/build/release/bin/gamut
ctest --test-dir build --output-on-failure
```

A demo should only use features of the Gamut version it targets. Update a demo whenever an
engine change breaks its test.

## Licence

The code and content in this repository are made for Gamut and released under the
[Apache License 2.0](LICENSE). Third-party CC0 materials and models are credited in each
project's README and in the engine's
[third-party licence table](https://github.com/FenXtD/gamut/blob/main/docs/THIRD_PARTY_AND_LICENSES.md).
These projects lived in the engine repository's `samples/` folder until December 2026, and their
earlier history is there.
