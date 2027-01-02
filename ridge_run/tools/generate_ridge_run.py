#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Builds the Ridge Run sample from a fresh Gamut 3D template project.

    gamut new /tmp/ridge_template --template 3d
    gamut check /tmp/ridge_template
    python3 samples/ridge_run/tools/generate_ridge_run.py /tmp/ridge_template samples/ridge_run [path/to/gamut]

Copies the template's art (the Mannequin M starter character and its locomotion controller, the
grass and rock textures, the sky, the impact sound, the HUD script and strings) with their .meta
files so asset UUIDs stay stable. Reuses the template's camera, sun, environment, player, HUD and
brazier fire, makes the highland terrain with `gamut terrain` from tools/terrain_ops.json, and
writes the beacons, scenes/main.vscene, scenes/autoplay.vscene and gamut.project. The
hand-written scripts in assets/scripts (other than the template's hud.luau) are left alone.
UUIDs are derived from names (uuid5), so regenerating gives identical files.
"""
import copy
import json
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

NS = uuid.UUID("6a0d3f9e-51b7-4c4e-8f43-2b9d7e0c5a21")
TERRAIN_PATH = "terrain/highlands.vterrain"
TERRAIN_SIZE = (160, 40, 160)
# The beacons' (x, z); tools/terrain_ops.json raises a hill under each one, and
# assets/scripts/ridge.luau lists them in the same order.
BEACONS = [(30, -22), (-36, -40), (-52, 24), (12, 52), (56, 34)]
BOULDERS_PATH = "world/boulders.vpcg"
CAIRNS_PATH = "world/cairns.vpcg"
CAIRN_PREFAB = "prefabs/cairn.vprefab"
# The hikers' trail: from the start on the valley floor past every beacon in turn. A Spline
# entity named "Trail" (ADR-2505) that both graphs read.
TRAIL = [(0, 0)] + [(30, -22), (-36, -40), (-52, 24), (12, 52), (56, 34)]
# Boulders keep this far (m, across the ground) from the trail; cairns line it every
# CAIRN_SPACING m on both sides, CAIRN_OFFSET m out, and none within CAIRN_CLEARANCE of a beacon.
TRAIL_CLEARANCE = 3
CAIRN_SPACING = 12
CAIRN_OFFSET = 1.8
CAIRN_CLEARANCE = 5
# Boulders keep this far (m, across the ground) from every beacon.
BOULDER_CLEARANCE = 6
# CC0 starter textures the 3D template writes (engine/project/src/starter_materials.cpp).
GRASS_COLOR = "89bf7840-f653-4a02-8a4b-5d25f024f8ad"
GRASS_NORMAL = "85c17507-08f7-4d5c-95db-8b077e147c6f"
ROCK_COLOR = "f8c194c6-3aa4-465d-a97a-63cb67181eed"
ROCK_NORMAL = "86df8765-b674-45ea-9073-8ee93a3cd2df"
COPY = ["models/characters", "anim", "audio", "localization", "textures/sky",
        "textures/starter/grass_color.jpg", "textures/starter/grass_normal.jpg",
        "textures/starter/rock_color.jpg", "textures/starter/rock_normal.jpg", "scripts/hud.luau"]


def uid(name):
    return str(uuid.uuid5(NS, name))


def transform(pos=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0, 1)):
    return {"position": list(pos), "rotation": list(rot), "scale": list(scale)}


def copy_asset(src, dst, rel):
    s, d = src / "assets" / rel, dst / "assets" / rel
    d.parent.mkdir(parents=True, exist_ok=True)
    if s.is_dir():
        shutil.copytree(s, d, dirs_exist_ok=True)
    else:
        shutil.copy2(s, d)
        shutil.copy2(s.with_name(s.name + ".meta"), d.with_name(d.name + ".meta"))


def descendants(entities, root_uuid):
    keep, frontier = [], {root_uuid}
    while frontier:
        nxt = set()
        for e in entities:
            if e.get("parent") in frontier:
                keep.append(e)
                nxt.add(e["uuid"])
        frontier = nxt
    return keep


def ui_text(template, name, parent, text, anchor, pivot, pos, size, font, visible=True, bold=True):
    e = copy.deepcopy(template)
    e["uuid"], e["name"], e["parent"] = uid(name), name, parent
    c = e["components"]
    c["UiRect"].update({"anchor_min": anchor, "anchor_max": anchor, "pivot": pivot, "position": pos, "size": size,
                        "visible": visible})
    c["UiText"].update({"text": text, "font_size": font, "bold": bold})
    return e


MM_CLIPS = "Idle,Idle_Shift,Walk,Walk_Start,Walk_Stop,Run,Run_Start,Run_Stop,Sprint"


def net_identity(player_template=False, replicate_transform=False):
    # Beacons and the rules entity replicate network variables only: every machine places
    # beacons on the terrain itself, so their transforms need not travel.
    return {"player_template": player_template, "replicate_transform": replicate_transform,
            "relevancy_radius": 0, "priority": 1}


def boulders_graph():
    """A procedural graph (ADR-2501) that strews boulders over the hill flanks: an even Poisson
    disc spread over the terrain, dropped onto it, kept where the ground slopes 14..40 degrees,
    cleared around the beacons, turned and scaled at random. Each boulder records the slope it
    stands on (ADR-2510) and the rock paint under it (ADR-2705), which tests/ridge.test.luau reads
    back with procgen.point; boulders on bare rock are drawn larger."""
    nodes, links = [], []

    def node(kind, inputs, x, y):
        nodes.append({"id": len(nodes) + 1, "type": kind, "position": [x, y], "inputs": inputs})
        return len(nodes)

    def link(a, pa, b, pb):
        links.append({"from": [a, pa], "to": [b, pb]})

    spread = node("pcg.poisson", {"size": [150, 0, 150], "radius": 7, "max_points": 2000}, 0, 0)
    ground = node("pcg.project", {"offset": -0.15}, 220, 0)
    flanks = node("pcg.filter_slope", {"min_degrees": 14, "max_degrees": 40}, 440, 0)
    clear = node("pcg.difference", {"radius": BOULDER_CLEARANCE}, 660, 0)
    # Off the trail (across the ground, ADR-2505): the path stays walkable.
    path = node("pcg.spline_distance", {"spline": "Trail", "min": 0, "max": TRAIL_CLEARANCE}, 770, 120)
    turn = node("pcg.transform", {"scale_min": 0.6, "scale_max": 1.7, "align_to_normal": True}, 880, 0)
    slope = node("pcg.set_attribute", {"name": "slope", "source": "slope"}, 1100, 0)
    # How much rock paint (terrain layer 1) is under each boulder (ADR-2705): bigger boulders
    # where the ground is bare rock.
    rock = node("pcg.set_attribute", {"name": "rock", "source": "layer", "layer": 1}, 1320, 0)
    size = node("pcg.use_attribute", {"name": "rock", "target": "scale", "in_min": 0, "in_max": 1,
                                      "out_min": 0.7, "out_max": 1.4}, 1540, 0)
    out = node("pcg.output", {}, 1760, 0)
    link(spread, "points", ground, "points")
    link(ground, "points", flanks, "points")
    link(flanks, "inside", clear, "points")
    link(clear, "points", path, "points")
    link(path, "outside", turn, "points")
    link(turn, "points", slope, "points")
    link(slope, "points", rock, "points")
    link(rock, "points", size, "points")
    link(size, "points", out, "points")
    # One point on each beacon, on the hilltop, is what Difference clears around (straight-line
    # distance, so the beacon points go onto the hilltops too).
    tops = beacon_points(node, link, 240)
    link(tops, "points", clear, "exclude")
    return {"format": "gamut.graph", "version": 1, "domain": "procedural", "nodes": nodes, "links": links}


def beacon_points(node, link, y):
    """One point on each beacon, merged and dropped onto the hilltops; returns the last node."""
    beacons = None
    for i, (x, z) in enumerate(BEACONS):
        p = node("pcg.grid", {"origin": [x, 0, z], "count_x": 1, "count_z": 1}, 220 * i, y)
        if beacons is None:
            beacons = p
        else:
            m = node("pcg.merge", {}, 220 * i, y + 160)
            link(beacons, "points", m, "a")
            link(p, "points", m, "b")
            beacons = m
    tops = node("pcg.project", {}, 220 * len(BEACONS), y + 160)
    link(beacons, "points", tops, "points")
    return tops


def cairns_graph():
    """A procedural graph that lines the Trail spline with cairn prefabs (ADR-2505): a pair every
    CAIRN_SPACING m, one either side, dropped onto the ground, turned at random and kept clear of
    the beacons. Each cairn is an instance of prefabs/cairn.vprefab."""
    nodes, links = [], []

    def node(kind, inputs, x, y):
        nodes.append({"id": len(nodes) + 1, "type": kind, "position": [x, y], "inputs": inputs})
        return len(nodes)

    def link(a, pa, b, pb):
        links.append({"from": [a, pa], "to": [b, pb]})

    along = node("pcg.spline_sample", {"spline": "Trail", "spacing": CAIRN_SPACING, "offset": CAIRN_OFFSET,
                                       "both_sides": True}, 0, 0)
    ground = node("pcg.project", {"offset": -0.05}, 220, 0)
    clear = node("pcg.difference", {"radius": CAIRN_CLEARANCE, "across_ground": True}, 440, 0)
    turn = node("pcg.transform", {"yaw_min": 0, "yaw_max": 360, "scale_min": 0.8, "scale_max": 1.2}, 660, 0)
    stone = node("pcg.asset", {"asset": CAIRN_PREFAB}, 880, 0)
    out = node("pcg.output", {}, 1100, 0)
    link(along, "points", ground, "points")
    link(ground, "points", clear, "points")
    link(clear, "points", turn, "points")
    link(turn, "points", stone, "points")
    link(stone, "points", out, "points")
    link(beacon_points(node, link, 240), "points", clear, "exclude")
    return {"format": "gamut.graph", "version": 1, "domain": "procedural", "nodes": nodes, "links": links}


def cairn_prefab():
    """Three flattened grey stones stacked on a static collider; the root carries no mesh so the
    graph's scale and yaw apply to the whole stack."""
    root = uid("Cairn")
    stones = [("Base", 0.18, (0.9, 0.36, 0.8)), ("Middle", 0.48, (0.62, 0.3, 0.58)), ("Top", 0.72, (0.36, 0.24, 0.34))]
    ents = [{"uuid": root, "name": "Cairn", "components": {
        "Collider": {"shape": "box", "size": [0.9, 0.9, 0.9], "offset": [0, 0.45, 0]},
        "Transform": transform()}}]
    for name, y, scale in stones:
        ents.append({"uuid": uid("Cairn " + name), "name": name, "parent": root, "components": {
            "MeshRenderer": {"primitive": "sphere", "base_color": [0.46, 0.45, 0.42, 1], "metallic": 0,
                             "roughness": 0.9, "cast_shadows": True, "visible": True},
            "Transform": transform((0, y, 0), scale)}})
    return {"format": "gamut.prefab", "version": 1, "name": "Cairn", "entities": ents}


def trail_entities():
    """The Trail spline and the Cairns graph that lines it, under the Highlands terrain."""
    return [
        {"uuid": uid("Trail"), "name": "Trail", "parent": uid("Highlands"), "components": {
            "Spline": {"points": [[x, 0, z] for x, z in TRAIL], "closed": False, "type": "linear", "up": [0, 1, 0]},
            "Transform": transform()}},
        {"uuid": uid("Cairns"), "name": "Cairns", "parent": uid("Highlands"), "components": {
            "ProceduralGraph": {"graph": CAIRNS_PATH, "seed": 0, "default_primitive": "sphere", "project": True},
            "Transform": transform()}},
    ]


def write_trail_assets(dst):
    (dst / "assets" / CAIRNS_PATH).write_text(json.dumps(cairns_graph(), indent=2) + "\n")
    prefab = dst / "assets" / CAIRN_PREFAB
    prefab.parent.mkdir(parents=True, exist_ok=True)
    prefab.write_text(json.dumps(cairn_prefab(), indent=2) + "\n")
    prefab.with_name(prefab.name + ".meta").write_text(json.dumps(
        {"gamut_meta": 1, "uuid": uid("cairn.vprefab"), "importer": ""}, indent=2) + "\n")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    gamut = sys.argv[3] if len(sys.argv) > 3 else "gamut"
    dst.mkdir(parents=True, exist_ok=True)
    project = json.loads((src / "gamut.project").read_text())
    project["name"] = "Ridge Run"
    project.pop("template", None)
    project["script_api"] = "1.8"  # hiker.luau reads entity:motion_matching() (ADR-1360)
    (dst / "gamut.project").write_text(json.dumps(project, indent=2) + "\n")
    for rel in COPY:
        copy_asset(src, dst, rel)
    scene = json.loads((src / "scenes/main.vscene").read_text())
    ents = scene["entities"]
    by_name = {e["name"]: e for e in ents if not e.get("parent")}

    # The terrain asset, from the recipe next to this script, with a stable id.
    ops = Path(__file__).with_name("terrain_ops.json")
    subprocess.run([gamut, "terrain", str(dst), "--out", "assets/" + TERRAIN_PATH, "--resolution", "129",
                    "--size", ",".join(str(v) for v in TERRAIN_SIZE), "--seed", "11", "--frequency", "2.5",
                    "--base", "0.08", "--amplitude", "0.22", "--ops", str(ops)], check=True)
    terrain_id = uid("terrain")
    (dst / "assets" / (TERRAIN_PATH + ".meta")).write_text(json.dumps(
        {"gamut_meta": 1, "uuid": terrain_id, "importer": "", "settings": {}}, indent=2) + "\n")

    out = []
    for keep in ["Main Camera", "Sun", "Environment"]:
        out.append(copy.deepcopy(by_name[keep]))
    cam = out[0]
    cam["components"]["Script"] = {"script": "scripts/hill_camera.luau", "enabled": True, "properties": {}}
    cam["components"]["Transform"]["position"] = [0, 14, 16]
    sun = out[1]["components"]["Light"]
    sun["intensity"] = 4.5
    env = out[2]["components"]["Environment"]
    env.update({"fog": "exponential_squared", "fog_density": 0.006, "shadow_distance": 60})

    out.append({"uuid": uid("Highlands"), "name": "Highlands", "components": {
        "Terrain": {"data": terrain_id, "size": list(TERRAIN_SIZE),
                    "layer0_texture": GRASS_COLOR, "layer0_normal": GRASS_NORMAL, "layer0_tint": [0.85, 0.95, 0.8, 1],
                    "layer0_tiling": 48, "layer0_hex": True,
                    "layer1_texture": ROCK_COLOR, "layer1_normal": ROCK_NORMAL, "layer1_tint": [1, 1, 1, 1],
                    "layer1_tiling": 32, "layer1_projection": True},
        "Transform": transform()}})
    out.append({"uuid": uid("Tree Foliage"), "name": "Tree Foliage", "parent": uid("Highlands"), "components": {
        "Foliage": {"layer": 0, "min_weight": 0.5, "density": 0.012, "min_scale": 0.7, "max_scale": 1.15, "max_slope": 28,
                    "offset": -0.1, "draw_distance": 300, "fade_distance": 40, "impostor_distance": 60,
                    "max_instances": 4000, "min_distance": 0.5, "seed": 5},
        "Tree": {"kind": "branched", "single_mesh": True},
        "Transform": transform()}})

    (dst / "assets" / BOULDERS_PATH).parent.mkdir(parents=True, exist_ok=True)
    (dst / "assets" / BOULDERS_PATH).write_text(json.dumps(boulders_graph(), indent=2) + "\n")
    out.append({"uuid": uid("Boulders"), "name": "Boulders", "parent": uid("Highlands"), "components": {
        "ProceduralGraph": {"graph": BOULDERS_PATH, "seed": 0, "default_primitive": "sphere", "project": True},
        "Transform": transform()}})
    write_trail_assets(dst)
    out.extend(trail_entities())

    fire = by_name["Fire"]
    for i, (x, z) in enumerate(BEACONS, 1):
        b = f"Beacon {i}"
        out.append({"uuid": uid(b), "name": b, "components": {
            "MeshRenderer": {"primitive": "cylinder", "base_color": [0.2, 0.18, 0.16, 1], "metallic": 1, "roughness": 0.5,
                             "cast_shadows": True, "visible": True},
            "NetworkIdentity": net_identity(),
            "Transform": transform((x, 0, z), (0.9, 1.2, 0.9))}})
        flame = copy.deepcopy(fire)
        flame.update({"uuid": uid(b + " Flame"), "name": "Flame", "parent": uid(b)})
        flame["components"]["ParticleEmitter"]["emitting"] = False
        flame["components"]["Transform"] = transform((0, 0.7, 0), (1.1, 0.9, 1.1))
        out.append(flame)
        out.append({"uuid": uid(b + " Glow"), "name": "Glow", "parent": uid(b), "components": {
            "Light": {"type": "point", "color": [1, 0.62, 0.3, 1], "intensity": 0, "range": 14, "shadows": False},
            "Transform": transform((0, 1.6, 0))}})

    player = copy.deepcopy(by_name["Player"])
    player["components"]["Script"] = {"script": "scripts/hiker.luau", "enabled": True, "properties": {}}
    # Just above the flattened valley floor (0.235 of the 40 m height range); the hiker script
    # drops onto terrain.height at start. A player template, so a server spawns one per client.
    player["components"]["Transform"]["position"] = [0, 9.6, 0]
    player["components"]["NetworkIdentity"] = net_identity(player_template=True, replicate_transform=True)
    out.append(player)
    body = copy.deepcopy(descendants(ents, player["uuid"]))
    for e in body:
        if e["name"] == "Robot":
            # Motion matching picks the locomotion frames on the ground (ADR-1360); the hiker
            # script hands the body back to its animation controller for jumps and falls.
            e["components"]["MotionMatching"] = {
                "enabled": True, "clips": MM_CLIPS, "follow_movement": True, "face_movement": True,
                "search_interval": 0.1, "transition": 0.25, "trajectory_halflife": 0.2,
                "pose_weight": 1.0, "trajectory_weight": 1.5, "switch_cost": 0.05, "speed_warp": True}
    out.extend(body)

    out.append({"uuid": uid("Ridge"), "name": "Ridge", "components": {
        "Script": {"script": "scripts/ridge.luau", "enabled": True, "properties": {}},
        "NetworkIdentity": net_identity(), "Transform": transform()}})

    hud = copy.deepcopy(by_name["HUD"])
    hud["components"]["Script"]["properties"] = {}
    out.append(hud)
    hud_children = copy.deepcopy(descendants(ents, hud["uuid"]))
    for e in hud_children:
        if e["name"] == "Controls Text":
            e["components"]["UiText"]["text"] = ("WASD, arrows or left stick   walk\nShift or left stick   sprint\n"
                                                 "Space or A button   jump\nWalk up to a beacon to light it\n"
                                                 "F5 / F9 or LB / RB   quick save / load\nH or View button   show / hide this panel")
    out.extend(hud_children)
    toast = next(e for e in hud_children if e["name"] == "Save Status")
    out.append(ui_text(toast, "Status Text", hud["uuid"], "Beacons 0 / 5", [0, 0], [0, 0], [24, 24], [520, 52], 24))
    out.append(ui_text(toast, "Banner", hud["uuid"], "Ridge Run", [0.5, 1], [0.5, 1], [0, -110], [620, 80], 34))

    for e in out:
        e["components"].pop("PrefabInstance", None)
    main_scene = {"format": scene["format"], "version": scene["version"], "name": "Ridge Run", "entities": out}
    (dst / "scenes").mkdir(parents=True, exist_ok=True)
    (dst / "scenes/main.vscene").write_text(json.dumps(main_scene, indent=2) + "\n")
    auto = copy.deepcopy(main_scene)
    auto["name"] = "Ridge Run (autoplay)"
    for e in auto["entities"]:
        if e["name"] == "Player":
            e["components"]["Script"]["properties"] = {"autopilot": True}
    (dst / "scenes/autoplay.vscene").write_text(json.dumps(auto, indent=2) + "\n")



if __name__ == "__main__":
    main()
