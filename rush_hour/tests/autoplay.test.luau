-- The autoplay shift (ADR-2621): the taxi routes through the signalled grid, round the
-- roadworks and through rush hour, and delivers all five fares.
local T = {}
T.scene = "scenes/autoplay.vscene"
T.timeout = 60 * 60 * 14

local function text(name: string): string
    local e = scene.find(name)
    return e and e:get("UiText").text or ""
end

function T:test_the_shift_delivers_every_fare(t)
    t:wait_until(function() return string.find(text("Banner"), "All fares delivered", 1, true) ~= nil end,
        60 * 60 * 13, "all fares delivered")
    t:expect(string.find(text("Status Text"), "Fares 5 / 5", 1, true) ~= nil, "the HUD counts five: " .. text("Status Text"))
    local st = assert(traffic.stats(), "the city has traffic")
    t:expect(st.agents + st.parked >= 61, "rush hour added its cars: " .. (st.agents + st.parked))
    local taxi = assert(scene.find("Taxi"), "the taxi exists")
    t:expect(taxi:get("TrafficAgent").arrived, "the taxi is parked at the last drop-off")
end

return T
