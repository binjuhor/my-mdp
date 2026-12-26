---
phase: 3
title: Add music by link
status: completed
priority: P1
dependencies:
  - 2
---

# Phase 3: Add music by link

## Overview

One box that accepts an NCT or YouTube link. Fixes the script injection first, because this feature makes that path easy to reach.

## API

`MYMPD_API_SCRIPT_EXECUTE` with `{"script": "PlayNCT", "arguments": {"NctLink": "<url>"}}`, or `PlayYouTube` with `YoutubeLink`. The myMPD UI ignores the direct response and shows results from `notify` events; confirm how script return messages arrive.

## Related code files

- Create: `web/src/features/add-link/`
- Modify: `mympd-scripts/PlayYouTube.lua`, `mympd-scripts/PlayNCT.lua`, `Dockerfile` (only if tagging needs an extra package), `README.md`

## Implementation steps

1. **Fix the injection in `PlayYouTube.lua`.** Accept only `https://` links on known YouTube hosts, single-quote the argument with proper escaping, and pass `--` before it. UI validation is not a substitute.
2. Save title, artist and cover in downloads: `--embed-metadata --embed-thumbnail`. Check that MPD reads the resulting m4a tags and that covers appear.
3. Detect the provider from the link's hostname. Reject anything else with a clear message.
4. Show progress: YouTube downloads can take a while. Show "working" until the script's `notify` event or an `update_queue` event, with a timeout message.
5. Script messages are in Vietnamese, for example `Lỗi yt-dlp: ...`. Change them to English in both Lua scripts. In the UI, show a short message with expandable details.
6. Offer a "Paste" button where the clipboard API is available (HTTPS only), with normal pasting as the fallback.

Existing untagged YouTube files stay as they are; re-tagging them is a separate, optional task.

## Success criteria

- [x] A link containing `$(touch /tmp/pwned)`, quotes or backticks is rejected, and no file is created
- [x] A link starting with `-` is never treated as a `yt-dlp` option
- [x] NCT song, NCT playlist and YouTube links each play
- [x] A new YouTube download shows its real title, artist and cover
- [x] An invalid or expired link shows a readable error

## Risks

- **Installed scripts are copies.** `mympd-data/scripts/` must be updated using README step 7. Compare with the tracked version first, so edits made in the myMPD UI aren't lost.
- **Any user can still create scripts through the API.** This is already documented in the README. It is accepted while all users are trusted, and must be revisited before adding less-trusted users.
