-- The hiker's body is animated by motion matching on the ground (ADR-1360): walking picks
-- Walk/Run/Sprint frames from the pose database, standing still settles on an Idle clip, and a
-- jump hands the body to the animation controller until it lands.
local T = {}
T.scene = "scenes/main.vscene"
T.timeout = 60 * 15

local function player(): Entity return assert(scene.find("Player"), "Player exists") end
local function body(): Entity return assert(player():find_child("Robot"), "Player has a Robot body") end

local function starts_with(s, prefix) return string.sub(s, 1, #prefix) == prefix end

function T:test_walking_and_standing_pick_locomotion_frames(t)
    t:wait(10)
    local mm = body():motion_matching()
    t:expect(mm ~= nil, "the hiker's body has a MotionMatching component")
    t:wait_until(function() return assert(body():motion_matching()).active end, 120, "motion matching active")
    t:expect(assert(body():motion_matching()).database_frames > 100, "the pose database holds the locomotion clips")
    t:hold("W")
    t:hold("LeftShift")
    t:wait_seconds(2.5)
    mm = body():motion_matching()
    t:expect(mm.speed > 3, "the desired speed follows the hiker: " .. mm.speed)
    t:expect(starts_with(mm.clip, "Run") or starts_with(mm.clip, "Sprint"), "sprinting plays a run or sprint frame: " .. mm.clip)
    local switches = mm.switches
    t:expect(switches > 0, "the search switched frames while starting to move")
    t:release("W")
    t:release("LeftShift")
    t:wait_seconds(2.5)
    mm = body():motion_matching()
    t:expect(mm.speed < 0.5, "standing still: " .. mm.speed)
    t:expect(starts_with(mm.clip, "Idle"), "standing still settles on an idle frame: " .. mm.clip)
    t:expect(mm.switches > switches, "and switched again to get there")
end

function T:test_a_jump_hands_over_to_the_controller(t)
    t:wait_until(function() return player().grounded end, 120, "the hiker lands")
    t:wait(10)
    t:press("Space")
    t:wait(6)
    t:expect(not assert(body():get("MotionMatching")).enabled, "motion matching is off in the air")
    t:wait_until(function() return player().grounded end, 120, "landed again")
    t:wait(20)
    t:expect(assert(body():get("MotionMatching")).enabled, "and back on after landing")
end

return T
