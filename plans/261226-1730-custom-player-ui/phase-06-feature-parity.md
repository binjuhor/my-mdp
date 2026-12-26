---
phase: 6
title: "Feature parity"
status: pending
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

## Success criteria

- [ ] Each feature gives the same result as in the old UI
- [ ] Changing one setting leaves all the others unchanged
- [ ] Parity table reviewed and accepted by the user

## Risks

- **Saving settings can overwrite values the form doesn't know about.** Compare `SETTINGS_GET` before and after a save in tests.
- **This is the largest phase.** If time is short, do items 1, 2 and 6 first.
