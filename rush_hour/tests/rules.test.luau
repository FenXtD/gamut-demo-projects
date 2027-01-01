-- Rush Hour rules (ADR-2621): the city fills with traffic, the taxi joins it and is sent to the
-- first pickup, the keys add cars and switch the signal timing, and the roadworks hold up
-- the cars in their lane without stopping the city.
local T = {}
T.scene = "scenes/main.vscene"
T.timeout = 60 * 90

local function text(name: string): string
    local e = scene.find(name)
    return e and e:get("UiText").text or ""
end

function T:test_the_taxi_joins_the_traffic(t)
    t:wait_until(function() return scene.find("Taxi") ~= nil end, 60, "the taxi is spawned")
    t:wait(2) -- stats are of the last traffic update
    local taxi = assert(scene.find("Taxi"))
    local a = taxi:get("TrafficAgent")
    t:expect(a.route, "the taxi drives to a destination")
    t:near(a.destination.x, 80, 1e-3, "the first pickup (x)")
    t:near(a.destination.z, 60, 1e-3, "the first pickup (z)")
    local st = assert(traffic.stats())
    t:equal(st.agents + st.parked, 31, "thirty cars and the taxi")
    t:expect(string.find(text("Status Text"), "picking up Ana", 1, true) ~= nil, "the HUD names the fare: " .. text("Status Text"))
    local start = taxi.position
    t:wait_seconds(10)
    t:expect(vector.magnitude(taxi.position - start) > 20, "the taxi drove off")
end

function T:test_space_adds_cars_and_g_switches_the_greens(t)
    t:wait_until(function() return scene.find("Taxi") ~= nil end, 60, "the taxi is spawned")
    t:wait(2)
    local before = assert(traffic.stats()).agents
    t:press("Space")
    t:wait(2)
    t:equal(assert(traffic.stats()).agents, before + 20, "Space adds twenty cars")
    t:press("G")
    t:wait(2)
    t:expect(string.find(text("Status Text"), "Green 18 s", 1, true) ~= nil, "G switches to long greens: " .. text("Status Text"))
    t:press("G")
    t:wait(2)
    t:expect(string.find(text("Status Text"), "Green 12 s", 1, true) ~= nil, "and back: " .. text("Status Text"))
end

function T:test_the_roadworks_hold_up_traffic_but_it_keeps_moving(t)
    t:wait_seconds(60)
    local works = assert(scene.find("Roadworks"), "the roadworks exist")
    t:expect(works:get("TrafficObstacle").enabled, "the roadworks are an obstacle")
    local st = assert(traffic.stats())
    t:expect(st.mean_speed > 2, "the city still moves: " .. st.mean_speed .. " m/s")
end

return T
