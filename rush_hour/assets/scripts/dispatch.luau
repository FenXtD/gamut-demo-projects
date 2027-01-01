-- Rush Hour rules (on the "Dispatch" entity). A taxi works a shift of five fares across a city
-- of signalled junctions (the TrafficNetwork on "City"): it drives to each pickup, waits while
-- the passenger gets in, then drives them to their drop-off. Routing takes the quickest way by
-- speed limits, expected red lights and the traffic on each road now, so the taxi drives round
-- jams and the roadworks on "Roadworks". After the second fare rush hour starts: more cars join
-- and the lights switch to longer greens. The HUD shows the fares, the traffic and the clock.
--
-- Keys: Space adds 20 cars, G switches between short and long greens, H shows the controls.
-- The autoplay scene runs the same shift with nobody at the keys (`autoplay` on).
local Dispatch = {}
Dispatch.autoplay = false
Dispatch.board_seconds = 2     -- passenger getting in or out
Dispatch.rush_cars = 30        -- cars that join when rush hour starts
Dispatch.rush_after = 2        -- fares before rush hour
Dispatch.short_green = 12
Dispatch.long_green = 18

-- Each fare: where the passenger waits and where they are going, in the city's space (the
-- grid's junctions are 40 m apart, from -80 to 80 on both axes). Each trip is a few blocks
-- and the next pickup is near the last drop-off, so a shift takes a few minutes.
Dispatch.fares = {
    { name = "Ana",  pickup = { 80, 0, 60 },   dropoff = { 20, 0, 40 } },
    { name = "Ben",  pickup = { 0, 0, 20 },    dropoff = { -60, 0, 0 } },
    { name = "Cleo", pickup = { -40, 0, -20 }, dropoff = { 20, 0, -40 } },
    { name = "Dev",  pickup = { 40, 0, -60 },  dropoff = { -20, 0, -80 } },
    { name = "Eli",  pickup = { -60, 0, -40 }, dropoff = { -20, 0, 40 } },
}

local function clock(seconds)
    seconds = math.floor(seconds)
    return string.format("%d:%02d", seconds // 60, seconds % 60)
end

local function vec(t) return vector.create(t[1], t[2], t[3]) end

function Dispatch:start()
    self.time = 0
    self.fare = 1
    self.leg = "pickup" -- "pickup", "boarding", "dropoff", "alighting", "done"
    self.wait = 0
    self.rush = false
    self.green = self.short_green
    self.banner_time = 3
    self:banner("Rush Hour: five fares before the roads jam")
end

function Dispatch:banner(text)
    local b = scene.find("Banner")
    if not b then return end
    if text then b:set_text(text) end
    b:set_visible(text ~= nil)
end

function Dispatch:target()
    local f = self.fares[self.fare]
    return if self.leg == "pickup" then f.pickup else f.dropoff
end

-- Sends the taxi to the current leg's place (a new destination sets an arrived car off again).
function Dispatch:send()
    self.taxi:set("TrafficAgent", { route = true, destination = self:target() })
    local marker = scene.find("Fare Marker")
    if marker then marker.position = vec(self:target()) + vector.create(0, 4, 0) end
end

-- The city's traffic is built on its first update; the taxi joins it then, with the taxi body
-- (the "Taxi Body" entity, kept out of sight) as its model.
function Dispatch:spawn_taxi()
    if not traffic.available() or not traffic.stats() then return end
    local body = scene.find("Taxi Body")
    local cars = traffic.spawn(1, { seed = 7, template = body })
    if #cars == 0 then return end
    self.taxi = cars[1]
    self.taxi.name = "Taxi"
    -- A careful professional: keeps a longer gap, never cuts in.
    self.taxi:set("TrafficAgent", { max_speed = 14, politeness = 1, park_offset = 1.75 })
    self:send()
    log.info("Taxi on the road; first fare: " .. self.fares[1].name)
end

function Dispatch:start_rush()
    self.rush = true
    traffic.spawn(self.rush_cars, { seed = 3 })
    self:set_green(self.long_green)
    self:banner("Rush hour! More cars, longer greens")
    self.banner_time = 3
    log.info(string.format("Rush hour at %.0f s", self.time))
end

function Dispatch:set_green(seconds)
    self.green = seconds
    local n = traffic.set_signal_timing(seconds)
    log.info(string.format("%d junctions now give %d s of green", n, seconds))
end

function Dispatch:arrived()
    local a = self.taxi:get("TrafficAgent")
    return a ~= nil and a.arrived == true
end

function Dispatch:advance(dt)
    local f = self.fares[self.fare]
    if self.leg == "pickup" and self:arrived() then
        self.leg, self.wait = "boarding", self.board_seconds
        self:banner(f.name .. " gets in")
        self.banner_time = 1.5
    elseif self.leg == "boarding" then
        self.wait -= dt
        if self.wait <= 0 then
            self.leg = "dropoff"
            self:send()
        end
    elseif self.leg == "dropoff" and self:arrived() then
        self.leg, self.wait = "alighting", self.board_seconds
        log.info(string.format("Fare %d (%s) delivered at %.0f s", self.fare, f.name, self.time))
        self:banner(string.format("%s delivered (%d / %d)", f.name, self.fare, #self.fares))
        self.banner_time = 1.5
    elseif self.leg == "alighting" then
        self.wait -= dt
        if self.wait <= 0 then
            if self.fare >= #self.fares then
                self.leg = "done"
                self.final_time = self.time
                self.taxi:set("TrafficAgent", { route = true }) -- stays parked at the last drop-off
                self:banner("All fares delivered in " .. clock(self.time) .. "!")
                self.banner_time = nil
                log.info(string.format("All fares delivered in %.1f s", self.time))
                return
            end
            self.fare += 1
            if self.fare > self.rush_after and not self.rush then self:start_rush() end
            self.leg = "pickup"
            self:send()
        end
    end
end

function Dispatch:refresh()
    local s = scene.find("Status Text")
    if not s then return end
    local delivered = if self.leg == "done" then #self.fares
        elseif self.leg == "alighting" then self.fare
        else self.fare - 1
    local st = traffic.stats()
    local cars = if st then st.agents + st.parked else 0
    local kmh = if st then st.mean_speed * 3.6 else 0
    local doing = if self.leg == "done" then "shift over"
        elseif self.leg == "pickup" or self.leg == "boarding" then "picking up " .. self.fares[self.fare].name
        else "taking " .. self.fares[self.fare].name
    s:set_text(string.format("Fares %d / %d    %s\nCars %d    Mean speed %.0f km/h    Green %d s    %s",
        delivered, #self.fares, doing, cars, kmh, self.green, clock(self.final_time or self.time)))
end

function Dispatch:update(dt)
    if self.leg ~= "done" then self.time += dt end
    if not self.taxi or not self.taxi.valid then
        self:spawn_taxi()
    elseif self.leg ~= "done" then
        self:advance(dt)
    end
    if not self.autoplay then
        if input.pressed("Space") then
            traffic.spawn(20, { seed = math.floor(self.time * 10) })
            self:banner("20 more cars")
            self.banner_time = 1.2
        end
        if input.pressed("G") then
            self:set_green(if self.green == self.short_green then self.long_green else self.short_green)
        end
        if input.pressed("H") then
            local panel = scene.find("Controls Panel")
            if panel then panel:set_visible(not panel:visible()) end
        end
    end
    if self.banner_time then
        self.banner_time -= dt
        if self.banner_time <= 0 then
            self.banner_time = nil
            if self.leg ~= "done" then self:banner(nil) end
        end
    end
    self:refresh()
end

return Dispatch
