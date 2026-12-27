# my-mdp

Homelab music player: MPD plays through the host's sound card, and is controlled from the browser with HomeJuke. [myMPD](https://github.com/jcorporation/myMPD) does the work behind it. Can also play YouTube and NhacCuaTui (NCT) links. Users must log in.

| Service | Purpose | Port |
|---|---|---|
| `mpd` | Plays audio through ALSA (`/dev/snd`) | internal `6600` |
| `gateway` | nginx; serves HomeJuke and blocks every request without a login session | `8085` on the host |
| `auth` | Login page, user accounts and live updates | internal `5001` |
| `mympd` | API, script engine and classic web UI, with `yt-dlp` and `ffmpeg` added | internal `8080` |
| `nct-proxy` | Resolves NCT links to audio streams | internal `5000` |

## Install

Requirements: a Linux host with a sound card, Docker with the Compose plugin, and `git`. `aplay` (package `alsa-utils`) is used to find the sound card.

### 1. Clone

```bash
git clone --recurse-submodules <repo-url> my-mdp
cd my-mdp
```

### 2. Match the sound card

```bash
aplay -l                  # note the card and device numbers
getent group audio        # note the group ID, e.g. audio:x:29:
```

- `mpd.conf`: set `device "plughw:<card>,<device>"` (currently `plughw:0,0`)
- `compose.yml`: set `group_add` to the audio group ID (currently `29`)

### 3. Set folder permissions

myMPD and the login service run as UID 1000 and must be able to write to these folders:

```bash
sudo chown -R 1000:1000 auth-data mympd-data mympd-cache music
```

### 4. Add the NCT token (only for NCT)

Paste the value of the `X-NCT-Token` request header into `nct-proxy/token.txt`. To find it, log in to NCT in a browser and look at the site's requests in DevTools → Network.

```bash
nano nct-proxy/token.txt
chmod 600 nct-proxy/token.txt
```

The file is gitignored. Never commit it.

### 5. Create a user

```bash
docker compose run --rm auth python auth.py add <username>
```

It asks for a password of at least 10 characters. The first account is an administrator.

### 6. Start

```bash
docker compose up -d --build
docker compose ps         # all five should be "Up"
```

### 7. Install the myMPD scripts

Run this after the first start, once myMPD has created its folders:

```bash
sudo install -o 1000 -g 1000 -m 600 mympd-scripts/*.lua mympd-data/scripts/
docker compose restart mympd
```

### 8. Check it works

1. Open `http://<server-ip>:8085` and log in.
2. Paste a YouTube link in HomeJuke and select **Play now**. You should hear it on the speakers.
3. Do the same with an NCT song or playlist link.

HomeJuke uses the `PlayYouTube` and `PlayNCT` scripts for this, so it needs step 7.

## Everyday use

- **Local music:** copy files into `music/`, then select **Settings > Library > Look for new music**.
- **YouTube:** single videos are downloaded to `music/youtube/` with their title, artist and cover, and kept there. Delete old files to free up space.
- **NCT:** streams without saving. It accepts song, `/playlist/` and `/me/create/` links.

```bash
docker compose logs -f mympd                             # follow logs
docker compose restart mpd                               # after editing mpd.conf
docker compose restart nct-proxy                         # after changing token.txt or main.py
docker compose pull --ignore-buildable                   # update mpd and nct-proxy images
docker compose build --pull --no-cache mympd             # update yt-dlp (the myMPD version is pinned in Dockerfile)
docker compose up -d                                     # apply updates
```

After editing a script in HomeJuke or classic myMPD, copy it back so that it is tracked:

```bash
sudo cat mympd-data/scripts/PlayNCT.lua > mympd-scripts/PlayNCT.lua
```

## HomeJuke

The menu links to classic myMPD, which stays available at `/?classic=1` for now.

On a phone, use **Add to Home screen** in the browser's menu to open HomeJuke like an app. Most browsers offer a real installation only over HTTPS. The menu also lists the keyboard shortcuts, and can turn them off.

The app is a separate repository, included as the submodule `web/`. After pulling this repository:

```bash
git submodule update --init
docker compose up -d --build
sudo install -o 1000 -g 1000 -m 600 mympd-scripts/*.lua mympd-data/scripts/   # replaces edits made in the myMPD UI
docker compose restart auth mympd nct-proxy
```

The **Scripts** page runs any myMPD script and asks for its inputs. Shortcuts on the home page are shared with classic myMPD's home screen. Administrators can also create, edit and import scripts there, and set up timers, triggers and variables. Widgets on the home page show the output of a script; web pages in widgets are shown as a link.

