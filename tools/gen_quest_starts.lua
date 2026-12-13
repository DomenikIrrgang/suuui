-- tools/gen_quest_starts.lua
-- Writes src/Data/QuestStarts.wowlua: where each of Forever's quests can be
-- picked up (its quest givers' spawn points, by the game's map IDs), with
-- what the world map needs to tell whether you can take it (levels, races,
-- classes, quests before it and instead of it), what each asks of you, and
-- the dungeon entrances. Which quests need a group: the Questie addon's
-- corrections to the game's quest tags (as for the original game), and,
-- for the map until the game has told it, Classic's quest types from
-- cMaNGOS (tools/data/cmangos_quest_types.tsv, written by
-- tools/extract_cmangos_quest_types.py) and the quests QuestieDB sets in a
-- dungeon or raid.
-- Reads QuestieDB's Forever data with its corrections applied in
-- QuestieDB's order (inherited classic fixes, the generated Forever base,
-- the traces from players' recordings, the Forever fixes), from the folder
-- tools/fetch_quest_starts.sh fills; then builds it all twice, as the Horde
-- and as the Alliance has it (QuestieDB's dynamic corrections: a chain, a
-- giver, a holiday's givers per faction), and writes what both have alike
-- once and each faction's own beside it (`factions`; Core/FactionData
-- merges the player's in game).
-- Also writes src/Data/MapPlaces.wowlua: the town services (from NPC flags
-- and titles), mailboxes, rares and treasure chests, for the map's pins;
-- and src/Data/Writs.wowlua: the quest each "Craftsman's Writ: <item>"
-- starts, for the item tooltips (a writ is done once per character).
-- Every downloaded file runs in a sandbox without io, os or require.
--   lua tools/gen_quest_starts.lua <dir> src/Data/QuestStarts.wowlua src/Data/MapPlaces.wowlua src/Data/Writs.wowlua [<quest types.tsv>]

local dir, out, placesOut, writsOut = arg[1], arg[2], arg[3], arg[4]
local typesPath = arg[5] or "tools/data/cmangos_quest_types.tsv"
assert(dir and out and placesOut and writsOut,
    "usage: lua tools/gen_quest_starts.lua <dir> <quests.lua> <places.lua> <writs.lua> [<quest types.tsv>]")

local function read(path)
    local f = assert(io.open(dir .. "/" .. path, "rb"), "missing " .. path .. " (run tools/fetch_quest_starts.sh)")
    local s = f:read("a")
    f:close()
    return s
end

-- An endless table for anything the files reach for that we don't model.
local function stub()
    return setmetatable({}, {
        __index = function(t, k) local s = stub(); rawset(t, k, s); return s end,
        __call = function() return stub() end,
    })
end
local function isStub(v) return type(v) == "table" and getmetatable(v) ~= nil end

-- The modules the files share (QuestieLoader's registry).
local modules = {}
local function module(name)
    modules[name] = modules[name] or { private = {} }
    return modules[name]
end
local QuestieLoader = {
    CreateModule = function(_, name) return module(name) end,
    ImportModule = function(_, name) return module(name) end,
}
-- l10n is called like a function (a translation: the text as it is)
modules.l10n = setmetatable({ private = {} }, { __call = function(_, s) return s end, __index = function() return stub() end })
-- phases: only spawn details we don't use
modules.Phasing = { private = {}, phases = stub() }

local env = setmetatable({
    QuestieLoader = QuestieLoader,
    l10n = setmetatable({}, { __call = function(_, s) return s end }),
    UnitFactionGroup = function() return "Horde" end,
    pairs = pairs, ipairs = ipairs, next = next, type = type, tostring = tostring, tonumber = tonumber,
    select = select, unpack = table.unpack, table = table, string = string, math = math,
    setmetatable = setmetatable, getmetatable = getmetatable, rawget = rawget, rawset = rawset,
    error = error, assert = assert, pcall = pcall, print = function() end,
}, { __index = function(t, k) local s = stub(); rawset(t, k, s); return s end })

local function run(path, ...)
    local chunk = assert(load(read(path), "@" .. path, "t", env))
    return chunk(...)
end

-- the enums (constants.lua first: raceMaskById)
-- (constants.lua puts its own table in lib.Enum; the others fill it)
local lib = {}
for _, f in ipairs({ "constants", "zones", "expansions", "factions", "professions", "quests", "items", "npcs" }) do
    run("src/corrections/enum/" .. f .. ".lua", "QuestieDB", lib)
end
local constants = lib.Enum
local byExp = constants.byExpansion or {}
local function merged(key)
    local t = {}
    for k, v in pairs((byExp.Classic or {})[key] or {}) do t[k] = v end
    for k, v in pairs((byExp.Forever or {})[key] or {}) do t[k] = v end
    return t
end

local QuestieDB = module("QuestieDB")
QuestieDB.raceKeys = merged("raceKeys")
QuestieDB.classKeys = merged("classKeys")
QuestieDB.npcFlags = merged("npcFlags")
QuestieDB.waypointPresets = merged("waypointPresets")
QuestieDB.sortKeys = constants.sortKeys or {}
QuestieDB.specialFlags = constants.specialFlags or {}
QuestieDB.questFlags = constants.questFlags or {}
QuestieDB.factionIDs = constants.factionIDs or {}
QuestieDB.itemClasses = constants.itemClasses or {}
QuestieDB.npcRanks = constants.npcRanks or {}
local ZoneDB = module("ZoneDB")
ZoneDB.zoneIDs = constants.zoneIDs or {}
local Professions = module("QuestieProfessions")
Professions.professionKeys = constants.professionKeys or {}
Professions.specializationKeys = constants.specializationKeys or {}
Professions.rankNames = constants.rankNames or {}
local Corrections = module("QuestieCorrections")
for _, k in ipairs({ "itemObjectiveFirst", "killCreditObjectiveFirst", "objectObjectiveFirst" }) do Corrections[k] = {} end

-- the data (the files set QuestieDB.questKeys and a "return {…}" string)
local function data(path, field)
    run(path)
    local chunk = assert(load(QuestieDB[field], "@" .. path, "t", {}))
    return chunk()
end
local quests = data("data/Forever/foreverQuestDB.lua", "questData")
local npcs = data("data/Forever/foreverNpcDB.lua", "npcData")
local objects = data("data/Forever/foreverObjectDB.lua", "objectData")
local items = data("data/Forever/foreverItemDB.lua", "itemData")

-- Correction keys also come as "<field>_add" (+1000) and "<field>_remove"
-- (-1000): table operations (QuestieDB docs/adr/0016). Lists add missing
-- values and remove exact ones; grouped fields (givers by kind, spawns by
-- zone) do that within each group they name.
local function aliases(keys)
    local base = {}
    for name, i in pairs(keys or {}) do if type(i) == "number" then base[name] = i end end
    for name, i in pairs(base) do keys[name .. "_add"] = i + 1000; keys[name .. "_remove"] = i - 1000 end
end
local function same(a, b)
    if type(a) ~= "table" or type(b) ~= "table" then return a == b end
    for k, v in pairs(a) do if not same(v, b[k]) then return false end end
    for k in pairs(b) do if a[k] == nil then return false end end
    return true
end
local function listAdd(list, values)
    list = type(list) == "table" and list or {}
    for _, v in ipairs(values) do
        local found = false
        for _, x in ipairs(list) do if same(x, v) then found = true break end end
        if not found then list[#list + 1] = v end
    end
    return list
end
local function listRemove(list, values)
    if type(list) ~= "table" then return list end
    local out = {}
    for _, x in ipairs(list) do
        local drop = false
        for _, v in ipairs(values) do if same(x, v) then drop = true break end end
        if not drop then out[#out + 1] = x end
    end
    return out
end
local GROUPED = {} -- per db: field index -> true (filled once the keys are known)
local function operate(db, row, k, v)
    local add = k > 1000
    local field = add and (k - 1000) or (k + 1000)
    if type(v) ~= "table" then return end
    local cur = row[field]
    if GROUPED[db] and GROUPED[db][field] then
        cur = type(cur) == "table" and cur or {}
        for g, values in pairs(v) do
            if type(values) == "table" then
                cur[g] = add and listAdd(cur[g], values) or listRemove(cur[g], values)
            end
        end
        row[field] = cur
    else
        row[field] = add and listAdd(cur, v) or listRemove(cur, v)
    end
end

-- the corrections, in QuestieDB's order
local function correct(db, files)
    for _, f in ipairs(files) do
        local before = {}
        for name in pairs(modules) do before[name] = true end
        run(f)
        for name, m in pairs(modules) do
            if not before[name] and type(rawget(m, "Load")) == "function" then
                local ok, fixes = pcall(m.Load, m)
                if ok and type(fixes) == "table" then
                    for id, fields in pairs(fixes) do
                        if type(id) == "number" and type(fields) == "table" then
                            local row = db[id] or {}
                            for k, v in pairs(fields) do
                                if type(k) == "number" and not isStub(v) then
                                    if k > 1000 or k < 0 then operate(db, row, k, v) else row[k] = v end
                                end
                            end
                            db[id] = row
                        end
                    end
                elseif not ok then
                    io.stderr:write("gen_quest_starts: ", f, ": ", tostring(fixes), "\n")
                end
            end
        end
    end
end
local QK, NK, OK, IK = QuestieDB.questKeys, QuestieDB.npcKeys, QuestieDB.objectKeys, QuestieDB.itemKeys
aliases(QuestieDB.questKeys)
aliases(QuestieDB.npcKeys)
aliases(QuestieDB.objectKeys)
aliases(QuestieDB.itemKeys)
GROUPED[quests] = { [QuestieDB.questKeys.startedBy] = true, [QuestieDB.questKeys.finishedBy] = true }
GROUPED[npcs] = { [QuestieDB.npcKeys.spawns] = true, [QuestieDB.npcKeys.waypoints] = true }
GROUPED[objects] = { [QuestieDB.objectKeys.spawns] = true, [QuestieDB.objectKeys.waypoints] = true }
-- (QuestieDB docs/forever.md: inherited legacy fixes, the generated
-- delta-base, the trace layer from players' recordings, the quest relations
-- inferred from them, then the authored Forever fixes, which win)
local C = "src/corrections/Forever/"
correct(quests, { C .. "legacy/classicQuestFixes.lua", C .. "generated/foreverBaseQuest.lua", C .. "traces/foreverQuestTraces.lua",
    C .. "traces/foreverQuestRelationTraces.lua", C .. "foreverQuestFixes.lua" })
correct(npcs, { C .. "legacy/classicNPCFixes.lua", C .. "generated/foreverBaseNpc.lua", C .. "traces/foreverNpcTraces.lua", C .. "foreverNPCFixes.lua" })
correct(objects, { C .. "legacy/classicObjectFixes.lua", C .. "generated/foreverBaseObject.lua", C .. "traces/foreverObjectTraces.lua",
    C .. "foreverObjectFixes.lua" })
correct(items, { C .. "legacy/classicItemFixes.lua", C .. "generated/foreverBaseItem.lua", C .. "traces/foreverItemTraces.lua", C .. "foreverItemFixes.lua" })

-- QuestieDB's dynamic corrections: the values of the player's faction where
-- the Alliance's and the Horde's differ (each module's table by
-- UnitFactionGroup("Player")). QuestieDB docs/forever.md: they apply after
-- every static one, in this order (the legacy faction fixes, the dynamic
-- traces from players' recordings, then the authored ones), and replace a
-- field's value (the _add and _remove keys work as in the static fixes).
-- Read once as each faction, on copies of the corrected data (build below).
-- Some legacy fixes also pick by UnitClassBase("player") (a class's
-- nextQuestInChain): no class here, so those stay unset.
env.UnitClassBase = function() return nil end
run(C .. "traces/foreverQuestDynamicTraces.lua")
local DYNAMIC = {
    { "quests", "QuestieQuestFixes", "LoadFactionFixes" },
    { "quests", "ForeverQuestDynamicTraces", "LoadDynamic" },
    { "quests", "ForeverQuestFixes", "LoadDynamic" },
    { "npcs", "QuestieNPCFixes", "LoadFactionFixes" },
    { "npcs", "ForeverNpcFixes", "LoadDynamic" },
    { "objects", "QuestieObjectFixes", "LoadFactionFixes" },
    { "objects", "ForeverObjectFixes", "LoadDynamic" },
    { "items", "QuestieItemFixes", "LoadFactionFixes" },
    { "items", "ForeverItemFixes", "LoadDynamic" },
}
local function deepCopy(v)
    if type(v) ~= "table" or isStub(v) then return v end
    local out = {}
    for k, x in pairs(v) do out[k] = deepCopy(x) end
    return out
end
-- the corrected data as `faction` has it: { quests =, npcs =, objects =, items = }
local function asFaction(faction)
    local dbs = { quests = deepCopy(quests), npcs = deepCopy(npcs), objects = deepCopy(objects), items = deepCopy(items) }
    local base = { quests = quests, npcs = npcs, objects = objects, items = items }
    for name, db in pairs(dbs) do GROUPED[db] = GROUPED[base[name]] end
    env.UnitFactionGroup = function() return faction end
    for _, d in ipairs(DYNAMIC) do
        local db, m = dbs[d[1]], modules[d[2]]
        local fn = m and rawget(m, d[3])
        assert(type(fn) == "function", "gen_quest_starts: no " .. d[2] .. ":" .. d[3] .. " (QuestieDB's layout changed?)")
        local ok, fixes = pcall(fn, m)
        if not ok then
            io.stderr:write("gen_quest_starts: ", d[2], ":", d[3], ": ", tostring(fixes), "\n")
        elseif type(fixes) == "table" then
            for id, fields in pairs(fixes) do
                if type(id) == "number" and type(fields) == "table" then
                    local row = db[id] or {}
                    for k, v in pairs(fields) do
                        if type(k) == "number" and not isStub(v) then
                            if k > 1000 or k < 0 then operate(db, row, k, v) else row[k] = v end
                        end
                    end
                    db[id] = row
                end
            end
        end
    end
    return dbs
end

-- SuuUI's own corrections, found in game, where QuestieDB's data misses
-- something (worth reporting there too): a quest offered only after
-- another (preSingle: any of them done). None now: Favorite Food after Meal
-- Appeal and Whuut's the Rush after Yelmak's Medley are in QuestieDB's own
-- fixes since 2026-11-11 (666ac82e).
local FIXES = {} -- [questID] = { preSingle = { questID, ... } }

-- quests the game itself marks as gone (their whole objective text says
-- so: the Hinterlands and Feralas Missions, 2026-12-01): no pin, no entry
local UNAVAILABLE = "This quest is no longer available within the game."

-- Season of Discovery's quests, which Forever doesn't have (2026-12-01:
-- the Nightmare Incursions, the Duskwood Missions, Ashenvale's Repelling
-- Invaders, the warrior's Dragonslayer quests, and the profession quests'
-- SoD copies, doubling the original at the same trainer): every quest the
-- Questie addon's blacklist hides when the season isn't SoD
-- (`[id] = not Questie.IsSoD`). Kept: those players' recordings show on
-- Forever (QuestieDB's trace layer).
local SOD_KEEP = {
    [80001] = true, -- Rekindle: turned in at its Firepit in Stonetalon (QuestieTrace)
}
local SOD = {} -- the blacklist's quests outside the season
for line in read("questie/QuestieQuestBlacklist.lua"):gmatch("[^\n]+") do
    local id = not line:match("^%s*%-%-") and line:match("^%s*%[(%d+)%]%s*=%s*not%s+Questie%.IsSoD%s*,")
    id = id and tonumber(id)
    if id and not SOD_KEEP[id] then SOD[#SOD + 1] = id end
end

-- quests of events: the map shows them only while their event is on.
-- Holidays by their quest sorts (the calendar says when they're on); the
-- one-off server events Forever isn't running now (the Ahn'Qiraj War
-- Effort, the Scourge Invasion: their NPCs aren't there, and nothing in the
-- game says when they are) by their sorts, and the War Effort's hand-ins
-- filed elsewhere by name ("The Horde Needs Copper Bars!", "… Needs Your
-- Help!", commendation signets, signets for war supplies: Warlord
-- Gorchuk's quest had no Gorchuk; found in game)
local EVENT_SORT = {
    [-365] = "warEffort", [-368] = "invasion",
    [-366] = "lunarFestival", [-364] = "darkmoonFaire", [-369] = "midsummer", [-404] = "winterVeil",
    [-402] = "harvestFestival", [-378] = "childrensWeek", [-376] = "loveIsInTheAir", [-375] = "pilgrimsBounty",
    [-374] = "noblegarden", [-370] = "brewfest", [-41] = "dayOfTheDead", [-21] = "hallowsEnd",
    [-22] = "seasonal", -- a holiday's, which one the sort doesn't say: below
}
-- the seasonal sort's quests by their holiday (by quest ID); the rest stay
-- "seasonal", shown during no holiday ("Honoring a Hero", "Ruined Kegs":
-- which one isn't clear)
local SEASONAL = {
    { 1657, 1658, "hallowsEnd" }, { 8311, 8373, "hallowsEnd" },
    { 6961, 7063, "winterVeil" }, { 8744, 8803, "winterVeil" }, { 8827, 8828, "winterVeil" }, { 8860, 8861, "winterVeil" },
    { 8897, 9029, "loveIsInTheAir" },
}
local function seasonal(id)
    for _, r in ipairs(SEASONAL) do if id >= r[1] and id <= r[2] then return r[3] end end
    return "seasonal"
end

-- area IDs to the game's map IDs (the override first)
run("support/Forever/Zones/areaIdToUiMapId.lua")
local function mapTable(s) return s and assert(load(s, "@areaIdToUiMapId", "t", {}))() or {} end
local areaToMap = mapTable(ZoneDB.private.areaIdToUiMapId)
for k, v in pairs(mapTable(ZoneDB.private.areaIdToUiMapIdOverride)) do areaToMap[k] = v end

-- each giver's spawn points as { map = { {x, y}, ... } } (at most 3 per map)
local function spawnsOf(row, key, cap)
    cap = cap or 3
    local out = {}
    for area, coords in pairs(row and row[key] or {}) do
        local map = areaToMap[area]
        if map and map > 0 and type(coords) == "table" then
            local list = out[map] or {}
            out[map] = list
            for _, c in ipairs(coords) do
                if #list < cap and type(c) == "table" and c[1] and c[1] >= 0 then list[#list + 1] = { c[1], c[2] } end
            end
        end
    end
    return out
end

-- the routes of quest givers who walk (Warcaller Gorlach round Orgrimmar:
-- his pin is where it starts, he's rarely there; found in game), per map,
-- thinned to a point every 0.6% of the map (the dotted line the map draws
-- while you hover his pin needs no more)
local function thin(path)
    local out, lx, ly = {}, nil, nil
    for i, c in ipairs(path) do
        if type(c) == "table" and c[1] and c[1] >= 0 then
            local far = not lx or (c[1] - lx) ^ 2 + (c[2] - ly) ^ 2 >= 0.36
            if far or i == #path then
                out[#out + 1] = c[1]; out[#out + 1] = c[2]
                lx, ly = c[1], c[2]
            end
        end
    end
    return out
end
-- an NPC's routes: map -> { flat path, ... }, or nil
local function npcRoutes(n)
    local out
    for area, paths in pairs(n and type(n[NK.waypoints]) == "table" and n[NK.waypoints] or {}) do
        local map = areaToMap[area]
        if map and map > 0 and type(paths) == "table" then
            for _, path in ipairs(paths) do
                local flat = type(path) == "table" and thin(path) or {}
                -- one who only shuffles about (a box under 3% of the map) stays a pin
                local x0, x1, y0, y1 = 100, 0, 100, 0
                for i = 1, #flat, 2 do
                    x0, x1 = math.min(x0, flat[i]), math.max(x1, flat[i])
                    y0, y1 = math.min(y0, flat[i + 1]), math.max(y1, flat[i + 1])
                end
                if #flat >= 4 and math.max(x1 - x0, y1 - y0) >= 3 then
                    out = out or {}
                    out[map] = out[map] or {}
                    table.insert(out[map], flat)
                end
            end
        end
    end
    return out
end

-- routes as text, { [npcID] = "{[map]={{x,y,...},...},...}" }
local function routeTexts(all)
    local out = {}
    for npc, byMap in pairs(all) do
        local rmaps = {}
        for map in pairs(byMap) do rmaps[#rmaps + 1] = map end
        table.sort(rmaps)
        local parts = {}
        for _, map in ipairs(rmaps) do
            local paths = {}
            for _, flat in ipairs(byMap[map]) do
                local nums = {}
                for i, v in ipairs(flat) do nums[i] = string.format("%.1f", v) end
                paths[#paths + 1] = "{" .. table.concat(nums, ",") .. "}"
            end
            parts[#parts + 1] = string.format("[%d]={%s}", map, table.concat(paths, ","))
        end
        out[npc] = "{" .. table.concat(parts, ",") .. "}"
    end
    return out
end

-- quests started by an item: a pin where each mob (or object) that drops
-- it lives, at most 8 of its spawn points per map. An item that drops from
-- more than 10 kinds (the Pendant of Myzrael: 246, the OOX beacons: 50 to
-- 80) is a random world drop: pins everywhere would say nothing, so none.
local MAX_DROP_SOURCES = 10

-- dungeon and raid entrances, per map: read once as each faction (a few
-- differ: the battlegrounds)
local entrances = {}
-- Forever's content is the original game's: the later expansions' changes
-- to entrances (Expansions.Current >= Wotlk) don't apply
local Expansions = module("Expansions")
Expansions.Era, Expansions.Tbc, Expansions.Wotlk, Expansions.Cata, Expansions.MoP = 1, 2, 3, 4, 5
Expansions.Current = 1
local function readDungeons(faction)
    env.UnitFactionGroup = function() return faction end
    ZoneDB.private.dungeons = nil
    run("support/Forever/Zones/dungeons.lua")
    return ZoneDB.private.dungeons or {}
end
local horde, alliance = readDungeons("Horde"), readDungeons("Alliance")
-- the list also holds later expansions' instances, Season of Discovery's
-- (not in Forever) and places that aren't instances (brawlers' pubs, the
-- tram, the PvP halls): left out. Its "Hyjal Summit" is the Caverns of
-- Time's; Forever's is in FOREVER below.
local LATER = { ["Blackrock Caverns"] = true, ["Blackwing Descent"] = true, ["Dragon Soul"] = true, ["End Time"] = true,
                ["Firelands"] = true, ["Hour of Twilight"] = true, ["Well of Eternity"] = true, ["Molten Front"] = true,
                ["Hyjal Summit"] = true, ["Old Hillsbrad Foothills"] = true, ["The Black Morass"] = true,
                ["The Culling of Stratholme"] = true, ["Scarlet Halls"] = true, ["Scarlet Enclave"] = true,
                ["Bizmo's Brawlpub"] = true, ["Brawl'gar Arena"] = true, ["Darkmoon Faire Island"] = true,
                ["Karazhan"] = true, ["Deeprun Tram"] = true, ["Champions' Hall"] = true, ["Hall of Legends"] = true,
                ["The Tainted Scar"] = true, ["Demon Fall Canyon"] = true, ["Karazhan Crypts"] = true }
local RAIDS = { ["Molten Core"] = true, ["Onyxia's Lair"] = true, ["Blackwing Lair"] = true, ["Zul'Gurub"] = true,
                ["Ruins of Ahn'Qiraj"] = true, ["Temple of Ahn'Qiraj"] = true, ["Naxxramas"] = true }
local BATTLEGROUNDS = { ["Alterac Valley"] = true, ["Arathi Basin"] = true, ["Warsong Gulch"] = true }

-- the areas inside a dungeon or raid (its own and its alternatives): a
-- quest set there needs a group (Forever tags some the original didn't,
-- Serpentbloom: probe questgroup)
local instanceArea = {}
for _, side in ipairs({ horde, alliance }) do
    for area, d in pairs(side) do
        if type(d) == "table" and type(d[1]) == "string" and not LATER[d[1]] and not BATTLEGROUNDS[d[1]] then
            local kind = RAIDS[d[1]] and "raid" or "dungeon"
            instanceArea[area] = kind
            for _, alt in ipairs(type(d[2]) == "table" and d[2] or {}) do instanceArea[alt] = kind end
        end
    end
end
-- the Questie addon's corrections to the game's quest tags, with the
-- original game's values (Expansions.Current is Era above)
local questTags = {}
do
    env.Questie = { IsTitanReforged = false }
    run("questie/questTagInfoCorrections.lua")
    module("QuestieDB").private.InitializeQuestTagInfoCorrections()
    for id, t in pairs(module("QuestieDB").private.questTagCorrections or {}) do
        if type(id) == "number" and type(t) == "table" and type(t[1]) == "number" then questTags[id] = t[1] end
    end
end
-- Classic's quest types (elite, dungeon, raid)
local classicType, typesSource = {}, "?"
do
    local f = assert(io.open(typesPath, "rb"), "missing " .. typesPath)
    for line in f:lines() do
        local id, kind = line:match("^(%d+)\t(%a+)$")
        if id then classicType[tonumber(id)] = kind end
        typesSource = line:match("classic%-db (%x+)") or typesSource
    end
    f:close()
end
local seen = {}
for _, side in ipairs({ { horde, "H" }, { alliance, "A" } }) do
    for area, d in pairs(side[1]) do
        if type(d) == "table" and type(d[1]) == "string" and type(d[4]) == "table" and not LATER[d[1]] then
            for _, loc in ipairs(d[4]) do
                local map = type(loc) == "table" and areaToMap[loc[1]]
                if map and map > 0 and type(loc[2]) == "number" then
                    local key = string.format("%d,%.1f,%.1f,%s", map, loc[2], loc[3], d[1])
                    if seen[key] then seen[key].faction = nil
                    else
                        local kind = RAIDS[d[1]] and "raid" or BATTLEGROUNDS[d[1]] and "battleground" or "dungeon"
                        local e = { x = loc[2], y = loc[3], name = d[1], area = area, faction = side[2], kind = kind }
                        seen[key] = e
                        entrances[map] = entrances[map] or {}
                        table.insert(entrances[map], e)
                    end
                end
            end
        end
    end
end

-- Forever's own entrances QuestieDB doesn't have. Hyjal Summit: its door,
-- as seen in game (2026-12-13). Gathering Storm's "Find the entrance to
-- Hyjal Summit" (96494's triggerEnd in QuestieDB's traces, 84.0, 33.5) is
-- the Blackthorne reinforcement point before it, not the door.
local FOREVER = {
    { map = 2482, x = 89.2, y = 32.5, name = "Hyjal Summit", kind = "raid" },
}
for _, e in ipairs(FOREVER) do
    entrances[e.map] = entrances[e.map] or {}
    table.insert(entrances[e.map], e)
end

-- the map's other pins: services, mailboxes, rares, treasure chests
local NPC_FLAG = { VENDOR = 4, TRAINER = 16, SPIRIT = 32, INN = 128, BANK = 256, GUILD = 512, TABARD = 1024,
                   BATTLEMASTER = 2048, AUCTION = 4096, STABLE = 8192, REPAIR = 16384 }
local function has(flags, bit) return flags // bit % 2 == 1 end
local CLASSES = { "warrior", "paladin", "hunter", "rogue", "priest", "shaman", "mage", "warlock", "druid" }
-- a profession trainer's profession from its title ("Expert Leatherworker")
local PROFESSIONS = {
    { "alchem", "alchemy" }, { "blacksmith", "blacksmithing" }, { "armorsmith", "blacksmithing" },
    { "weaponsmith", "blacksmithing" }, { "armor crafter", "blacksmithing" }, { "weapon crafter", "blacksmithing" },
    { "enchant", "enchanting" }, { "engineer", "engineering" }, { "herbalis", "herbalism" },
    { "leather", "leatherworking" }, { "mining", "mining" }, { "miner", "mining" }, { "skinn", "skinning" },
    { "tailor", "tailoring" }, { "cook", "cooking" }, { "chef", "cooking" }, { "butcher", "cooking" },
    { "first aid", "firstAid" }, { "physician", "firstAid" }, { "medic", "firstAid" }, { "trauma surgeon", "firstAid" }, { "fish", "fishing" },
}
local FOOD = { "baker", "butcher", "meat", "fruit", "mushroom", "beverage", "bread", "cheese", "wine", "barkeep" }
local function trainerKind(title)
    local t = (title or ""):lower()
    for _, p in ipairs(PROFESSIONS) do if t:find(p[1], 1, true) then return "trainer:" .. p[2] end end
    if t:find("pet trainer", 1, true) then return "trainer:pet" end
    if t:find("weapon master", 1, true) then return "trainer:weapon" end
    if t:find("riding", 1, true) or t:find("pilot", 1, true) then return "trainer:riding" end
    if t:find("portal trainer", 1, true) then return "class:MAGE" end
    for _, c in ipairs(CLASSES) do if t:find(c, 1, true) then return "class:" .. c:upper() end end
    return "trainer:other"
end
local function vendorKind(title)
    local t = (title or ""):lower()
    for _, w in ipairs(FOOD) do if t:find(w, 1, true) then return "food" end end
    if t:find("general goods", 1, true) or t:find("general supplies", 1, true) then return "goods" end
    return "vendor"
end
-- an NPC's services, in the order the map picks the one it shows
local function servicesOf(n)
    local flags, title = n[NK.npcFlags] or 0, n[NK.subName]
    local k = {}
    if n[NK.name] == "Spirit Healer" or has(flags, NPC_FLAG.SPIRIT) then k[#k + 1] = "spirit" end
    -- the innkeeper flag also sits on mount vendors and a kennel master
    if has(flags, NPC_FLAG.INN) and (title == nil or title == "Innkeeper") then k[#k + 1] = "inn" end
    if has(flags, NPC_FLAG.BANK) then k[#k + 1] = "bank" end
    if has(flags, NPC_FLAG.AUCTION) then k[#k + 1] = "auction" end
    if has(flags, NPC_FLAG.TRAINER) then k[#k + 1] = trainerKind(title) end
    if has(flags, NPC_FLAG.BATTLEMASTER) then k[#k + 1] = "battlemaster" end
    if has(flags, NPC_FLAG.GUILD) then k[#k + 1] = "guild" end
    if has(flags, NPC_FLAG.TABARD) then k[#k + 1] = "tabard" end
    if has(flags, NPC_FLAG.STABLE) then k[#k + 1] = "stable" end
    if has(flags, NPC_FLAG.REPAIR) then k[#k + 1] = "repair" end
    if has(flags, NPC_FLAG.VENDOR) then k[#k + 1] = vendorKind(title) end
    return k
end
-- the random world chests (quest and dungeon chests are left out)
local TREASURES = { ["Battered Chest"] = true, ["Large Battered Chest"] = true, ["Tattered Chest"] = true,
                    ["Solid Chest"] = true, ["Large Solid Chest"] = true, ["Large Iron Bound Chest"] = true,
                    ["Large Mithril Bound Chest"] = true, ["Large Darkwood Chest"] = true }
local function spawnsAll(row, key, cap)
    local out = {}
    for area, coords in pairs(row and row[key] or {}) do
        local map = areaToMap[area]
        if map and map > 0 and type(coords) == "table" then
            local list = out[map] or {}
            out[map] = list
            for _, c in ipairs(coords) do
                if #list < cap and type(c) == "table" and c[1] and c[1] >= 0 then list[#list + 1] = { c[1], c[2] } end
            end
        end
    end
    return out
end
-- a holiday's NPC (its pins show only while the holiday is on): the
-- Darkmoon Faire's by its faction (1555, at both sites), others by their
-- title or name ("Smokywood Pastures", "Hallow's End Treats", "Lunar
-- Festival Vendor"), or by their quests when all of them are one event's
local NPC_EVENT_TEXT = {
    { "Darkmoon Faire", "darkmoonFaire" }, { "Smokywood Pastures", "winterVeil" }, { "Winter Veil", "winterVeil" },
    { "Hallow's End", "hallowsEnd" }, { "Lunar Festival", "lunarFestival" }, { "Midsummer", "midsummer" },
    { "Fire Festival", "midsummer" }, { "Love is in the Air", "loveIsInTheAir" }, { "Noblegarden", "noblegarden" },
    { "Children's Week", "childrensWeek" }, { "Harvest Festival", "harvestFestival" },
}

-- Everything the map's data needs, as `faction` ("Horde" or "Alliance")
-- has it: QuestieDB's dynamic corrections for that faction, then SuuUI's
-- own; the quests left out, the pins, drops, routes and places.
local function build(faction)
    local dbs = asFaction(faction)
    local quests, npcs, objects, items = dbs.quests, dbs.npcs, dbs.objects, dbs.items
    for id, fix in pairs(FIXES) do
        local q = quests[id]
        if q and fix.preSingle then q[QK.preQuestSingle] = fix.preSingle end
    end

    local nUnavailable = 0
    for id, q in pairs(quests) do
        local t = q[QK.objectivesText]
        if type(t) == "table" and #t == 1 and type(t[1]) == "string" and t[1]:match("^%s*(.-)%s*$") == UNAVAILABLE then
            quests[id] = nil
            nUnavailable = nUnavailable + 1
        end
    end

    local nSoD = 0
    for _, id in ipairs(SOD) do
        if quests[id] then
            quests[id] = nil
            nSoD = nSoD + 1
        end
    end

    local eventOf = {} -- quest -> event key
    local nEvent = 0
    for id, q in pairs(quests) do
        local name = q[QK.name]
        local e = EVENT_SORT[q[QK.zoneOrSort]]
        if not e and type(name) == "string" and ((id >= 8490 and id <= 8800 and name:find("^The %a+ Needs ") ~= nil)
            or name:find("Commendation Signets?$") ~= nil or name:find("Signets for War Supplies$") ~= nil) then
            e = "warEffort"
        end
        if e == "seasonal" then e = seasonal(id) end
        if e then eventOf[id] = e; nEvent = nEvent + 1 end
    end

    local pins = {}      -- map -> "x,y,giver" -> { x, y, giver, quests }
    local used = {}      -- quest IDs with a pin
    local giverNames = {} -- giver (an NPC's ID, an object's as a negative) -> name
    local function pin(map, x, y, qid, giver, name)
        local m = pins[map] or {}
        pins[map] = m
        local key = string.format("%.1f,%.1f,%d", x, y, giver)
        local p = m[key] or { x = x, y = y, giver = giver, quests = {} }
        m[key] = p
        p.quests[#p.quests + 1] = qid
        used[qid] = true
        if type(name) == "string" then giverNames[giver] = name end
    end

    -- who starts each quest: the quest's own givers, and every NPC or object
    -- that names it among its questStarts (corrections add to either side)
    local giversOf = {}
    local function giver(qid, kind, id)
        local g = giversOf[qid] or { {}, {} }
        giversOf[qid] = g
        for _, x in ipairs(g[kind]) do if x == id then return end end
        g[kind][#g[kind] + 1] = id
    end
    for qid, q in pairs(quests) do
        local starts = q[QK.startedBy]
        if type(starts) == "table" then
            for _, npc in ipairs(type(starts[1]) == "table" and starts[1] or {}) do giver(qid, 1, npc) end
            for _, obj in ipairs(type(starts[2]) == "table" and starts[2] or {}) do giver(qid, 2, obj) end
        end
    end
    for id, n in pairs(npcs) do
        for _, qid in ipairs(type(n[NK.questStarts]) == "table" and n[NK.questStarts] or {}) do if quests[qid] then giver(qid, 1, id) end end
    end
    for id, o in pairs(objects) do
        for _, qid in ipairs(type(o[OK.questStarts]) == "table" and o[OK.questStarts] or {}) do if quests[qid] then giver(qid, 2, id) end end
    end

    local ids = {}
    for id in pairs(quests) do ids[#ids + 1] = id end
    table.sort(ids)
    for _, qid in ipairs(ids) do
        local starts = giversOf[qid]
        if starts then
            for _, npc in ipairs(starts[1]) do
                for map, list in pairs(spawnsOf(npcs[npc], NK.spawns)) do
                    for _, c in ipairs(list) do pin(map, c[1], c[2], qid, npc, npcs[npc][NK.name]) end
                end
            end
            for _, obj in ipairs(starts[2]) do
                for map, list in pairs(spawnsOf(objects[obj], OK.spawns)) do
                    for _, c in ipairs(list) do pin(map, c[1], c[2], qid, -obj, objects[obj][OK.name]) end
                end
            end
        end
    end

    local routes = {} -- npc -> map -> { { x, y, x, y, ... }, ... }
    local nRoutes = 0
    for npc in pairs(giverNames) do
        local r = npc > 0 and npcRoutes(npcs[npc])
        if r then
            routes[npc] = r
            for _, paths in pairs(r) do nRoutes = nRoutes + #paths end
        end
    end

    local itemStarts = {} -- quest -> { item, ... }
    for qid, q in pairs(quests) do
        local starts = q[QK.startedBy]
        for _, item in ipairs(type(starts) == "table" and type(starts[3]) == "table" and starts[3] or {}) do
            itemStarts[qid] = itemStarts[qid] or {}
            table.insert(itemStarts[qid], item)
        end
    end
    for id, it in pairs(items) do
        local qid = it[IK.startQuest]
        if type(qid) == "number" and quests[qid] then
            itemStarts[qid] = itemStarts[qid] or {}
            local has = false
            for _, x in ipairs(itemStarts[qid]) do if x == id then has = true end end
            if not has then table.insert(itemStarts[qid], id) end
        end
    end
    local drops = {}      -- map -> "x,y,source,item" -> { x, y, source, item, quests }
    local itemNames = {}  -- item -> name
    local nDrops = 0
    local function dropPin(map, x, y, source, item, qid)
        local m = drops[map] or {}
        drops[map] = m
        local key = string.format("%.1f,%.1f,%d,%d", x, y, source, item)
        local p = m[key]
        if not p then p = { x = x, y = y, source = source, item = item, quests = {} }; m[key] = p; nDrops = nDrops + 1 end
        for _, q in ipairs(p.quests) do if q == qid then return end end
        p.quests[#p.quests + 1] = qid
        used[qid] = true
    end
    local dropIDs = {}
    for qid in pairs(itemStarts) do dropIDs[#dropIDs + 1] = qid end
    table.sort(dropIDs)
    for _, qid in ipairs(dropIDs) do
        for _, item in ipairs(itemStarts[qid]) do
            local it = items[item]
            local sources = it and (#(type(it[IK.npcDrops]) == "table" and it[IK.npcDrops] or {})
                + #(type(it[IK.objectDrops]) == "table" and it[IK.objectDrops] or {})) or 0
            if it and sources <= MAX_DROP_SOURCES then
                itemNames[item] = it[IK.name]
                for _, npc in ipairs(type(it[IK.npcDrops]) == "table" and it[IK.npcDrops] or {}) do
                    local n = npcs[npc]
                    for map, list in pairs(spawnsOf(n, NK.spawns, 8)) do
                        for _, c in ipairs(list) do dropPin(map, c[1], c[2], npc, item, qid) end
                        if type(n[NK.name]) == "string" then giverNames[npc] = n[NK.name] end
                    end
                end
                for _, obj in ipairs(type(it[IK.objectDrops]) == "table" and it[IK.objectDrops] or {}) do
                    local o = objects[obj]
                    for map, list in pairs(spawnsOf(o, OK.spawns, 8)) do
                        for _, c in ipairs(list) do dropPin(map, c[1], c[2], -obj, item, qid) end
                        if type(o[OK.name]) == "string" then giverNames[-obj] = o[OK.name] end
                    end
                end
            end
        end
    end

    local placeNpcs, placeObjects = {}, {} -- id -> row; name -> index
    local services, rares, mailboxes, treasures = {}, {}, {}, {}
    local function add(t, map, ...)
        t[map] = t[map] or {}
        local row = t[map]
        for _, v in ipairs({ ... }) do row[#row + 1] = v end
    end
    local npcIDs = {}
    for id in pairs(npcs) do npcIDs[#npcIDs + 1] = id end
    table.sort(npcIDs)
    local function npcEvent(n)
        if n[NK.factionID] == 1555 then return "darkmoonFaire" end
        for _, field in pairs({ n[NK.subName] or false, n[NK.name] or false }) do
            if type(field) == "string" then
                for _, t in ipairs(NPC_EVENT_TEXT) do
                    if field:find(t[1], 1, true) then return t[2] end
                end
            end
        end
        local key, any = nil, false
        for _, list in ipairs({ n[NK.questStarts], n[NK.questEnds] }) do
            for _, qid in ipairs(type(list) == "table" and list or {}) do
                if quests[qid] then
                    any = true
                    local e = eventOf[qid]
                    if not e or (key and key ~= e) then return nil end
                    key = e
                end
            end
        end
        -- (a holiday the quests don't name doesn't hide a town's vendor)
        return any and key ~= "seasonal" and key or nil
    end
    local nEventNpcs = 0

    local nServices, nRares = 0, 0
    local placeRoutes = {} -- a rare or a service NPC who walks: npc -> map -> paths
    for _, id in ipairs(npcIDs) do
        local n = npcs[id]
        local kinds = servicesOf(n)
        local rank = n[NK.rank]
        local rare = (rank == 4 and "rare") or (rank == 2 and "rareElite") or nil
        if #kinds > 0 or rare then
            -- (a rare: every spot it spawns at, up to 20 a map; a service NPC 2)
            local spawns = spawnsAll(n, NK.spawns, rare and 20 or 2)
            if next(spawns) then
                local event = npcEvent(n)
                if event then nEventNpcs = nEventNpcs + 1 end
                placeNpcs[id] = { n[NK.name], n[NK.subName], n[NK.friendlyToFaction], #kinds > 0 and table.concat(kinds, ",") or nil,
                                  rare, n[NK.minLevel], n[NK.maxLevel], event }
                for map, list in pairs(spawns) do
                    for _, c in ipairs(list) do
                        if #kinds > 0 then add(services, map, c[1], c[2], id); nServices = nServices + 1 end
                        if rare then add(rares, map, c[1], c[2], id); nRares = nRares + 1 end
                    end
                end
                -- (a rare who roams, a vendor who walks his round)
                local r = npcRoutes(n)
                if r then placeRoutes[id] = r end
            end
        end
    end
    local objIDs = {}
    for id in pairs(objects) do objIDs[#objIDs + 1] = id end
    table.sort(objIDs)
    local nMail, nChests = 0, 0
    for _, id in ipairs(objIDs) do
        local o = objects[id]
        local name = o[OK.name]
        if name == "Mailbox" then
            for map, list in pairs(spawnsAll(o, OK.spawns, 50)) do
                for _, c in ipairs(list) do
                    -- one per place: the data repeats a mailbox a step apart
                    local row, near = mailboxes[map] or {}, false
                    for i = 1, #row, 2 do
                        if math.abs(row[i] - c[1]) < 1.5 and math.abs(row[i + 1] - c[2]) < 1.5 then near = true break end
                    end
                    if not near then add(mailboxes, map, c[1], c[2]); nMail = nMail + 1 end
                end
            end
        elseif TREASURES[name] then
            for map, list in pairs(spawnsAll(o, OK.spawns, 200)) do
                for _, c in ipairs(list) do add(treasures, map, c[1], c[2], name); nChests = nChests + 1 end
            end
        end
    end

    return {
        quests = quests, ids = ids, used = used, eventOf = eventOf, pins = pins, giverNames = giverNames, routes = routes,
        drops = drops, itemNames = itemNames, placeNpcs = placeNpcs, npcIDs = npcIDs, services = services, rares = rares,
        mailboxes = mailboxes, treasures = treasures, placeRoutes = placeRoutes,
        n = { event = nEvent, unavailable = nUnavailable, sod = nSoD, routes = nRoutes, drops = nDrops, services = nServices,
              rares = nRares, mail = nMail, chests = nChests, eventNpcs = nEventNpcs },
    }
end
local H, A = build("Horde"), build("Alliance")
print(string.format("gen_quest_starts: %d quests of events", math.max(H.n.event, A.n.event)))


-- write
local function list(t)
    if type(t) ~= "table" or #t == 0 then return "nil" end
    local s = {}
    for _, v in ipairs(t) do if type(v) == "number" then s[#s + 1] = tostring(v) end end
    return #s > 0 and ("{" .. table.concat(s, ",") .. "}") or "nil"
end
local function num(v) return type(v) == "number" and string.format("%d", v) or "nil" end
local function str(v) return type(v) == "string" and string.format("%q", v) or "nil" end
local function sorted(t, cmp)
    local keys = {}
    for k in pairs(t) do keys[#keys + 1] = k end
    table.sort(keys, cmp)
    return keys
end
local function count(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end

-- Each faction's data as text, entry by entry, so the two can be compared.
-- Keyed tables: id -> the entry's text.
local function questTexts(R)
    local rows, objectives, tags, group = {}, {}, {}, {}
    for _, qid in ipairs(R.ids) do
        if R.used[qid] then
            local q = R.quests[qid]
            rows[qid] = string.format("{ %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s%s }",
                str(q[QK.name]), num(q[QK.requiredLevel]), num(q[QK.questLevel]), num(q[QK.requiredRaces]), num(q[QK.requiredClasses]),
                list(q[QK.preQuestGroup]), list(q[QK.preQuestSingle]), list(q[QK.exclusiveTo]), num(q[QK.nextQuestInChain]),
                num(q[QK.specialFlags]), num(q[QK.parentQuest]), num(q[QK.breadcrumbForQuestId]),
                list(q[QK.requiredSkill]), list(q[QK.requiredMinRep]), list(q[QK.requiredMaxRep]),
                R.eventOf[qid] and (", %q"):format(R.eventOf[qid]) or "")
            -- what each quest asks of you, for the map's tooltips (Shift on a quest pin)
            local t = q[QK.objectivesText]
            if type(t) == "table" and #t > 0 then
                local parts = {}
                for _, line in ipairs(t) do if type(line) == "string" then parts[#parts + 1] = line end end
                local text = table.concat(parts, " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", "")
                if text ~= "" then objectives[qid] = string.format("%q", text) end
            end
            -- the game's tags corrected; the quests that need a group
            if questTags[qid] then tags[qid] = string.format("%d", questTags[qid]) end
            local kind = instanceArea[q[QK.zoneOrSort]] or classicType[qid]
            if kind then group[qid] = string.format("%q", kind) end
        end
    end
    local items, givers = {}, {}
    for i, name in pairs(R.itemNames) do if type(name) == "string" then items[i] = string.format("%q", name) end end
    for g, name in pairs(R.giverNames) do givers[g] = string.format("%q", name) end
    return { quests = rows, objectives = objectives, tags = tags, group = group, items = items, givers = givers,
             routes = routeTexts(R.routes) }
end
-- Pins: map -> "x,y,giver" -> { x, y, giver, quests } (drops: "x,y,source,item")
-- The quests both factions have at a spot are shared; each one's others its own.
local function splitPins(h, a)
    local shared, onlyH, onlyA = {}, {}, {}
    local function put(t, map, key, p, quests)
        if #quests == 0 then return end
        t[map] = t[map] or {}
        local c = {}
        for k, v in pairs(p) do c[k] = v end
        c.quests = quests
        t[map][key] = c
    end
    local maps = {}
    for map in pairs(h) do maps[map] = true end
    for map in pairs(a) do maps[map] = true end
    for map in pairs(maps) do
        local keys = {}
        for key in pairs(h[map] or {}) do keys[key] = true end
        for key in pairs(a[map] or {}) do keys[key] = true end
        for key in pairs(keys) do
            local ph, pa = h[map] and h[map][key], a[map] and a[map][key]
            local inH, inA = {}, {}
            for _, q in ipairs(ph and ph.quests or {}) do inH[q] = true end
            for _, q in ipairs(pa and pa.quests or {}) do inA[q] = true end
            local both, hq, aq = {}, {}, {}
            for _, q in ipairs(ph and ph.quests or {}) do
                if inA[q] then both[#both + 1] = q else hq[#hq + 1] = q end
            end
            for _, q in ipairs(pa and pa.quests or {}) do if not inH[q] then aq[#aq + 1] = q end end
            put(shared, map, key, ph or pa, both)
            put(onlyH, map, key, ph, hq)
            put(onlyA, map, key, pa, aq)
        end
    end
    return shared, onlyH, onlyA
end
-- Keyed tables: the entries both have alike are shared; one that differs
-- goes to each faction as its own
local function splitKeyed(h, a)
    local shared, onlyH, onlyA = {}, {}, {}
    for k, v in pairs(h) do if a[k] == v then shared[k] = v else onlyH[k] = v end end
    for k, v in pairs(a) do if h[k] ~= v then onlyA[k] = v end end
    return shared, onlyH, onlyA
end
-- Flat lists per map ({ x, y, id, x, y, id, ... }, `per` values a place):
-- the places both have (as often as both have them) shared, in the Horde's
-- order; the rest each faction's own
local function cellsOf(t, per)
    local out = {}
    for map, row in pairs(t) do
        local places = {}
        for i = 1, #row, per do
            local cells = {}
            for j = 0, per - 1 do
                local v = row[i + j]
                cells[#cells + 1] = j < 2 and string.format("%.1f", v) or (type(v) == "string" and string.format("%q", v) or tostring(v))
            end
            places[#places + 1] = table.concat(cells, ",")
        end
        out[map] = places
    end
    return out
end
local function splitFlat(h, a)
    local shared, onlyH, onlyA = {}, {}, {}
    local function into(t, map, v)
        t[map] = t[map] or {}
        table.insert(t[map], v)
    end
    local maps = {}
    for map in pairs(h) do maps[map] = true end
    for map in pairs(a) do maps[map] = true end
    for map in pairs(maps) do
        local left = {} -- the Alliance's places not matched yet
        for _, v in ipairs(a[map] or {}) do left[v] = (left[v] or 0) + 1 end
        for _, v in ipairs(h[map] or {}) do
            if (left[v] or 0) > 0 then left[v] = left[v] - 1; into(shared, map, v) else into(onlyH, map, v) end
        end
        for _, v in ipairs(a[map] or {}) do
            if (left[v] or 0) > 0 then left[v] = left[v] - 1; into(onlyA, map, v) end
        end
    end
    return shared, onlyH, onlyA
end

local sources = {}
for line in read("SOURCES"):gmatch("[^\n]+") do local k, v = line:match("^(%S+)\t(.*)$"); if k then sources[k] = v end end

local o = {}
local function w(s) o[#o + 1] = s end
local function writeKeyed(t, pad)
    for _, k in ipairs(sorted(t)) do w(string.format("%s[%d] = %s,", pad, k, t[k])) end
end
-- pins: [map] = {{x,y,giver,quest,...},...} (drops: {x,y,source,item,quest,...})
local function writePins(t, drop, pad)
    local n = 0
    for _, map in ipairs(sorted(t)) do
        local rows = {}
        for _, k in ipairs(sorted(t[map])) do
            local p = t[map][k]
            rows[#rows + 1] = drop and string.format("{%.1f,%.1f,%d,%d,%s}", p.x, p.y, p.source, p.item, table.concat(p.quests, ","))
                or string.format("{%.1f,%.1f,%d,%s}", p.x, p.y, p.giver, table.concat(p.quests, ","))
            n = n + 1
        end
        w(string.format("%s[%d] = {%s},", pad, map, table.concat(rows, ",")))
    end
    return n
end
local function writeFlat(t, pad)
    local n = 0
    for _, map in ipairs(sorted(t)) do
        w(string.format("%s[%d] = {%s},", pad, map, table.concat(t[map], ",")))
        n = n + #t[map]
    end
    return n
end

-- QuestStarts: the shared tables, then each faction's own
local QH, QA = questTexts(H), questTexts(A)
local QUEST_KEYED = { "quests", "objectives", "tags", "group", "items", "givers", "routes" }
local shared, side = {}, { Horde = {}, Alliance = {} }
for _, name in ipairs(QUEST_KEYED) do
    shared[name], side.Horde[name], side.Alliance[name] = splitKeyed(QH[name], QA[name])
end
shared.maps, side.Horde.maps, side.Alliance.maps = splitPins(H.pins, A.pins)
shared.drops, side.Horde.drops, side.Alliance.drops = splitPins(H.drops, A.drops)

w("-- Data/QuestStarts.wowlua (generated by tools/gen_quest_starts.lua: do not edit)")
w("-- Where each of Forever's quests is picked up, for the world map.")
w("--   QuestieDB Forever data with its corrections, commit " .. (sources.questiedb or "?") .. " (github.com/Questie/QuestieDB, no license stated)")
if sources.pulls then w("--   and its pull requests not merged yet: " .. sources.pulls) end
w("--   fetched " .. (sources.fetched or "?") .. "; rebuild: sh tools/update_quest_starts.sh")
w("--   quests[id] = { name, minLevel, level, races (mask), classes (mask), preGroup (all), preSingle (any),")
w("--                  exclusiveTo, nextInChain, specialFlags (1 repeatable, 2 needs an event), parentQuest,")
w("--                  breadcrumbFor, requiredSkill {skillLine, value}, minRep {faction, value}, maxRep {faction, value},")
w("--                  event (shown only while it's on: \"darkmoonFaire\", \"lunarFestival\", … a holiday; \"warEffort\",")
w("--                  \"invasion\" one-off server events; \"seasonal\" some holiday) }")
w("--   tags[id] = the quest's tag where the game's is wrong (1 elite, 41 PvP, 62 raid, 81 dungeon, …; the Questie addon's")
w("--              corrections for the original game, github.com/Questie/Questie " .. (sources.questie or "?") .. ", no license stated)")
w("--   left out: quests the game marks as no longer available, and Season of Discovery's (the Questie addon's")
w("--              blacklist outside the season, same commit)")
w("--   group[id] = \"elite\", \"dungeon\" or \"raid\": a quest that needs a group, until the game has told (set in a dungeon")
w("--               or raid, or Classic's type: cMaNGOS classic-db " .. typesSource .. ", GPL-3.0); Forever's new quests only by their zone")
w("--   objectives[id] = what the quest asks (its objectives text; $N, $C, $R and $Gmale:female; as the game writes them)")
w("--   maps[uiMapID] = { { x, y, giver, questID, ... }, ... }   (x, y in percent; giver an NPC's ID, an object's negative)")
w("--   drops[uiMapID] = { { x, y, source, itemID, questID, ... }, ... }   (quests started by an item: where a mob")
w("--                    (source: an NPC's ID, an object's negative) that drops it lives)")
w("--   items[itemID] = name; givers[giver or source] = name")
w("--   entrances[uiMapID] = { { x, y, name, kind (\"dungeon\", \"raid\", \"battleground\"), faction (\"H\", \"A\" or nil), approx (true: the spot isn't known, only its area) }, ... }")
w("--   routes[npcID] = { [uiMapID] = { { x, y, x, y, ... }, ... } }   (a quest giver who walks: his paths)")
w("--   factions[\"Horde\"], factions[\"Alliance\"] = { quests, objectives, tags, group, maps, drops, items, givers, routes }:")
w("--              what only that faction has, or has otherwise (QuestieDB's dynamic corrections: a chain, a giver, the")
w("--              holidays' givers). The tables above hold what both have alike; a quest whose row or text differs is")
w("--              in each faction's tables instead; a pin's quests only one faction has are in its maps (or drops) at the")
w("--              same spot and giver. Core/FactionData merges the player's into the tables above once they're built.")
w("")
w("--- quests[id] and entrances' rows are mixed lists (see above): unknown[], read by Units/WorldMap/Rows")
w("export type QuestStartsFaction = {")
w("    quests: { [number]: unknown[] },")
w("    objectives: { [number]: string },")
w("    tags: { [number]: number },")
w("    group: { [number]: string },")
w("    maps: { [number]: number[][] },")
w("    drops: { [number]: number[][] },")
w("    items: { [number]: string },")
w("    givers: { [number]: string },")
w("    routes: { [number]: { [number]: number[][] } },")
w("}")
w("export type QuestStarts = {")
w("    quests: { [number]: unknown[] },")
w("    objectives: { [number]: string },")
w("    tags: { [number]: number },")
w("    group: { [number]: string },")
w("    maps: { [number]: number[][] },")
w("    drops: { [number]: number[][] },")
w("    items: { [number]: string },")
w("    givers: { [number]: string },")
w("    entrances: { [number]: unknown[][] },")
w("    routes: { [number]: { [number]: number[][] } },")
w("    factions: { [string]: QuestStartsFaction },")
w("}")
w("")
w("export local questStarts: QuestStarts = { quests = {")
writeKeyed(shared.quests, "    ")
w("}, objectives = {")
writeKeyed(shared.objectives, "    ")
w("}, tags = {")
writeKeyed(shared.tags, "    ")
w("}, group = {")
writeKeyed(shared.group, "    ")
w("}, maps = {")
local total = writePins(shared.maps, false, "    ")
w("}, drops = {")
local nDrops = writePins(shared.drops, true, "    ")
w("}, items = {")
writeKeyed(shared.items, "    ")
w("}, givers = {")
writeKeyed(shared.givers, "    ")
w("}, entrances = {")
local nEntrances = 0
for _, map in ipairs(sorted(entrances)) do
    table.sort(entrances[map], function(a, b) return a.name < b.name end)
    local rows = {}
    for _, e in ipairs(entrances[map]) do
        rows[#rows + 1] = string.format("{%.1f,%.1f,%q,%q%s%s}", e.x, e.y, e.name, e.kind,
            (e.faction or e.approx) and (",%s"):format(e.faction and ("%q"):format(e.faction) or "nil") or "",
            e.approx and ",true" or "")
        nEntrances = nEntrances + 1
    end
    w(string.format("    [%d] = {%s},", map, table.concat(rows, ",")))
end
w("}, routes = {")
writeKeyed(shared.routes, "    ")
local sideCounts = {}
w("}, factions = {")
for _, faction in ipairs({ "Horde", "Alliance" }) do
    local t = side[faction]
    local c = {}
    sideCounts[faction] = c
    w(string.format("    %s = { quests = {", faction))
    writeKeyed(t.quests, "        ")
    w("    }, objectives = {")
    writeKeyed(t.objectives, "        ")
    w("    }, tags = {")
    writeKeyed(t.tags, "        ")
    w("    }, group = {")
    writeKeyed(t.group, "        ")
    w("    }, maps = {")
    c.pins = writePins(t.maps, false, "        ")
    w("    }, drops = {")
    c.drops = writePins(t.drops, true, "        ")
    w("    }, items = {")
    writeKeyed(t.items, "        ")
    w("    }, givers = {")
    writeKeyed(t.givers, "        ")
    w("    }, routes = {")
    writeKeyed(t.routes, "        ")
    w("    } },")
    for _, name in ipairs(QUEST_KEYED) do c[name] = count(t[name]) end
end
w("} }")
w("")
local f = assert(io.open(out, "wb"))
f:write(table.concat(o, "\n"))
f:close()

-- MapPlaces.wowlua: the same split
local function placeTexts(R)
    local npcs = {}
    for id, r in pairs(R.placeNpcs) do
        npcs[id] = string.format("{ %s, %s, %s, %s, %s, %s, %s%s }", str(r[1]), str(r[2]), str(r[3]), str(r[4]), str(r[5]), num(r[6]), num(r[7]),
            r[8] and (", %q"):format(r[8]) or "")
    end
    return { npcs = npcs, routes = routeTexts(R.placeRoutes), services = cellsOf(R.services, 3), rares = cellsOf(R.rares, 3),
             mailboxes = cellsOf(R.mailboxes, 2), treasures = cellsOf(R.treasures, 3) }
end
local PH, PA = placeTexts(H), placeTexts(A)
local pShared, pSide = {}, { Horde = {}, Alliance = {} }
for _, name in ipairs({ "npcs", "routes" }) do
    pShared[name], pSide.Horde[name], pSide.Alliance[name] = splitKeyed(PH[name], PA[name])
end
local PLACE_FLAT = { "services", "rares", "mailboxes", "treasures" }
for _, name in ipairs(PLACE_FLAT) do
    pShared[name], pSide.Horde[name], pSide.Alliance[name] = splitFlat(PH[name], PA[name])
end

o = {}
w("-- Data/MapPlaces.wowlua (generated by tools/gen_quest_starts.lua: do not edit)")
w("-- The world map's other pins: town services, mailboxes, rares, treasure chests.")
w("--   QuestieDB Forever data with its corrections, commit " .. (sources.questiedb or "?") .. " (github.com/Questie/QuestieDB, no license stated)")
if sources.pulls then w("--   and its pull requests not merged yet: " .. sources.pulls) end
w("--   fetched " .. (sources.fetched or "?") .. "; rebuild: sh tools/update_quest_starts.sh")
w("--   npcs[id] = { name, title, friendly (\"A\", \"H\", \"AH\" or nil), services (\"inn,repair,...\" in the")
w("--               order the map picks the one it shows), rank (\"rare\" or \"rareElite\"), minLevel, maxLevel,")
w("--               event (a holiday's NPC, shown only while it's on: \"darkmoonFaire\", \"winterVeil\", …) }")
w("--     services: spirit, inn, bank, auction, class:WARRIOR, trainer:alchemy (a profession, or :weapon,")
w("--               :riding, :pet, :other), battlemaster,")
w("--               guild, tabard, stable, repair, food, goods, vendor")
w("--   services[uiMapID], rares[uiMapID] = { x, y, npcID, x, y, npcID, ... }   (x, y in percent)")
w("--   mailboxes[uiMapID] = { x, y, x, y, ... }; treasures[uiMapID] = { x, y, name, ... }")
w("--   routes[npcID] = { [uiMapID] = { { x, y, x, y, ... }, ... } }   (a rare or a service NPC who walks: his paths)")
w("--   factions[\"Horde\"], factions[\"Alliance\"] = { npcs, services, rares, mailboxes, treasures, routes }: what")
w("--              only that faction has (QuestieDB's dynamic corrections: a holiday NPC's spots); an NPC whose row")
w("--              differs is in each faction's npcs instead. Core/FactionData adds the player's to the tables above.")
w("")
w("--- npcs[id] and treasures' lists are mixed (see above): unknown[], read by Units/WorldMap/Rows")
w("export type MapPlacesFaction = {")
w("    npcs: { [number]: unknown[] },")
w("    services: { [number]: number[] },")
w("    rares: { [number]: number[] },")
w("    mailboxes: { [number]: number[] },")
w("    treasures: { [number]: unknown[] },")
w("    routes: { [number]: { [number]: number[][] } },")
w("}")
w("export type MapPlaces = {")
w("    npcs: { [number]: unknown[] },")
w("    services: { [number]: number[] },")
w("    rares: { [number]: number[] },")
w("    mailboxes: { [number]: number[] },")
w("    treasures: { [number]: unknown[] },")
w("    routes: { [number]: { [number]: number[][] } },")
w("    factions: { [string]: MapPlacesFaction },")
w("}")
w("")
w("export local mapPlaces: MapPlaces = { npcs = {")
writeKeyed(pShared.npcs, "    ")
local pCounts = {}
for _, name in ipairs(PLACE_FLAT) do
    w("}, " .. name .. " = {")
    pCounts[name] = writeFlat(pShared[name], "    ")
end
w("}, routes = {")
writeKeyed(pShared.routes, "    ")
local pSideCounts = {}
w("}, factions = {")
for _, faction in ipairs({ "Horde", "Alliance" }) do
    local t = pSide[faction]
    local c = { npcs = count(t.npcs), routes = count(t.routes) }
    pSideCounts[faction] = c
    w(string.format("    %s = { npcs = {", faction))
    writeKeyed(t.npcs, "        ")
    for _, name in ipairs(PLACE_FLAT) do
        w("    }, " .. name .. " = {")
        c[name] = writeFlat(t[name], "        ")
    end
    w("    }, routes = {")
    writeKeyed(t.routes, "        ")
    w("    } },")
end
w("} }")
w("")
f = assert(io.open(placesOut, "wb"))
f:write(table.concat(o, "\n"))
f:close()

local function sideLine(c, names)
    local parts = {}
    for _, name in ipairs(names) do parts[#parts + 1] = string.format("%d %s", c[name], name) end
    return table.concat(parts, ", ")
end
print(string.format("gen_quest_starts: both factions alike: %d quests (%d with objectives, %d tags corrected, %d for a group; left out: %d no longer available, %d of Season of Discovery), %d pins on %d maps, %d entrances, %d drop pins, %d routes of %d givers -> %s",
    count(shared.quests), count(shared.objectives), count(shared.tags), count(shared.group), H.n.unavailable, H.n.sod, total,
    count(shared.maps), nEntrances, nDrops, math.max(H.n.routes, A.n.routes), count(shared.routes), out))
for _, faction in ipairs({ "Horde", "Alliance" }) do
    print(string.format("gen_quest_starts:   the %s's own: %s", faction,
        sideLine(sideCounts[faction], { "quests", "objectives", "tags", "group", "pins", "drops", "items", "givers", "routes" })))
end
print(string.format("gen_quest_starts: %d service spawns, %d rare spawns, %d mailboxes, %d chest spawns, %d holiday NPCs, %d walking rares and service NPCs -> %s",
    pCounts.services, pCounts.rares, pCounts.mailboxes, pCounts.treasures, math.max(H.n.eventNpcs, A.n.eventNpcs), count(pShared.routes), placesOut))
for _, faction in ipairs({ "Horde", "Alliance" }) do
    print(string.format("gen_quest_starts:   the %s's own: %s", faction,
        sideLine(pSideCounts[faction], { "npcs", "services", "rares", "mailboxes", "treasures", "routes" })))
end
-- Writs.wowlua: each "Craftsman's Writ: <item>" (WoW Forever's crafting
-- orders) and the quest it starts: the item's startQuest, else the quest
-- that names the item among its starters. Only the colon's writs: the old
-- "Craftsman's Writ - <item>" ones are another thing.
local WRIT_PREFIX = "Craftsman's Writ: "
local writs = {}
local writStarters = {}
for qid, q in pairs(quests) do
    local starts = q[QK.startedBy]
    for _, item in ipairs(type(starts) == "table" and type(starts[3]) == "table" and starts[3] or {}) do
        writStarters[item] = writStarters[item] or qid
    end
end
for id, it in pairs(items) do
    local name = it[IK.name]
    if type(name) == "string" and name:sub(1, #WRIT_PREFIX) == WRIT_PREFIX then
        local qid = it[IK.startQuest]
        if not (type(qid) == "number" and quests[qid]) then qid = writStarters[id] end
        if qid then writs[id] = qid
        else io.stderr:write("gen_quest_starts: writ ", id, " (", name, ") starts no quest\n") end
    end
end
o = {}
w("-- Data/Writs.wowlua (generated by tools/gen_quest_starts.lua: do not edit)")
w("-- The quest each \"Craftsman's Writ: <item>\" starts (WoW Forever's crafting orders, done once per character).")
w("--   QuestieDB Forever data with its corrections, commit " .. (sources.questiedb or "?") .. " (github.com/Questie/QuestieDB, no license stated)")
if sources.pulls then w("--   and its pull requests not merged yet: " .. sources.pulls) end
w("--   fetched " .. (sources.fetched or "?") .. "; rebuild: sh tools/update_quest_starts.sh")
w("--   writs[itemID] = questID")
w("")
w("export local writs: { [number]: number } = {")
writeKeyed(writs, "    ")
w("}")
w("")
f = assert(io.open(writsOut, "wb"))
f:write(table.concat(o, "\n"))
f:close()
print(string.format("gen_quest_starts: %d writs -> %s", count(writs), writsOut))
-- both tables built on first use, in steps (tools/lazy_data.py)
assert(os.execute(string.format("python3 -I tools/lazy_data.py %q %q", out, placesOut)))
