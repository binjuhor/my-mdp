-- {"order":1,"file":"","version":0,"arguments":["NctLink"]}
-- Optional argument for other clients: Play = "0" only adds the songs to the queue.
local PROXY = "http://nct-proxy:5000"

local function fail(message)
    error(message, 0)
end

local link = (mympd_arguments.NctLink or ""):match("^%s*(%S+)%s*$") or ""
local host = (link:match("^https?://([%w%.%-]+)/") or ""):lower()
if not (host == "nct.vn" or host:match("%.nct%.vn$") or host == "nhaccuatui.com" or host:match("%.nhaccuatui%.com$")) then
    fail("This is not a NhacCuaTui link.")
end

-- Percent-encoded text has no characters that are special to the shell.
local encoded = link:gsub("([^%w%-_%.~])", function(c)
    return string.format("%%%02X", string.byte(c))
end)

-- Returns the reply, or nil if the proxy could not find the music.
local function ask_proxy(path)
    local handle = io.popen('curl -sf --max-time 60 "' .. PROXY .. path .. "?url=" .. encoded .. '" && echo OK')
    local reply = handle and handle:read("*a") or ""
    if handle then handle:close() end
    return reply:match("^(.*)OK\n$")
end

local uris = {}
if link:find("/playlist/", 1, true) or link:find("/me/create/", 1, true) then
    for uri in (ask_proxy("/tracks") or ""):gmatch('"(http://nct%-proxy:5000/stream%?url=[^"]+)"') do
        table.insert(uris, uri)
    end
    if #uris == 0 then
        fail("No songs found in this NhacCuaTui playlist. It may be private, or the NCT token may have expired.")
    end
else
    if not ask_proxy("/resolve") then
        fail("This NhacCuaTui song is not available. It may be removed, or the NCT token may have expired.")
    end
    table.insert(uris, PROXY .. "/stream?url=" .. encoded)
end

local rc, res = mympd.api("MYMPD_API_QUEUE_APPEND_URIS", {
    uris = uris,
    play = mympd_arguments.Play ~= "0",
})
if rc ~= 0 then
    fail("MPD could not add the music: " .. tostring(type(res) == "table" and res.message or res))
end
return string.format("Added %d %s from NhacCuaTui.", #uris, #uris == 1 and "song" or "songs")
