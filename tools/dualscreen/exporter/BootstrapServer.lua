-- Read-only server-side exporter. Requires a compatible BG3 Script Extender.
-- Run in a dedicated server Lua mod or load in a server console for development.
-- Never retain engine userdata across callbacks; export only primitive values.
local path = "ThorCompanion/"
local last = 0
local sequence = 0
local session = nil
local function get(fn, fallback)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return fallback
end
local function nameOf(entity, fallback)
    return get(function() return tostring(entity.DisplayName.Name:Get()) end, fallback)
end
local function stringOrNil(value)
    if value == nil then return nil end
    return tostring(value)
end
local function snapshot(token)
    local id = Osi.GetHostCharacter()
    if not id or id == "" then return nil end
    local e = Ext.Entity.Get(id)
    if not e then return nil end
    local s = {schema_version = 1, session = token, sequence = sequence,
        source = "bg3se-host", character = {id = tostring(id), name = nameOf(e, "Host character")},
        spells = {}, resources = {}, inventory = {}}
    s.character.hp = get(function() return e.Health.Hp end)
    s.character.max_hp = get(function() return e.Health.MaxHp end)
    local ok = pcall(function()
        local seen = {}
        for _, spell in ipairs(e.SpellBook.Spells) do
            local prototype = get(function() return tostring(spell.Id.Prototype) end)
            if not prototype or prototype == "" then
                prototype = get(function() return tostring(spell.Id.OriginatorPrototype) end)
            end
            if prototype and prototype ~= "" and not seen[prototype] then
                seen[prototype] = true
                s.spells[#s.spells + 1] = {id = prototype}
            end
            if #s.spells >= 1024 then break end
        end
    end)
    if not ok then return nil end
    pcall(function()
        for guid, entries in pairs(e.ActionResources.Resources) do
            for _, resource in ipairs(entries) do
                if #s.resources >= 512 then return end
                local idText = tostring(guid)
                local name = get(function()
                    return tostring(Ext.StaticData.Get(idText, "ActionResource").Name)
                end, idText)
                s.resources[#s.resources + 1] = {id = idText, name = name,
                    amount = resource.Amount, max = resource.MaxAmount, level = resource.Level}
            end
        end
    end)
    pcall(function()
        local inv = Ext.Entity.Get(e.InventoryOwner.PrimaryInventory)
        for slot, item in pairs(inv.InventoryContainer.Items) do
            if #s.inventory >= 512 then break end
            local entity = Ext.Entity.Get(item.Item)
            if entity then
                s.inventory[#s.inventory + 1] = {
                    id = tostring(slot), name = nameOf(entity, "Unknown item")}
            end
        end
    end)
    -- Empty Lua tables can encode as objects; Android requires a spell array.
    -- Use a JSON post-process only for these three explicitly empty collections.
    local json = Ext.Json.Stringify(s)
    for _, field in ipairs({"spells", "resources", "inventory"}) do
        if #s[field] == 0 then
            json = json:gsub('("' .. field .. '"%s*:%s*){%s*}', '%1[]')
        end
    end
    return json
end

Ext.Events.Tick:Subscribe(function()
    local now = Ext.Timer.MonotonicTime()
    if now - last < 1000 then return end
    last = now
    local ok, request = pcall(function()
        local raw = Ext.IO.LoadFile(path .. "request.json")
        if not raw then return nil end
        return Ext.Json.Parse(raw)
    end)
    if not ok or type(request) ~= "table" or request.schema_version ~= 1
        or type(request.session) ~= "string" or #request.session ~= 36 then return end
    if session ~= request.session then session = request.session; sequence = 0 end
    sequence = sequence + 1
    local success, json = pcall(snapshot, session)
    if success and json then
        pcall(Ext.IO.SaveFile, path .. "state.json", json)
    end
end)
print("[ThorCompanion] Read-only host-character exporter registered")
