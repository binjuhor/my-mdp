---
phase: 8
title: "Open-source release"
status: in-progress
priority: P3
dependencies: [7]
---

# Phase 8: Open-source release

## Overview

Make the project installable by someone else on their own machine, then publish it.

## Checked on 2026-12-26

- No secret files were ever committed, and a pattern search of the history found no hardcoded secrets. Repeat with a dedicated scanner before publishing.
- There is no license file.
- Machine-specific values are committed: `plughw:0,0` (`mpd.conf`), audio group `29` and `Asia/Ho_Chi_Minh` (`compose.yml`).
- `nct-proxy` installs Python packages on every start, so it can't start offline.

## Related code files

- Create: `LICENSE`, `.env.example`, `nct-proxy/Dockerfile`, `nct-proxy/requirements.txt`, CI workflow
- Modify: `compose.yml`, `mpd.conf`, `nct-proxy/main.py` (English messages), `README.md`, `.gitignore`

## Implementation steps

1. Move timezone, port, audio group and sound device to `.env`, with defaults that keep the current install working.
2. Credit myMPD and MPD in the README and the app's About screen.
3. Build `nct-proxy` as an image with pinned dependencies, so the stack starts offline.
4. Make NCT and YouTube optional (Compose profile and UI flag). The core is local music. Both are unofficial integrations: state this in the README, and review the services' terms and copyright rules before publishing.
5. Choose a license. The UI talks to myMPD over its API and runs its unmodified image; review the obligations if we publish images that include it.
6. Test the README on a clean machine, including ARM (Raspberry Pi), since many home users will have one.
7. CI: build, typecheck, unit tests and a secret scan.
8. Guide for internet access: HTTPS proxy examples (Caddy, nginx), a VPN as the simpler option, and a warning never to forward port `8085` directly.
9. Admin and normal user roles, enforced on the server: only admins manage scripts and settings. All API methods share one URL, so this needs a small proxy that checks the method name.
10. First-run setup without a default password.
11. Final name check (GitHub, Docker Hub, trademark), then screenshots, contribution guide and first tagged release.

12. Decide how others install it: `homejuke` holds only the UI, so either make this repo public too or move the stack into `homejuke`. Scan the history of every repo that becomes public, and check that the commit email is one the user wants to be public.

## Left for the user

- License, repository visibility, and whether `my-mdp` becomes public or its stack moves into `homejuke`
- The commit email becomes public with the history
- Name and trademark check, terms of YouTube and NCT, first tagged release
- A test on a Raspberry Pi

The first account is created on the server, not in the browser, so the first visitor can't take over.

## Success criteria

- [ ] A new user can install it from the README alone, on x86 and ARM (x86 checked on a fresh copy, with a silent output; ARM not tested)
- [x] After installation, the stack restarts and plays local music with no internet
- [x] A normal user's direct API call to save a script is refused
- [x] The secret scan of the full history is clean (one false alarm: myMPD's public signing key)
- [x] The current machine keeps working after the `.env` change (services up, and MPD played a song through the sound card)

## Risks

- **Publishing can't be undone.** Repository visibility is changed only by the user, after the scan and the review in step 4.
