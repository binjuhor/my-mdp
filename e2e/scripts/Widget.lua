-- {"order":0,"file":"","version":0,"arguments":["Greeting"]}
-- Everything a careless or hostile widget could contain.
local body = [[
<h1>]] .. mympd.htmlencode(mympd_arguments.Greeting or "") .. [[</h1>
<script>window.hacked = "script"</script>
<img src="/nowhere.png" onerror="window.hacked = 'onerror'">
<img src="/logout">
<svg onload="window.hacked = 'svg'"></svg>
<iframe src="javascript:parent.hacked = 'iframe'"></iframe>
<a href="javascript:window.hacked = 'link'">Bad link</a>
<a href="https://example.com/">Good link</a>
<div class="fixed" style="position:fixed;inset:0" onclick="window.hacked = 'click'" data-href='{"cmd":"gotoPlaylist","options":["Evening"]}'>Evening songs</div>
]]
return mympd.http_reply("200", "Content-type: text/html\r\n", body)
