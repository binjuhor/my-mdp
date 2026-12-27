---
phase: 5
title: Scripts and home
status: completed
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

## Result

- Scripts: list, run form with every input type, `script_dialog`, editor (a plain text area, like classic myMPD), syntax check, variables, import and update.
- Timers and triggers: list, create, edit and delete; timers can be turned off.
- Home: shortcuts for scripts, playlists and albums; script widgets. Both can be added, reordered and removed.
- Names of unplayed NCT songs (`nct-proxy` `/info`, reachable only as `/nct-info` behind the login).
- Shortcuts of type `search`, `webradio`, `disc`, `work` and `insertAfterCurrentQueue` open classic myMPD. Radio belongs to the feature parity phase.

### Findings in myMPD 27.0.0

- `TIMER_TOGGLE` only changes a flag: a timer saved as off never runs after it. HomeJuke saves the whole timer instead.
- `SCRIPT_VERIFY_SIG` refuses every real signature (its validator forbids the line breaks its decoder needs), so import is broken in classic myMPD too. HomeJuke checks signatures itself, with the same public key.
- `SCRIPT_SAVE` silently replaces a script of the same name. HomeJuke checks first.
- Triggers have no fixed ID, only a position. HomeJuke checks that the trigger is unchanged before replacing or deleting it.

- `TRIGGER_SAVE` accepts any input name, but at its next start myMPD drops triggers whose input names have other characters than letters, digits, `_` and `-`. HomeJuke refuses to save those.
- `TIMER_SAVE` brings back a timer that was deleted in the meantime. HomeJuke compares timers and scripts with the server before replacing them.

### Decisions

- Accounts have a role, `admin` or `user`. The gateway lets a `user` call only the listed API methods, so hiding buttons is not what protects the server.
- nginx picks a location by the decoded path while myMPD reads the raw one. The gateway refuses paths they could read differently, such as `/api/..`; otherwise a `user` could save scripts.
- `/script/` refuses page loads, so a link on another site can't run a script.
- Widget HTML is rebuilt from a short list of allowed elements, so nothing from a script is inserted as HTML.
- Web page (iframe) widgets show a link instead of the page. Embedding needs `frame-src` for any site in the CSP. **To be confirmed by the user.**

## Success criteria

- [x] `PlayNCT` and `PlayYouTube` run from the script screen and from a home shortcut
- [x] A test script using every argument type and a dialog behaves as in the old UI
- [x] A script saved in the new UI opens correctly in the old UI, and the reverse
- [x] A timer and a trigger each fire a test script
- [x] Widget output containing `<script>` or `onerror=` does not execute

## Risks

- **Scripts can run shell commands**, so only admins may change them. An admin has full control of the `mympd` container.
