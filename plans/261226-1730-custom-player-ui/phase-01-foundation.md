---
phase: 1
title: Foundation
status: completed
priority: P1
dependencies: []
---

# Phase 1: Foundation

## Overview

An authenticated page at `/app/` that shows the current song live. Proves the build, routing, auth, API and WebSocket before any UI work.

## Requirements

- `/app/` and all of its assets require a session
- The old UI at `/` is unaffected
- Login and logout work from the new UI
- One typed module owns all myMPD communication
- All UI text comes from `web/src/i18n/en.ts`; the app name is a single constant
- No CDN or other external request from the UI

## Related code files

- Create: `web/` (Vite, React, TypeScript, Tailwind 4), `web/src/api/{client,types,socket}.ts`, `gateway/Dockerfile`, `.dockerignore`
- Modify: `Dockerfile`, `compose.yml`, `gateway/conf.d/default.conf`, `auth/auth.py`, `.gitignore`, `README.md`

## Implementation steps

1. Pin `FROM ghcr.io/jcorporation/mympd/mympd:27.0.0`.
2. In the `web/` submodule (`binjuhor/homejuke`), on its own branch, scaffold with `base: "/app/"` and strict TypeScript. Commit the lockfile.
3. `gateway/Dockerfile`: a Node stage runs `npm ci && npm run build`; the nginx stage copies `dist` to `/srv/app/app`. Use the repo root as build context. `.dockerignore` is an allowlist (`web/`, `gateway/`, minus `node_modules`), so `token.txt`, `auth-data/` and `music/` never enter the context.
4. nginx: `/app` redirects to `/app/`. `location /app/` uses `auth_request /_auth`, the same 401 handling as `/`, and `try_files $uri /app/index.html`. Hashed assets are cached with `private, immutable`; `index.html` is `no-cache`.
5. Set a CSP on `/app/`: `default-src 'self'`, plus `img-src 'self' data:`, `frame-ancestors 'none'` and `base-uri 'none'`. Check that it allows the WebSocket in Safari.
6. `client.ts`: `call(method, params)`. Throw on a JSON-RPC `error`, even on HTTP 200. On 401, go to `/login`.
7. `socket.ts`: connect, send `id:`, ping every 5s, reconnect with backoff (100ms to 3s). On every reconnect, refetch state, since events may have been missed.
8. Vite dev server proxies `/api`, `/ws`, `/albumart`, `/albumart-thumb`, `/playlistart`, `/assets` and `/login` to `localhost:8085`. Logging in there also covers the dev port, because cookies ignore ports.

9. Login return: `auth.py` always redirects to `/`, which is the old UI for now. Let it return to `/app/` when the login started there. Accept only that fixed path, never a free-form URL (open redirect).
10. Log out from the user menu with a `POST /logout` form, and close the WebSocket.

11. Commit and push in `web/` first, then commit the new submodule pointer here. README: clone with `--recurse-submodules`; update with `git submodule update --init`. Make the gateway build fail with a clear message if `web/` is empty.

## Success criteria

- [x] Logged out: `/app/` redirects to `/login`; an asset under `/app/` returns 401
- [x] Logged in: the page shows the current song and updates when the old UI changes it
- [x] The page loads with no requests to other hosts
- [x] Logging in from `/app/` returns to `/app/`; an external return URL is ignored
- [x] After logout, `/app/` and `/api/` refuse the browser
- [x] The page recovers after `docker compose restart mympd`
- [x] Unit tests cover error responses, 401 and socket reconnect
- [x] Old UI: login, playback, logout and scripts still work

## Risks

- **An nginx mistake locks everyone out.** Run `nginx -t` in the built image before replacing the container. Rollback: revert the commit and run `docker compose up -d --build gateway`.
- **The gateway now needs a build.** README update commands change to match.