**Settings** in the menu has playback options, presets, the jukebox and audio outputs. Administrators also find library maintenance and server settings there. To show lyrics files (`.lrc`, `.txt`), booklets and covers from the music folder, set **Settings > Server > Music folder** to `/var/lib/mpd/music`.

The jukebox needs at least as many songs as it plans ahead: 20 on new installations. Older ones keep 100 until you change it: `echo -n 20 | sudo tee mympd-data/config/jukebox_queue_length_song`, then `docker compose restart mympd`.

Favourites are an ordinary playlist named `Favourites`, so they also appear in classic myMPD. The **Albums**, **Artists** and **Genres** tabs only show files that have those tags.

Develop with live reload, using the running stack as the backend. Log in at `http://localhost:8085` first, then open `http://localhost:5173/app/`:

```bash
cd web && npm install && npm run dev
```

The browser tests use a separate, silent copy of the stack, so they never touch your music:

```bash
(cd web && npm ci && npm test && npx playwright install --only-shell chromium)
e2e/run.sh          # three copies of the stack share the tests; e2e/run.sh 1 -g "timer" runs some of them
```

To change the app, commit and push in `web/` first, then commit the new `web` pointer here.

## Users

```bash
docker compose exec auth python auth.py list
docker compose exec auth python auth.py add <username>       # add, or change the password
docker compose exec auth python auth.py role <username> admin   # or: user
docker compose exec auth python auth.py remove <username>
```

Changes apply immediately. Changing a password or removing a user also ends their sessions. Sessions last 30 days (`SESSION_DAYS` in `compose.yml`). **Log out** ends the session on the server too, and closes its live connection within seconds. **Log out on all devices** ends all your sessions.

| Role | Can do |
|---|---|
| `admin` | Everything |
| `user` | Play music, change the queue and playlists, and run scripts. Can't change scripts, timers, triggers, the home page or settings |

The first account is an admin and later ones are users, unless you add `admin` at the end of the `add` command. Accounts from before there were roles are admins. The gateway enforces this, so it also applies in classic myMPD.

## Back up and move to another machine

Git does not include music, playlists, myMPD settings, user accounts or the NCT token. To keep them:

```bash
# Old machine
docker compose stop
sudo tar czf ../my-mdp-backup.tar.gz music playlists auth-data mpd-data mympd-data nct-proxy/token.txt
docker compose start

# New machine: after install step 1, from inside my-mdp
sudo tar xzf /path/to/my-mdp-backup.tar.gz
```

Then do steps 2, 3 and 6. The token, users and scripts are in the backup, so skip steps 4, 5 and 7. The archive contains the token and password hashes, so keep it private.

## Troubleshooting

| Problem | Fix |
|---|---|
| No sound, or `Failed to open ALSA device` | Recheck step 2, then `docker compose up -d --force-recreate mpd`. Check the host volume with `alsamixer`. |
| `Device or resource busy` | Another program on the host is using the sound card. Find it with `sudo fuser -v /dev/snd/*`. |
| myMPD reports permission errors | Repeat step 3, then restart `mympd`. |
| YouTube downloads fail | `yt-dlp` is probably outdated. Rebuild `mympd` as shown above. |
| NCT returns 404 | The token may have expired, or the link is unavailable. Replace `token.txt`, restart `nct-proxy` and check its logs. |
| The gateway build says `web/` is empty | Run `git submodule update --init`. |
| Login says 429 | Too many attempts. Wait a minute and try again. |
| Every page returns 500 | The login service is down. Check `docker compose logs auth`; if it reports a permission error, repeat step 3. |
| `nct-proxy` takes a while to start, or fails offline | It installs its Python packages when it starts, so it needs internet access. |
| `Failed to create Avahi client` in the `mpd` logs | Harmless. Only network auto-discovery is affected. |

## Security

- Only make people admins if you trust them with the server: scripts run commands inside the `mympd` container.
- Use HTTPS for access from outside the local network. Point the HTTPS proxy at port `8085`, and have it set `X-Real-IP` and `X-Forwarded-Proto` and send the `Strict-Transport-Security` header. Plain `http://<server-ip>:8085` sends passwords unencrypted.
- The gateway limits login attempts per client address. It believes `X-Real-IP` only from the Docker host itself. For a proxy in another container, or on another machine, set `TRUSTED_PROXIES` to its address on the `gateway` service in `compose.yml`. Otherwise everyone behind the proxy shares one limit.
- Do not publish the ports of `mympd`, `mpd` or `nct-proxy`. They have no login of their own.
