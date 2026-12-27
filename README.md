# my-mdp

Homelab music player: MPD plays through the host's sound card, and is controlled from the browser with HomeJuke. [myMPD](https://github.com/jcorporation/myMPD) does the work behind it. Can also play YouTube and NhacCuaTui (NCT) links. Users must log in.

| Service | Purpose | Port |
|---|---|---|
| `mpd` | Plays audio through ALSA (`/dev/snd`) | internal `6600` |
| `gateway` | nginx; serves HomeJuke and blocks every request without a login session | `8085` on the host |
| `auth` | Login page, user accounts and live updates | internal `5001` |
| `server` | HomeJuke's own server: player, queue and live updates. Passes the rest on to myMPD | internal `8080` |
| `mympd` | API, script engine and classic web UI, with `yt-dlp` and `ffmpeg` added | internal `8080` |
| `nct-proxy` | Optional; turns NCT links into audio streams | internal `5000` |

## Install

Requirements: a Linux computer with a sound card, `git`, and Docker with the Compose plugin (2.23.1 or newer). It runs on PCs (x86-64). All parts are also available for 64-bit ARM, such as a Raspberry Pi 4, but that is not tested yet.

### 1. Get the files

```bash
git clone --recurse-submodules <repo-url> my-mdp
cd my-mdp
cp .env.example .env
```

### 2. Choose the sound card

```bash
aplay -l                  # shows card and device numbers (package alsa-utils)
getent group audio        # shows the group number, e.g. audio:x:29:
```

Enter both in `.env`, as `SOUND_DEVICE=plughw:<card>,<device>` and `AUDIO_GID`.

### 3. Prepare the folders

myMPD and the login service run as user 1000 and must be able to write to these folders:

```bash
sudo install -d -o 1000 -g 1000 -m 700 mympd-data/scripts
sudo chown -R 1000:1000 auth-data mympd-data mympd-cache music
```

### 4. YouTube and NhacCuaTui links (optional)

Each needs its script. HomeJuke only offers the services whose script is installed.

```bash
sudo install -o 1000 -g 1000 -m 600 mympd-scripts/PlayYouTube.lua mympd-data/scripts/
sudo install -o 1000 -g 1000 -m 600 mympd-scripts/PlayNCT.lua mympd-data/scripts/
```

These integrations are unofficial, and not connected to YouTube or NhacCuaTui. Check that you are allowed to use the services this way.

NhacCuaTui (NCT) also needs a helper service and a token:

1. In `.env`, set `COMPOSE_PROFILES=nct`.
2. Log in to NCT in a browser, and look at the site's requests in DevTools → Network. Copy the value of the `X-NCT-Token` request header.
3. Save it in `nct-proxy/token.txt`. The file is gitignored. Never commit it.

```bash
nano nct-proxy/token.txt
sudo chown 1000 nct-proxy/token.txt && sudo chmod 600 nct-proxy/token.txt
```

### 5. Start, and create your account

```bash
docker compose up -d --build
docker compose exec auth python auth.py add <username>
```

It asks for a password of at least 10 characters. The first account is an administrator.

### 6. Check it works

Copy a song into `music/`, open `http://<server-ip>:8085` and log in. Select **Settings > Library > Look for new music**, then play the song from **Library > Folders**. You should hear it on the speakers.

## Everyday use

- **Local music:** copy files into `music/`, then select **Settings > Library > Look for new music**.
- **YouTube:** single videos are downloaded to `music/youtube/` with their title, artist and cover, and kept there. Delete old files to free up space.
- **NCT:** streams without saving. It accepts song, `/playlist/` and `/me/create/` links.

```bash
docker compose logs -f mympd                             # follow logs
docker compose restart mpd                               # after editing mpd.conf
docker compose up -d                                     # after editing .env
docker compose restart nct-proxy                         # after changing token.txt
docker compose pull --ignore-buildable                   # update MPD
docker compose build --pull --no-cache mympd             # update yt-dlp (the myMPD version is fixed in Dockerfile)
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
for script in mympd-scripts/*.lua; do                   # replaces edits made in the browser
    sudo test -e "mympd-data/scripts/${script##*/}" && sudo install -o 1000 -g 1000 -m 600 "$script" mympd-data/scripts/
done
docker compose restart auth mympd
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

Changes apply immediately. Changing a password or removing a user also ends their sessions. Sessions last 30 days (`SESSION_DAYS` in `.env`). **Log out** ends the session on the server too, and closes its live connection within seconds. **Log out on all devices** ends all your sessions.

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
sudo tar czf ../my-mdp-backup.tar.gz music playlists auth-data mpd-data mympd-data nct-proxy/token.txt .env
docker compose start

# New machine: after install step 1, from inside my-mdp
sudo tar xzf /path/to/my-mdp-backup.tar.gz
```

Then do step 2, and start with `docker compose up -d --build`. Everything else is in the backup. The archive contains the token and password hashes, so keep it private.

## Troubleshooting

| Problem | Fix |
|---|---|
| No sound, or `Failed to open ALSA device` | Recheck step 2, then run `docker compose up -d`. Check the host volume with `alsamixer`. |
| `Device or resource busy` | Another program on the host is using the sound card. Find it with `sudo fuser -v /dev/snd/*`. |
| myMPD reports permission errors | Repeat step 3, then restart `mympd`. |
| YouTube downloads fail | `yt-dlp` is probably outdated. Rebuild `mympd` as shown above. |
| NCT returns 404 | The token may have expired, or the link is unavailable. Replace `token.txt`, restart `nct-proxy` and check its logs. |
| The gateway build says `web/` is empty | Run `git submodule update --init`. |
| Login says 429 | Too many attempts. Wait a minute and try again. |
| Every page returns 500 | The login service is down. Check `docker compose logs auth`; if it reports a permission error, repeat step 3. |
| `Failed to create Avahi client` in the `mpd` logs | Harmless. Only network auto-discovery is affected. |

## Security

- Only make people admins if you trust them with the server: scripts run commands inside the `mympd` container.
- Plain `http://<server-ip>:8085` sends passwords unencrypted, so use it only at home. See [Using HomeJuke outside your home](docs/internet-access.md) for a VPN or an HTTPS proxy.
- Do not publish the ports of `mympd`, `mpd` or `nct-proxy`. They have no login of their own.

## Credits

[MPD](https://www.musicpd.org/) plays the music, and [myMPD](https://github.com/jcorporation/myMPD) by Jürgen Mang provides the API and script engine. Both are licensed under the GPL, and run here as separate programs in their own containers. This project is not connected to them, or to YouTube and NhacCuaTui.
