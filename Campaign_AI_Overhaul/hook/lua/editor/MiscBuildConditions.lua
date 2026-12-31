----------------------------------------------------------------------------
--
--  File     :  /lua/MiscBuildConditions.lua
--  Author(s): Dru Staltman, John Comes
--
--  Summary  : Generic AI Platoon Build Conditions
--             Build conditions always return true or false
--
--  Copyright © 2005 Gas Powered Games, Inc.  All rights reserved.
----------------------------------------------------------------------------

-- [DESYNC-FIX Z6] Детерминированный поиск собственной копии мода по префиксу uid.
-- Почему: __active_mods — массив в порядке загрузки модов, а этот порядок у
-- клиентов различается. При двух копиях "первый break" мог выбрать разные
-- копии. Выбираем максимальную ЧИСЛОВУЮ версию (поле version, иначе хвост uid),
-- при равенстве — максимальный uid строкой: одинаково на всех клиентах.
-- См. REPORT.md §4.1. ВНИМАНИЕ: лексикографический max uid выбирать нельзя
-- (_9 > _50, _99 > _126 строково).
local function ResolveSelfMod(prefix, logTag)
    local active = __active_mods
    if type(active) ~= "table" then return nil end
    local best, bestVer, copies = nil, -1, 0
    local plen = string.len(prefix)
    for i = 1, table.getn(active) do
        local m = active[i]
        if type(m) == "table" and type(m.uid) == "string" then
            local low = string.lower(m.uid)
            local head = low:sub(1, plen)
            local boundary = (low:sub(plen + 1, plen + 1) == "_" or string.len(low) == plen)
            if head == prefix and boundary then
                copies = copies + 1
                local ver = tonumber(m.version) or 0
                if ver == 0 then
                    local s = string.find(low, "_%d+$")
                    if s then ver = tonumber(low:sub(s + 1)) or 0 end
                end
                if not best or ver > bestVer
                    or (ver == bestVer and low > string.lower(best.uid)) then
                    best, bestVer = m, ver
                end
            end
        end
    end
    if copies > 1 then
        WARN((logTag or "desync-fix") .. ": " .. copies .. " copies of the mod are enabled; using "
            .. tostring(best.uid) .. " v" .. tostring(bestVer) .. " - remove the old mod folder")
    end
    return best
end


local selfMod = ResolveSelfMod('campaign_ai_overhaul', 'Coop AI')
local CoopRandom = selfMod and import(selfMod.location .. '/lua/CoopRandom.lua') or false

local AIUtils = import("/lua/ai/aiutilities.lua")


---@param aiBrain AIBrain unused
---@return boolean
function True(aiBrain)
    return true
end

---@param aiBrain AIBrain unused
---@return boolean
function False(aiBrain)
    return false
end

---@param aiBrain AIBrain unused
---@param higherThan number
---@param lowerThan number
---@param minNumber number
---@param maxNumber number
---@return true | nil
function RandomNumber(aiBrain, higherThan, lowerThan, minNumber, maxNumber)
    local num = CoopRandom.Int(minNumber, maxNumber)
	return higherThan < num and lowerThan > num
end

---@param aiBrain AIBrain
---@param layerPref string
---@return true | nil
function IsAIBrainLayerPref(aiBrain, layerPref)
	return layerPref == aiBrain.LayerPref
end

---@param aiBrain AIBrain unused
---@param num number
---@return true | nil
function MissionNumber(aiBrain, num)
	return ScenarioInfo.MissionNumber and ScenarioInfo.MissionNumber == num
end

---@param aiBrain AIBrain unused
---@param num number
---@return true | nil
function MissionNumberGreaterOrEqual(aiBrain, num)
	return ScenarioInfo.MissionNumber and ScenarioInfo.MissionNumber >= num
end

---@param aiBrain AIBrain unused
---@param num number
---@return true | nil
function MissionNumberLessOrEqual(aiBrain, num)
	return ScenarioInfo.MissionNumber and ScenarioInfo.MissionNumber <= num
end

---@param aiBrain AIBrain unused
---@param varName string
---@return true | nil
function CheckScenarioInfoVarTable(aiBrain, varName)
    if ScenarioInfo.VarTable[varName] then
        return true
    end
end

---@param aiBrain AIBrain unused
---@param varName string
---@return boolean
function CheckScenarioInfoVarTableFalse(aiBrain, varName)
    return not ScenarioInfo.VarTable[varName]
end

---@param aiBrain AIBrain unused
---@param diffLevel number
---@return true | nil
function DifficultyEqual(aiBrain, diffLevel)
	return ScenarioInfo.Options.Difficulty and ScenarioInfo.Options.Difficulty == diffLevel
end

---@param aiBrain AIBrain unused
---@param diffLevel number
---@return true | nil
function DifficultyGreaterOrEqual(aiBrain, diffLevel)
	return ScenarioInfo.Options.Difficulty and ScenarioInfo.Options.Difficulty >= diffLevel
end

---@param aiBrain AIBrain unused
---@param diffLevel number
---@return true | nil
function DifficultyLessOrEqual(aiBrain, diffLevel)
	return ScenarioInfo.Options.Difficulty and ScenarioInfo.Options.Difficulty <= diffLevel
end

---@param aiBrain AIBrain
---@param num number
---@return true | nil
function GreaterThanGameTime(aiBrain, num)
    local Time = GetGameTimeSeconds()
    if aiBrain.CheatEnabled then
        Time = Time * 2
    end
	return num < Time
end

---@param aiBrain AIBrain unused
---@param sizeX number
---@param sizeZ number
---@return true | nil
function MapGreaterThan(aiBrain, sizeX, sizeZ)
    local mapSizeX, mapSizeZ = GetMapSize()
	return mapSizeX > sizeX or mapSizeZ > sizeZ
end

---@param aiBrain AIBrain unused
---@param sizeX number
---@param sizeZ number
---@return true | nil
function MapLessThan(aiBrain, sizeX, sizeZ)
    local mapSizeX, mapSizeZ = GetMapSize()
	return mapSizeX < sizeX and mapSizeZ < sizeZ
end

-- unused imports kept for mod support
local Utils = import("/lua/utilities.lua")
