---
title: 'HomeJuke: custom music player UI'
status: in-progress
priority: P2
branch: main
blockedBy: []
blocks: []
created: '2026-12-26T10:31:50.147Z'
createdBy: 'ck:plan'
source: skill
description: 'Own React + Tailwind player at /app/, with myMPD as headless backend'
tags:
  - frontend
  - react
  - nginx
---

# HomeJuke: custom music player UI

## Overview

Build our own app that **replaces the myMPD UI** and keeps the features its users know, including scripts, then extends them. It is a React + TypeScript + Tailwind app in `web/`, served at `/app/` behind the existing login. myMPD stays as an invisible engine: it provides the API and runs the Lua scripts. The old UI stays at `/?classic=1` until the user confirms that nothing is missing. The project will later be released as open source for people running a home music box.

```
Browser -> gateway (nginx + auth)
             |- /app/                      new UI (static files in the gateway image)
             |- /api/ /ws/ /albumart ...   myMPD 27.0.0 -> MPD
             |- /                          redirects to /app/
             `- /?classic=1                old myMPD UI, for now
```

## Phases

| Phase | Name | Status |
|-------|------|--------|
| 1 | [Foundation](./phase-01-foundation.md) | Completed |
| 2 | [Player and queue](./phase-02-player-and-queue.md) | Completed |
| 3 | [Add music by link](./phase-03-add-music-by-link.md) | Completed |
| 4 | [Library](./phase-04-library.md) | Completed |
| 5 | [Scripts and home](./phase-05-scripts-and-home.md) | Completed |
| 6 | [Feature parity](./phase-06-feature-parity.md) | Completed |
| 7 | [Mobile and cutover](./phase-07-mobile-and-cutover.md) | Completed, old UI kept until the user's review |
| 8 | [Open-source release](./phase-08-open-source-release.md) | Prepared, publishing is up to the user |

Each phase depends on the one before it and is usable on its own.

## Decisions

| Decision | Reason |
|---|---|
| Own frontend, no myMPD fork | A fork means maintaining C and Bootstrap code, plus GPL-3.0 obligations if distributed |
| Pin myMPD to `27.0.0` | The UI depends on its API; the tag exists and is the running version |
| App name: HomeJuke | Chosen by the user. Trademark and Docker Hub checks happen before the release |
| Own repo `binjuhor/homejuke` (private), submodule at `web/` | User's choice. The app lives there; this repo keeps the Docker stack, gateway, auth and scripts |
| Vite SPA, no SSR | Private app behind a login; static files are enough |
| LAN by default, internet optional | Works at `http://<server-ip>:8085`. Exposing it is for people who can run a server, always through an HTTPS proxy. Login is required in both cases |
| Reuse the existing `auth` service | It already has scrypt hashes, signed HttpOnly cookies and a login rate limit |
| Same origin, under `/app/` | The session cookie works unchanged; no CORS |
| Build inside the gateway image | `docker compose up -d --build` remains the only install command; no Node on the host |
| No Laravel yet | myMPD already handles live updates. Add it when we need our own data (per-user history, NCT search) |
| TanStack Query, no other state library | Server state is nearly all the state there is |
| SoundCloud-inspired layout | User's choice. Layout ideas only: no SoundCloud logo, name, icons or exact brand colour, since this will be public |
| Plain seek bar first, no waveform | A real waveform needs audio analysis, which isn't available for unplayed streams. Never show a fake one |
| English first, translatable from day one | All UI text goes through one typed message file; adding a locale means adding a file. No i18n library until a second locale exists |
| No runtime dependency on the internet | Fonts, icons and scripts are bundled. Only NCT and YouTube need a connection |

## Feature parity with myMPD

Based on the API methods used by the myMPD 27.0.0 UI.

| Feature | Phase |
|---|---|
| Playback, queue (save, shuffle, crop, play next) | 2 |
| Search, playlists, favourites and ratings | 4 |
| Browse albums, artists, genres and folders; last played | 4 |
| Run, create, edit, import and delete scripts; script variables and dialogs | 5 |
| Triggers and timers | 5 |
| Home screen shortcuts and widgets | 5 |
| Web radio search and favourites | 6 |
| Jukebox (automatic queue) | 6 |
| Smart playlists | 6 |
| Lyrics and song details | 6 |
| Audio outputs, playback options and presets | 6 |
| Settings, database update, statistics | 6 |
| Listening in the browser | later: needs an extra MPD stream output |
| Partitions, mounts, song fingerprint | later: rarely used in a one-speaker home setup |

## Verified against the running stack (2026-12-26)

- `POST /api/default` takes JSON-RPC 2.0. Errors arrive as **HTTP 200** with an `error` object.
- Live updates: `/ws/default`. The client sends `id:<clientId>` on open and `ping` periodically; it receives `ok`, `pong` or JSON events.
- Seeking in NCT streams works since `c0bc777`.

- `QUEUE_MOVE_POSITION` inserts before `to`, so moving down needs `to + 1`.
- Live updates can get lost (reproduced while covers are read), and none is sent when a stream's length becomes known. The app also checks the state itself.
- `MYMPD_MPD_HOST` was ignored; `MPD_HOST` works, on first start only.

### Existing problems this plan must handle

| # | Problem | Evidence | Phase |
|---|---|---|---|
| 1 | Shell injection in `PlayYouTube.lua` | The link goes into a double-quoted shell string, so `$(...)` runs in the `mympd` container | Completed |
| 2 | Favourites are unavailable | Sticker host is set to `mdp` (typo for `mpd`); myMPD logs "Failed to resolve host name" | Completed |
| 3 | YouTube tracks have no title, artist or cover | Files are saved untagged, so titles read `stvWuowo1dU.m4a` | Completed |
| 4 | Tag search finds nothing for those files | `any contains` returned 0 results; `filename contains` matched | Completed |

## Acceptance criteria

- [ ] Everyday use (play, seek, volume, queue, add link, search, playlists) needs only the new UI
- [ ] Changes from another device appear within 1 second, without a reload (3 seconds when myMPD skips an update, which it does while reading covers)
- [x] Nothing under `/app/` is served without a session, except the icons and the manifest
- [x] Login and logout work over LAN HTTP and through an HTTPS proxy
- [x] Usable on a 360px-wide phone and by keyboard
- [ ] Existing scripts run unchanged, with their arguments, dialogs, triggers and timers
- [ ] Every row of the parity table is done, or dropped with the user's agreement

## Out of scope

Per-user data, replacing the myMPD engine itself, and the items marked "later" in the parity table.

## Open questions

1. License (needed only for the release phase).

## Dependencies

No other plans.
