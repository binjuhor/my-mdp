-- {"order":1,"file":"","version":0,"arguments":["NctLink"]}
local link = nil
if type(mympd_arguments) == "table" then
    for k, v in pairs(mympd_arguments) do
        if v and tostring(v) ~= "" then
            link = tostring(v)
            break
        end
    end
elseif type(arguments) == "table" then
    for k, v in pairs(arguments) do
        if v and tostring(v) ~= "" then
            link = tostring(v)
            break
        end
    end
end

if not link or link == "" then return "Chưa nhập link Nhaccuatui!" end

local encoded = link:gsub("([^%w%-_%.~])", function(c)
    return string.format("%%%02X", string.byte(c))
end)

local uris_to_add = {}

-- Nếu là link Playlist (/playlist/ hoặc /me/create/), gọi /tracks lấy danh sách toàn bộ bài hát
if link:find("/playlist/") or link:find("/me/create/") then
    local cmd = string.format('curl -s "http://nct-proxy:5000/tracks?url=%s"', encoded)
    local handle = io.popen(cmd)
    local raw_json = handle and handle:read("*a") or ""
    if handle then handle:close() end

    for uri in raw_json:gmatch('"(http://nct%-proxy:5000/stream%?url=[^"]+)"') do
        table.insert(uris_to_add, uri)
    end

    if #uris_to_add == 0 then
        return "Không lấy được danh sách bài từ playlist! Chi tiết: " .. raw_json
    end
else
    table.insert(uris_to_add, "http://nct-proxy:5000/stream?url=" .. encoded)
end

local rc, res = mympd.api("MYMPD_API_QUEUE_APPEND_URIS", {
    uris = uris_to_add,
    play = true
})

if rc ~= 0 then
    return "Lỗi MPD: " .. tostring(type(res) == "table" and (res.message or json.encode(res)) or res)
end
return string.format("Đã thêm %d bài từ Nhaccuatui vào Queue!", #uris_to_add)
