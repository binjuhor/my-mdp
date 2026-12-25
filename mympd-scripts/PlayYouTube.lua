-- {"order":1,"file":"","version":0,"arguments":["YoutubeLink"]}
local link = nil
if type(mympd_arguments) == "table" then
    link = mympd_arguments.YoutubeLink or mympd_arguments["YoutubeLink"] or mympd_arguments[1]
elseif type(arguments) == "table" then
    link = arguments.YoutubeLink or arguments["YoutubeLink"] or arguments[1]
end

if not link or link == "" then return "Chưa nhận được link!" end

local cmd = string.format('mkdir -p /var/lib/mpd/music/youtube && yt-dlp --extractor-args "youtube:player-client=default,-tv,web_safari,web_embedded" -f "bestaudio[ext=m4a]/bestaudio/best" --no-playlist -o "/var/lib/mpd/music/youtube/%%(id)s.%%(ext)s" --print after_move:filepath "%s" 2>&1 && chmod -R 755 /var/lib/mpd/music/youtube', link)
local handle = io.popen(cmd)
local output = handle and handle:read("*a") or ""
if handle then handle:close() end

local filepath = output:match("(/var/lib/mpd/music/[^\r\n]+)")
if filepath then
    local rel_path = filepath:gsub("^/var/lib/mpd/music/", "")
    
    mympd.api("MYMPD_API_DATABASE_UPDATE", { uri = "youtube" })
    os.execute("sleep 3")
    
    local rc, res = mympd.api("MYMPD_API_QUEUE_APPEND_URIS", {
        uris = { rel_path },
        play = true
    })
    
    if rc ~= 0 then
        return "Lỗi MPD: " .. tostring(type(res) == "table" and (res.message or json.encode(res)) or res)
    end
    return "Đã thêm vào Queue và phát: " .. rel_path
else
    return "Lỗi yt-dlp: " .. tostring(output)
end
