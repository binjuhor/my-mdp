---
phase: 7
title: "Mobile and cutover"
status: completed
priority: P2
dependencies: [6]
---

# Phase 7: Mobile and cutover

## Overview

Polish for phones, match the login page, then make the new UI replace the old one.

## Related code files

- Create: `web/public/icons/` (icons and manifest), `gateway/trusted-proxy.sh`
- Modify: `auth/auth.py` (login page, sessions, live connections), `gateway/conf.d/default.conf`, `README.md`

## Implementation steps

1. Mobile layout: bottom navigation, mini player above it, full-screen now-playing view, 44px touch targets, safe-area insets.
2. Accessibility: labels, focus order, contrast, keyboard shortcuts and reduced motion.
3. Installable app through a manifest. **No service worker:** the gateway replaced myMPD's because a cached player stayed visible after logout.
4. Restyle the login page with the HomeJuke name and look.
5. Harden login for internet use:
   - Logout only clears the browser's cookie today, so a copied cookie stays valid for up to 30 days. End the session on the server too, and add "log out everywhere".
   - Close WebSockets that are already open when a session ends; today they are only checked when they connect.
   - Check that a client can't fake `X-Real-IP` to get around the login limit, both on the LAN port and through a proxy.
   - Send HSTS only from the HTTPS proxy, never on LAN HTTP.
6. Cutover, once the parity table in `plan.md` is done: `/` redirects to `/app/`. Keep the old UI at `/?classic=1` as a temporary fallback, and check that its own reloads and links still work.
7. Remove the old UI route, `custom.js` and the menu link once the user confirms nothing is missing.
8. Update the README: architecture, everyday use, development.

## Still open

Step 7 (removing the old UI) and the parity table wait for the user's review.

## Success criteria

- [x] Usable at 360px and on desktop, with no horizontal scrolling
- [x] No serious or critical findings in an automated accessibility check
- [x] After logout, Back and reload do not show the player
- [x] A cookie copied before logout is refused afterwards, and its open WebSocket closes
- [x] Login, failed login and rate limiting behave as before
- [ ] Every row of the parity table works in the new UI, or the user has agreed to drop it
- [x] The fallback works until it is removed

## Risks

- **Cutover breaks saved shortcuts to old UI pages.** Do it in its own commit so it can be reverted alone.
- **Installing as an app needs HTTPS** in most browsers; over plain HTTP it remains a normal web page.
