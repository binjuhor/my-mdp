---
phase: 4
title: Library
status: completed
priority: P2
dependencies:
  - 3
---

# Phase 4: Library

## Overview

Search, browsing, playlists, favourites and last played.

## API

| Action | Method (`MYMPD_API_` prefix) | Params |
|---|---|---|
| Search | `DATABASE_SEARCH` | `offset`, `limit`, `expression`, `sort`, `sortdesc`, `fields` |
| Playlists | `PLAYLIST_LIST` | `offset`, `limit`, `searchstr`, `type`, `sort`, `sortdesc`, `fields` |
| Playlist songs | `PLAYLIST_CONTENT_LIST` | `plist`, `offset`, `limit`, `expression`, `sort`, `sortdesc`, `fields` |
| Queue songs | `QUEUE_APPEND_URIS` | `uris`, `play` |
| Queue / replace with playlist | `QUEUE_APPEND_PLAYLISTS`, `QUEUE_REPLACE_PLAYLISTS` | `plists`, `play` |
| Add to playlist | `PLAYLIST_CONTENT_APPEND_URIS` | `uris`, `plist` |
| Favourite | `PLAYLIST_CONTENT_APPEND_URIS`, `PLAYLIST_CONTENT_RM_POSITIONS` | `plist`, `uris` / `positions` |

## Related code files

- Create: `web/src/features/search/`, `web/src/features/playlists/`, `web/src/features/favourites/`, `web/src/lib/mpd-expression.ts`

## Implementation steps

1. Search tags **and** filenames: `any contains` misses untagged files. Run both queries and merge by `uri`. An empty expression is an error; use `(base '')` to list everything.
2. Escape user text in MPD expressions in one tested helper.
3. Debounce typing and discard outdated responses.
4. `totalEntities` can be `-1`, so page until a short page is returned instead of relying on a total.
5. Playlists: list, open, play, queue, create, add songs, remove songs. Confirm before deleting.
6. Favourites: an ordinary MPD playlist named `Favourites`. Tested: `LIKE` returns `ok` for streams, but they never appear in a list of liked songs. The sticker setting stays unchanged.
7. Remove playlist songs by position only after checking that the position still holds that song.
8. Browse albums, artists and genres (`DATABASE_ALBUM_LIST`, `DATABASE_ALBUM_DETAIL`, `DATABASE_TAG_LIST`) and folders (`DATABASE_FILESYSTEM_LIST`). Test with properly tagged music; the current files have no tags.
9. Last played (`LAST_PLAYED_LIST`).

## Success criteria

- [x] An existing untagged YouTube file can be found by filename
- [x] Searching for `'`, `"`, `\` and Vietnamese text causes no errors
- [x] Playlist changes also appear in the old UI
- [x] Favourites survive a restart
- [x] The UI works with stickers disabled

## Risks

- **NCT songs are not in MPD's database**, so search can't find them. NCT search is a later project.
- **Open:** playlists store only the address of an NCT song, so unplayed ones all show the same name.
