-- Follows the taxi from above and behind, `distance` metres away and `height` up, turning with
-- the mouse while the right button is held (or the right stick). Before the taxi exists it
-- looks over the whole city.
local Camera = {}
Camera.distance = 34
Camera.height = 30
Camera.yaw = 35            -- degrees; 0 looks down -Z
Camera.turn_speed = 90     -- degrees per second at full stick
Camera.mouse_speed = 0.25  -- degrees per pixel
Camera.smoothing = 3

function Camera:update(dt)
    local taxi = scene.find("Taxi")
    local focus = if taxi and taxi.valid then taxi.position else vector.create(0, 0, 0)
    local distance = if taxi and taxi.valid then self.distance else 220
    local height = if taxi and taxi.valid then self.height else 180
    self.yaw += input.value("look_x") * self.turn_speed * dt
    if input.mouse_down(2) then self.yaw += input.mouse_delta().x * self.mouse_speed end
    local yaw = math.rad(self.yaw)
    local goal = focus + vector.create(math.sin(yaw) * distance, height, math.cos(yaw) * distance)
    if not self.current then self.current = goal end
    local k = 1 - math.exp(-self.smoothing * dt)
    self.current = self.current + (goal - self.current) * k
    self.entity.position = self.current
    self.entity:look_at(focus)
end

return Camera
