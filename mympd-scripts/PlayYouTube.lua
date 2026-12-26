-- {"order":1,"file":"","version":0,"arguments":["YoutubeLink"]}
-- Optional argument for other clients: Play = "0" only adds the song to the queue.
local MUSIC_DIR = "/var/lib/mpd/music/"
local HOSTS = {
    ["youtube.com"] = true, ["www.youtube.com"] = true, ["m.youtube.com"] = true,
    ["music.youtube.com"] = true, ["youtu.be"] = true,
}

local AUDIO = { m4a = true, opus = true, ogg = true, mp3 = true, aac = true, flac = true }

local function fail(message)
    error(message, 0)
end

-- Only the video ID is taken from the link. Nothing else the user typed may
-- reach the shell command below.
local function video_id(link)
    local host, path = link:match("^%s*https?://([%w%.%-]+)/(%S*)%s*$")
    if not host or not HOSTS[host:lower()] then return nil end
    local id
    if host:lower() == "youtu.be" then
        id = path:match("^([%w_%-]+)")
    else
        id = path:match("^watch%?v=([%w_%-]+)") or path:match("^watch%?.*&v=([%w_%-]+)")
            or path:match("^shorts/([%w_%-]+)") or path:match("^live/([%w_%-]+)")
            or path:match("^embed/([%w_%-]+)")
    end
    return id and #id == 11 and id or nil
end

local function run(command)
    local handle = io.popen(command)
    local output = handle and handle:read("*a") or ""
    if handle then handle:close() end
    return output
end

local function find_download(id)
    local files = run("ls -1 " .. MUSIC_DIR .. "youtube/" .. id .. ".* 2>/dev/null")
    -- An interrupted download can leave a thumbnail or a partial file behind.
    for file, extension in files:gmatch("(youtube/[%w_%-]+%.(%w+))\n") do
        if AUDIO[extension] then return file end
    end
end

local id = video_id(mympd_arguments.YoutubeLink or "")
if not id then
    fail("This is not a link to a YouTube video.")
end

local file = find_download(id)
if not file then
    local output = run("mkdir -p " .. MUSIC_DIR .. "youtube && yt-dlp"
        .. ' --extractor-args "youtube:player-client=default,-tv,web_safari,web_embedded"'
        .. ' -f "bestaudio[ext=m4a]/bestaudio/best" -x --no-playlist --no-progress'
        .. " --embed-metadata --embed-thumbnail --convert-thumbnails jpg"
        .. ' -o "' .. MUSIC_DIR .. 'youtube/%(id)s.%(ext)s"'
        .. ' -- "https://www.youtube.com/watch?v=' .. id .. '" 2>&1')
    file = find_download(id)
    if not file then
        fail("YouTube download failed. " .. (output:match("ERROR: ([^\n]+)") or output:sub(-300)))
    end
    os.execute("chmod 644 " .. MUSIC_DIR .. file)
end

-- MPD accepts the file only after its database update has finished.
mympd.api("MYMPD_API_DATABASE_UPDATE", { uri = "youtube" })
local rc, res
for _ = 1, 15 do
    os.execute("sleep 1")
    rc, res = mympd.api("MYMPD_API_QUEUE_APPEND_URIS", {
        uris = { file },
        play = mympd_arguments.Play ~= "0",
    })
    if rc == 0 then
        return "Added 1 song from YouTube."
    end
end
fail("The song was downloaded, but MPD could not add it: " .. tostring(type(res) == "table" and res.message or res))
