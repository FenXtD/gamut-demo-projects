-- Ridge Run rules and terrain (ADR-1354): beacons stand on the ground, lighting one updates the HUD,
-- and checkpoints carry lit beacons.
local T = {}

local function glow_light(beacon: string): {[string]: any}
    local b = assert(scene.find(beacon), beacon .. " exists")
    return assert(assert(b:find_child("Glow"), beacon .. " has a Glow"):get("Light"), beacon .. " glow has a Light")
end
T.scene = "scenes/main.vscene"
T.timeout = 60 * 20

local function status_text()
    local s = scene.find("Status Text")
    return s and s:get("UiText").text or ""
end

function T:test_beacons_stand_on_the_terrain(t)
    t:wait(2)
    for i = 1, 5 do
        local b = scene.find("Beacon " .. i)
        t:expect(b ~= nil, "Beacon " .. i .. " exists")
        if not b then continue end
        local p = b.position
        t:near(p.y, assert(terrain.height(p.x, p.z), "terrain under Beacon " .. i) + 0.4, 0.01, "Beacon " .. i .. " sits on the ground")
        t:expect(p.y > 12, "Beacon " .. i .. " is on a hilltop above the valley floor")
    end
    t:expect(string.find(status_text(), "Beacons 0 / 5", 1, true) ~= nil, "the HUD starts at zero")
end

