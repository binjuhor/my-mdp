---
phase: 5
title: Scripts and home
status: in-progress
priority: P1
dependencies:
  - 4
---

# Phase 5: Scripts and home

## Overview

Bring over the myMPD features that make it extensible: scripts, triggers, timers and the home screen. Scripts keep running in myMPD's Lua engine, so existing ones work unchanged.

## API

| Area | Methods (`MYMPD_API_` prefix) |
|---|---|
| Scripts | `SCRIPT_LIST`, `SCRIPT_GET`, `SCRIPT_SAVE`, `SCRIPT_VALIDATE`, `SCRIPT_EXECUTE`, `SCRIPT_RM` |
| Variables | `SCRIPT_VAR_LIST`, `SCRIPT_VAR_SET`, `SCRIPT_VAR_DELETE` |
| Triggers | `TRIGGER_LIST`, `TRIGGER_GET`, `TRIGGER_SAVE`, `TRIGGER_RM` |
| Timers | `TIMER_LIST`, `TIMER_GET`, `TIMER_SAVE`, `TIMER_TOGGLE`, `TIMER_RM` |
| Home | `HOME_ICON_*`, `HOME_WIDGET_SCRIPT_SAVE`, `HOME_WIDGET_IFRAME_SAVE` |

Record the exact params from the 27.0.0 source before building each screen.

## Related code files

- Create: `web/src/features/{scripts,triggers,timers,home}/`

## Implementation steps

1. Script list and run form, built from each script's `arguments` metadata. Support every type the old UI does: text, password, checkbox, hidden, select, radio and list.
2. Handle `script_dialog` socket events, so scripts can ask questions while running.
3. Script editor with validation, metadata and variables. Load the code editor only when opened.
4. Script import from the myMPD script repository, including its signature check (`SCRIPT_VERIFY_SIG`). Show the code before saving.
5. Triggers and timers: list, create, edit, enable and delete.
6. Home: pin scripts, playlists, albums and radio stations; reorder; show script widgets. Load existing home icons as they are.
7. Render script widget output safely: sanitise HTML, allow no inline script. Decide on iframe widgets separately, since they need a looser CSP.

## Progress

- Done: script list, run form with every input type, `script_dialog`, home shortcuts (run, add, reorder, remove), names of unplayed NCT songs (`nct-proxy` `/info`, reachable only as `/nct-info` behind the login).
- Remaining: script editor and variables, import, triggers, timers, widgets.
- Shortcuts of type `search`, `webradio`, `disc`, `work` and `insertAfterCurrentQueue` open classic myMPD. Radio belongs to the feature parity phase.

## Success criteria

- [x] `PlayNCT` and `PlayYouTube` run from the script screen and from a home shortcut
- [x] A test script using every argument type and a dialog behaves as in the old UI
- [ ] A script saved in the new UI opens correctly in the old UI, and the reverse
- [ ] A timer and a trigger each fire a test script
- [ ] Widget output containing `<script>` or `onerror=` does not execute

## Risks

- **Scripts can run shell commands**, so script editing gives full control of the `mympd` container to every user. That matches today's behaviour. Before the public release, consider admin-only editing enforced in the gateway or a backend, not just hidden in the UI.
