#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Builds the Rush Hour demo from a fresh Gamut 3D template project.

    gamut new /tmp/rush_template --template 3d
    python3 rush_hour/tools/generate_rush_hour.py /tmp/rush_template rush_hour

Copies the template's HUD script and strings with their .meta files so asset UUIDs stay stable,
reuses its camera, sun, environment and HUD, and writes the city (a TrafficNetwork grid with its
car model, the taxi body, the roadworks, the blocks of buildings), scenes/main.vscene,
scenes/autoplay.vscene and gamut.project. The hand-written scripts in assets/scripts (other than
the template's hud.luau) are left alone. UUIDs are derived from names (uuid5), so regenerating
gives identical files.
"""
import copy
import json
import shutil
import sys
import uuid
from pathlib import Path

NS = uuid.UUID("3f6c2a18-9d0e-4b7a-a5c1-7e2b8d4f9a60")
# The grid: COLUMNS x ROWS junctions BLOCK metres apart, centred on the origin; dispatch.luau's
# fares are on these roads.
COLUMNS, ROWS, BLOCK = 5, 5, 40.0
COPY = ["localization", "scripts/hud.luau"]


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


def box(name, pos, scale, color, parent=None, roughness=0.8, metallic=0.0, shadows=True):
    e = {"uuid": uid(name), "name": name, "components": {
        "MeshRenderer": {"primitive": "cube", "base_color": list(color), "metallic": metallic, "roughness": roughness,
                         "cast_shadows": shadows, "visible": True},
        "Transform": transform(pos, scale)}}
    if parent:
        e["parent"] = parent
    return e


def buildings():
    """Four to six buildings on every block between the roads, heights from a fixed hash."""
    out = []
    half_w = (COLUMNS - 1) * BLOCK / 2
    half_h = (ROWS - 1) * BLOCK / 2
    palette = [(0.55, 0.57, 0.6, 1), (0.62, 0.55, 0.48, 1), (0.42, 0.46, 0.52, 1), (0.7, 0.68, 0.62, 1)]
    k = 0
    for i in range(COLUMNS - 1):
        for j in range(ROWS - 1):
            cx = -half_w + (i + 0.5) * BLOCK
            cz = -half_h + (j + 0.5) * BLOCK
            # Roads are 7 m each side of their centre line (two lanes each way).
            room = BLOCK / 2 - 8
            for dx, dz in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
                k += 1
                h = 8 + (k * 37) % 29
                size = room - (k * 13) % 3
                out.append(box(f"Building {k}", (cx + dx * room / 2, h / 2, cz + dz * room / 2), (size, h, size),
                               palette[k % len(palette)]))
    return out


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    project = json.loads((src / "gamut.project").read_text())
    project["name"] = "Rush Hour"
    project.pop("template", None)
    project["script_api"] = "1.9"  # traffic.spawn and traffic.set_signal_timing
    (dst / "gamut.project").write_text(json.dumps(project, indent=2) + "\n")
    for rel in COPY:
        copy_asset(src, dst, rel)
    for name in ["dispatch.luau", "taxi_camera.luau"]:
        (dst / "assets/scripts" / (name + ".meta")).write_text(json.dumps(
            {"gamut_meta": 1, "uuid": uid("scripts/" + name), "importer": "", "settings": {}}, indent=2) + "\n")
    scene = json.loads((src / "scenes/main.vscene").read_text())
    ents = scene["entities"]
    by_name = {e["name"]: e for e in ents if not e.get("parent")}

    out = []
    for keep in ["Main Camera", "Sun", "Environment"]:
        out.append(copy.deepcopy(by_name[keep]))
    cam = out[0]["components"]
    cam["Script"] = {"script": "scripts/taxi_camera.luau", "enabled": True, "properties": {}}
    cam["Camera"]["far"] = 900
    cam["Transform"]["position"] = [120, 180, 180]
    out[1]["components"]["Light"]["intensity"] = 4.0
    out[2]["components"]["Environment"]["shadow_distance"] = 120

    extent = max(COLUMNS, ROWS) * BLOCK + 60
    out.append(box("Ground", (0, -0.05, 0), (extent, 0.1, extent), (0.18, 0.19, 0.2, 1), roughness=0.95, shadows=False))

    city = {"uuid": uid("City"), "name": "City", "components": {
        "TrafficNetwork": {"network": "", "columns": COLUMNS, "rows": ROWS, "block": BLOCK, "lanes": 2,
                           "speed_limit": 13.9, "vehicles": 30, "seed": 1, "left_hand": False, "green": 12,
                           "turn_lanes": True, "protected_turns": False, "turn_green": 6, "permissive_turns": True,
                           "actuated": True, "brake_for_bodies": False},
        "Transform": transform()}}
    out.append(city)
    # The first child is the car every spawned agent copies (hidden by the network).
    out.append(box("Car", (0, 0.75, 0), (1.8, 1.4, 4.4), (0.2, 0.35, 0.75, 1), parent=city["uuid"], roughness=0.4,
                   metallic=0.3))
    # The taxi's body: dispatch.luau spawns the taxi with a copy of it. Kept below the ground.
    out.append(box("Taxi Body", (0, -20, 0), (1.9, 1.5, 4.6), (0.95, 0.75, 0.1, 1), roughness=0.35, metallic=0.2))
    # Roadworks in the kerb lane of the northbound avenue at x = 0: traffic brakes for it and
    # changes lanes around it.
    out.append({"uuid": uid("Roadworks"), "name": "Roadworks", "components": {
        "MeshRenderer": {"primitive": "cube", "base_color": [1, 0.45, 0.05, 1], "metallic": 0, "roughness": 0.6,
                         "cast_shadows": True, "visible": True},
        "TrafficObstacle": {"radius": 1.5, "enabled": True},
        "Transform": transform((5.25, 0.6, -60), (2.5, 1.2, 6))}})
    out.append({"uuid": uid("Fare Marker"), "name": "Fare Marker", "components": {
        "MeshRenderer": {"primitive": "cylinder", "base_color": [0.2, 1, 0.4, 1], "metallic": 0, "roughness": 0.4,
                         "cast_shadows": False, "visible": True},
        "Transform": transform((0, -20, 0), (1.2, 6, 1.2))}})
    out.extend(buildings())
    out.append({"uuid": uid("Dispatch"), "name": "Dispatch", "components": {
        "Script": {"script": "scripts/dispatch.luau", "enabled": True, "properties": {}},
        "Transform": transform()}})

    hud = copy.deepcopy(by_name["HUD"])
    out.append(hud)
    hud_children = copy.deepcopy(descendants(ents, hud["uuid"]))
    for e in hud_children:
        if e["name"] == "Controls Text":
            e["components"]["UiText"]["text"] = ("Right mouse or right stick   turn the camera\n"
                                                 "Space   20 more cars\nG   short or long greens\n"
                                                 "F5 / F9   quick save / load\nH   show / hide this panel")
    out.extend(hud_children)
    toast = next(e for e in hud_children if e["name"] == "Save Status")
    out.append(ui_text(toast, "Status Text", hud["uuid"], "Fares 0 / 5", [0, 0], [0, 0], [24, 24], [900, 64], 22))
    out.append(ui_text(toast, "Banner", hud["uuid"], "Rush Hour", [0.5, 1], [0.5, 1], [0, -110], [760, 80], 32))

    for e in out:
        e["components"].pop("PrefabInstance", None)
    main_scene = {"format": scene["format"], "version": scene["version"], "name": "Rush Hour", "entities": out}
    (dst / "scenes").mkdir(parents=True, exist_ok=True)
    (dst / "scenes/main.vscene").write_text(json.dumps(main_scene, indent=2) + "\n")
    auto = copy.deepcopy(main_scene)
    auto["name"] = "Rush Hour (autoplay)"
    for e in auto["entities"]:
        if e["name"] == "Dispatch":
            e["components"]["Script"]["properties"] = {"autoplay": True}
    (dst / "scenes/autoplay.vscene").write_text(json.dumps(auto, indent=2) + "\n")


if __name__ == "__main__":
    main()
