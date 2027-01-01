# Rush Hour (Gamut demo)

One taxi, five fares, a city of traffic lights. The taxi picks each passenger up and drives
them across town while the traffic builds; after the second fare rush hour starts. Keep the
city moving: add cars, switch the lights between short and long greens, and see how the shift
time changes. A headless test drives the whole shift on every build.

Built on Gamut's traffic system (`engine/traffic`). "City" has a `TrafficNetwork` that generates
a 5 x 5 grid of junctions 40 m apart with two lanes each way, turn lanes and actuated two-phase
signals (they give green to the approaches cars are waiting at), and spawns 30 cars from its
first child, "Car". "Dispatch" (`assets/scripts/dispatch.luau`) adds the taxi with
`traffic.spawn(1, {template = ...})`, sends it to each pickup and drop-off by setting its
`TrafficAgent` destination, and waits for `arrived`. The taxi routes by speed limits, expected
red lights and the traffic on each road now, so it drives round jams. "Roadworks" is a
`TrafficObstacle` in one kerb lane: cars queue behind it and change lanes round it. When rush
hour starts, `traffic.spawn(30)` adds cars and `traffic.set_signal_timing(18)` lengthens the
greens.

```sh
gamut run rush_hour                 # play
gamut_editor rush_hour              # open it in Studio (View > Traffic Lanes shows the roads)
gamut simulate rush_hour --scene scenes/autoplay.vscene --frames 33000 --seed 1 --save final.vscene
gamut test rush_hour                # the project's tests
```

| Key | |
|---|---|
| Right mouse or right stick | turn the camera |
| Space | 20 more cars |
| G | short (12 s) or long (18 s) greens |
| F5 / F9 | quick save / load |
| H | show or hide the controls |

`scenes/autoplay.vscene` is the same game with Dispatch's `autoplay` property on (the keys do
nothing). Seed 1 delivers all five fares in about 9 minutes of game time (8:57); headless that takes
about 4 seconds. The `gamut_sample_rush_hour` CTest checks that the final scene shows "Fares
5 / 5" and "All fares delivered", and `tests/*.test.luau` check the taxi, the keys and the
roadworks through `gamut test`.

`tools/generate_rush_hour.py` builds the scenes from a fresh `gamut new --template 3d` project
(camera, sun, sky and HUD), so the layout is reproducible:

```sh
gamut new /tmp/rush_template --template 3d
python3 rush_hour/tools/generate_rush_hour.py /tmp/rush_template rush_hour
```

Needs a Gamut build with headless traffic in `gamut simulate` and `gamut test` and script API
1.9 (ADR-2621).
