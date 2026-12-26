---
phase: 2
title: Player and queue
status: completed
priority: P1
dependencies:
  - 1
---

# Phase 2: Player and queue

## Overview

The core player: now playing, controls, progress and an editable queue. SoundCloud-inspired: a persistent bottom player bar, large artwork, track rows with cover, artist and title, and one strong accent colour of our own. Light and dark themes.

## API

| Action | Method (`MYMPD_API_` prefix) | Params |
|---|---|---|
| State | `PLAYER_STATE`, `PLAYER_CURRENT_SONG` | none |
| Play from stop / pause / resume | `PLAYER_PLAY`, `PLAYER_PAUSE`, `PLAYER_RESUME` | none |
| Next / previous | `PLAYER_NEXT`, `PLAYER_PREV` | none |
| Play a queue item | `PLAYER_PLAY_SONG` | `songId` |
| Seek | `PLAYER_SEEK_CURRENT` | `seek`, `relative` |
| Volume | `PLAYER_VOLUME_SET` | `volume` |
| Single / consume | `PLAYER_OPTIONS_SET` | `single` / `consume` |
| List queue | `QUEUE_SEARCH` | `offset`, `limit`, `sort`, `sortdesc`, `expression`, `fields` |
| Remove / move / clear | `QUEUE_RM_IDS`, `QUEUE_MOVE_POSITION`, `QUEUE_CLEAR` | `songIds` / `from`, `to` / none |

Confirm the `PLAYER_OPTIONS_SET` params for repeat and random during implementation; only single and consume were seen in use.

Events: `update_state`, `update_queue`, `update_volume`, `update_options`, `mpd_connected`, `mpd_disconnected`, `notify`.

## Related code files

- Create: `web/src/features/player/`, `web/src/features/queue/`, `web/src/lib/format-time.ts`

## Implementation steps

1. Feed socket events into the TanStack Query cache. No polling.
2. Advance progress locally between events, and resync on each `update_state`.
3. Seek bar: send one request on release, not while dragging. Disable it when `totalTime` is 0.
4. Volume: update the slider at once and throttle requests to about 5 per second. Ignore server echoes while dragging.
5. Queue: highlight the current song, tap to play, remove, drag to reorder with a keyboard alternative. Ask before clearing. Load pages as the user scrolls.
6. Queue menu: play next, save as playlist, shuffle and crop (`QUEUE_MOVE_RELATIVE`, `QUEUE_SAVE`, `QUEUE_SHUFFLE`, `QUEUE_CROP`).
7. Hide the duration of NCT items that haven't played, since myMPD reports 0 for them. Fall back to the filename when a title is missing.
8. Cover art from `/albumart?offset=0&uri=<encoded>`, with our own placeholder.
9. Show connection loss and MPD errors in the UI.

## Success criteria

- [x] All controls work on a local file and on an NCT stream, including seek
- [x] Two browsers stay in sync, including during reorder and volume changes
- [x] Dragging the seek bar once sends exactly one seek request
- [x] Unit tests cover progress and event handling; one Playwright test covers play, seek and queue

## Risks

- **Reordering races with another device.** Refetch after each move and trust the server's order.
- **Tests make real sound.** Run them against a separate MPD with a `null` output, as was done for the seek fix.
