---
phase: 4
title: "Library"
status: pending
priority: P2
dependencies: [3]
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
| Favourite | `LIKE` | `uri`, `like`, `type` |

## Related code files

- Create: `web/src/features/search/`, `web/src/features/playlists/`, `web/src/features/favourites/`, `web/src/lib/mpd-expression.ts`

## Implementation steps

1. Search tags **and** filenames: `any contains` misses untagged files. Run both queries and merge by `uri`. An empty expression is an error; use `(base '')` to list everything.
2. Escape user text in MPD expressions in one tested helper.
3. Debounce typing and discard outdated responses.
4. `totalEntities` can be `-1`, so page until a short page is returned instead of relying on a total.
5. Playlists: list, open, play, queue, create, add songs, remove songs. Confirm before deleting.
6. Favourites: first change the sticker host from `mdp` to `mpd` in myMPD's settings, then confirm that `featStickers` becomes `true`. Hide the button when it is `false`.
7. Confirm the `LIKE` and `RATING` values and how to list liked songs before building the favourites page.
8. Browse albums, artists and genres (`DATABASE_ALBUM_LIST`, `DATABASE_ALBUM_DETAIL`, `DATABASE_TAG_LIST`) and folders (`DATABASE_FILESYSTEM_LIST`). Test with properly tagged music; the current files have no tags.
9. Last played (`LAST_PLAYED_LIST`).

## Success criteria

- [ ] An existing untagged YouTube file can be found by filename
- [ ] Searching for `'`, `"`, `\` and Vietnamese text causes no errors
- [ ] Playlist changes also appear in the old UI
- [ ] Favourites survive a restart
- [ ] The UI works with stickers disabled

## Risks

- **NCT songs are not in MPD's database**, so search can't find them, and stickers may not work on stream URLs. Test early. If they don't work, limit favourites to local files; NCT search is a later project.
- **The sticker setting is live configuration.** Record the old value before changing it.