-- The Boulders entity's procedural graph (assets/world/boulders.vpcg, ADR-2501) strews boulders
-- over the hill flanks: on the ground, on 14..40 degree slopes, at least 6 m from every beacon.
local BEACONS = {{30, -22}, {-36, -40}, {-52, 24}, {12, 52}, {56, 34}}
function T:test_boulders_cover_the_hill_flanks(t)
    local boulders = assert(scene.find("Boulders"), "Boulders exists")
    t:wait_until(function() return #boulders:children() > 0 end, 60, "the graph places boulders")
    local rocks = boulders:children()
    t:expect(#rocks >= 20 and #rocks <= 400, "a scattering of boulders, not a wall: " .. #rocks)
    for _, rock in rocks do
        local p = procgen.point(rock)
        t:expect(p ~= nil, rock.name .. " came from the graph")
        if not p then continue end
        local slope = p.attributes.slope
        t:expect(slope >= 14 - 1e-3 and slope <= 40 + 1e-3, rock.name .. " stands on a hill flank: " .. slope)
        local at = rock.position
        local paint = assert(terrain.sample(at.x, at.z), "terrain under " .. rock.name).layers[2]
        t:near(p.attributes.rock, paint, 1e-3, rock.name .. " records the rock paint under it")
        t:near(at.y, assert(terrain.height(at.x, at.z), "terrain under " .. rock.name) - 0.15, 0.05, rock.name .. " sits on the ground")
        for i, b in BEACONS do
            -- Straight-line distance from the boulder's ground point to the ground under the beacon.
            local top = assert(terrain.height(b[1], b[2]), "terrain under Beacon " .. i)
            local d = math.sqrt((at.x - b[1]) ^ 2 + (at.y + 0.15 - top) ^ 2 + (at.z - b[2]) ^ 2)
            t:expect(d >= 6 - 1e-3, rock.name .. " keeps clear of Beacon " .. i .. ": " .. d)
        end
    end
    t:expect(procgen.point(boulders) == nil, "the Boulders entity itself is not a boulder")
end

-- The Cairns entity's graph (assets/world/cairns.vpcg) lines the Trail spline with cairn prefab
-- instances (prefabs/cairn.vprefab): a pair every 12 m, 1.8 m either side, on the ground and at
-- least 5 m from every beacon. Boulders keep 3 m off the trail.
local function trail_distance(x: number, z: number): number
    local pts = assert(scene.find("Trail"), "Trail exists"):get("Spline").points
    local best = math.huge
    for i = 1, #pts - 1 do
        local a, b = pts[i], pts[i + 1]
        local dx, dz = b.x - a.x, b.z - a.z
        local f = math.clamp(((x - a.x) * dx + (z - a.z) * dz) / (dx * dx + dz * dz), 0, 1)
        best = math.min(best, math.sqrt((x - a.x - dx * f) ^ 2 + (z - a.z - dz * f) ^ 2))
    end
    return best
end

function T:test_cairns_line_the_trail(t)
    local cairns = assert(scene.find("Cairns"), "Cairns exists")
    t:wait_until(function() return #cairns:children() > 0 end, 60, "the graph places cairns")
    local stacks = cairns:children()
    t:expect(#stacks >= 30 and #stacks <= 120, "a pair of cairns every 12 m of trail: " .. #stacks)
    for _, c in stacks do
        t:expect(procgen.point(c) ~= nil, c.name .. " came from the graph")
        t:equal(#c:children(), 3, c.name .. " is a cairn prefab instance (three stones)")
        t:expect(c:get("Collider") ~= nil, c.name .. " keeps the prefab's collider")
        local at = c.position
        t:near(trail_distance(at.x, at.z), 1.8, 0.05, c.name .. " stands beside the trail")
        t:near(at.y, assert(terrain.height(at.x, at.z), "terrain under " .. c.name) - 0.05, 0.05, c.name .. " sits on the ground")
        for i, b in BEACONS do
            local d = math.sqrt((at.x - b[1]) ^ 2 + (at.z - b[2]) ^ 2)
            t:expect(d >= 5 - 1e-3, c.name .. " keeps clear of Beacon " .. i .. ": " .. d)
        end
    end
    for _, rock in assert(scene.find("Boulders"), "Boulders exists"):children() do
        local at = rock.position
        t:expect(trail_distance(at.x, at.z) > 3 - 1e-3, rock.name .. " keeps off the trail")
    end
end

function T:test_walking_up_to_a_beacon_lights_it(t)
    t:wait(2)
    local b = scene.find("Beacon 1")
    local glow = b:find_child("Glow")
    t:near(glow:get("Light").intensity, 0, 1e-4, "an unlit beacon gives no light")
    t:equal(b:find_child("Flame"):particles().alive, 0, "an unlit beacon has no fire particles")
    t:expect(not b:find_child("Flame"):particles().emitting, "and has no fire")
    local player = scene.find("Player")
    player.position = b.position + vector.create(1, 0.5, 0)
    t:wait_until(function() return string.find(status_text(), "Beacons 1 / 5", 1, true) ~= nil end, 60 * 2, "beacon 1 lit")
    t:expect(glow:get("Light").intensity > 1, "a lit beacon glows")
    t:expect(b:find_child("Flame"):particles().emitting, "and burns")
    t:wait(30)
    local fire = b:find_child("Flame"):particles()
    t:expect(fire.emitted > 0 and fire.alive > 0, "the fire has emitted live particles: " .. fire.emitted .. " emitted, " .. fire.alive .. " alive")
end

function T:test_checkpoints_keep_lit_beacons(t)
    t:wait(2)
    local player = assert(scene.find("Player"), "Player exists")
    player.position = assert(scene.find("Beacon 3"), "Beacon 3 exists").position + vector.create(0, 0.5, 1)
    t:wait_until(function() return string.find(status_text(), "Beacons 1 / 5", 1, true) ~= nil end, 60 * 2, "beacon 3 lit")
    player.position = vector.create(0, assert(terrain.height(0, 0), "terrain at the origin") + 0.5, 0)
    t:wait(2)
    local ok, err = save.checkpoint("ridge_test")
    t:expect(ok, "checkpoint written: " .. tostring(err))
    ok, err = save.restore("ridge_test")
    t:expect(ok, "checkpoint restored: " .. tostring(err))
    t:wait(3)
    t:expect(string.find(status_text(), "Beacons 1 / 5", 1, true) ~= nil, "the restored run still has one beacon: " .. status_text())
    t:expect(glow_light("Beacon 3").intensity > 1, "beacon 3 is lit again")
    t:near(glow_light("Beacon 1").intensity, 0, 1e-4, "beacon 1 is still dark")
    save.delete("ridge_test")
end

return T
