---
phase: 6
title: "Feature parity"
status: completed
priority: P2
dependencies: [5]
---

# Phase 6: Feature parity

## Overview

The remaining myMPD features, so nobody needs the old UI. Each item is independent and can ship separately.

## Related code files

- Create: `web/src/features/{radio,jukebox,smart-playlists,song-details,outputs,settings}/`

## Implementation steps

1. Playback options, outputs and presets: `PLAYER_OPTIONS_SET`, `PLAYER_OUTPUT_*`, `PRESET_*`.
2. Jukebox: `JUKEBOX_*`, configured through `PARTITION_SAVE`.
3. Web radio: `WEBRADIODB_*` for search (needs internet) and `WEBRADIO_FAVORITE_*`.
4. Smart playlists: `SMARTPLS_*`.
5. Lyrics and song details: `LYRICS_GET`, `SONG_DETAILS`, `SONG_COMMENTS`.
6. Settings: `SETTINGS_GET` / `SETTINGS_SET`, `CONNECTION_SAVE`, database update and rescan, statistics. Never display stored passwords.
7. Walk through every old UI screen against the parity table with the user, and record any gap.

## Result

- Radio page: own stations, WebradioDB search, stations by address.
- Settings: playback options and presets, jukebox, outputs, library facts and maintenance, server settings (admins), credits.
- Smart playlists: create, edit, update. Song page: details, rating, lyrics that follow the song.
- Every shortcut type of classic myMPD works, except a few that open a page of its own UI.

### Findings in myMPD 27.0.0

- `SETTINGS_SET`, `PLAYER_OPTIONS_SET` and `CONNECTION_SAVE` apply only the keys they get. Forms send only what was changed.
- The jukebox turns itself off when it can't plan `jukebox_queue_length_song` songs ahead (100 by default). New installs use 20. It needs at least that many songs, and the settings page says so when it gives up.
- The music folder can't be detected over the network, so lyrics files, booklets and folder covers need it set: `/var/lib/mpd/music` in this stack.

## Success criteria

- [x] Each feature gives the same result as in the old UI
- [x] Changing one setting leaves all the others unchanged
- [ ] Parity table reviewed and accepted by the user

## Risks

- **Saving settings can overwrite values the form doesn't know about.** Compare `SETTINGS_GET` before and after a save in tests.
- **This is the largest phase.** If time is short, do items 1, 2 and 6 first.
