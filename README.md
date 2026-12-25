# my-mdp

Homelab music player: MPD plays through the host's sound card, and is controlled from the browser with myMPD. Can also play YouTube and NhacCuaTui (NCT) links.

| Service | Purpose | Port |
|---|---|---|
| `mpd` | Plays audio through ALSA (`/dev/snd`) | internal `6600` |
| `mympd` | Web UI, with `yt-dlp` and `ffmpeg` added | `8085` on the host |
| `nct-proxy` | Resolves NCT links to audio streams | internal `5000` |

## Install

Requirements: a Linux host with a sound card, Docker with the Compose plugin, and `git`. `aplay` (package `alsa-utils`) is used to find the sound card.

### 1. Clone

```bash
git clone <repo-url> my-mdp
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

myMPD runs as UID 1000 and must be able to write to these folders:

```bash
sudo chown -R 1000:1000 mympd-data mympd-cache music
```

### 4. Add the NCT token (only for NCT)

Paste the value of the `X-NCT-Token` request header into `nct-proxy/token.txt`. To find it, log in to NCT in a browser and look at the site's requests in DevTools → Network.

```bash
nano nct-proxy/token.txt
chmod 600 nct-proxy/token.txt
```

The file is gitignored. Never commit it.

### 5. Start

```bash
docker compose up -d --build
docker compose ps         # all three should be "Up"
```

### 6. Install the myMPD scripts

Run this after the first start, once myMPD has created its folders:

```bash
sudo install -o 1000 -g 1000 -m 600 mympd-scripts/*.lua mympd-data/scripts/
docker compose restart mympd
```

### 7. Check it works

1. Open `http://<server-ip>:8085`.
2. Run `PlayYouTube` from the scripts menu with a YouTube link. You should hear it on the speakers.
3. Run `PlayNCT` with an NCT song or playlist link.

Optionally, add both scripts to the myMPD home screen as shortcuts.

## Everyday use

- **Local music:** copy files into `music/`, then update the database in myMPD.
- **YouTube:** `PlayYouTube` downloads the audio to `music/youtube/` and keeps it there. Delete old files to free up space.
- **NCT:** `PlayNCT` streams without saving. It accepts song, `/playlist/` and `/me/create/` links.

```bash
docker compose logs -f mympd                             # follow logs
docker compose restart mpd                               # after editing mpd.conf
docker compose restart nct-proxy                         # after changing token.txt or main.py
docker compose pull --ignore-buildable                   # update mpd and nct-proxy images
docker compose build --pull --no-cache mympd             # update myMPD and yt-dlp
docker compose up -d                                     # apply updates
```

After editing a script in the myMPD UI, copy it back so that it is tracked:

```bash
sudo cat mympd-data/scripts/PlayNCT.lua > mympd-scripts/PlayNCT.lua
```

## Back up and move to another machine

Git does not include music, playlists, myMPD settings or the NCT token. To keep them:

```bash
# Old machine
docker compose stop
sudo tar czf ../my-mdp-backup.tar.gz music playlists mpd-data mympd-data nct-proxy/token.txt
docker compose start

# New machine: after install step 1, from inside my-mdp
sudo tar xzf /path/to/my-mdp-backup.tar.gz
```

Then do steps 2, 3 and 5. The token and scripts are in the backup, so skip steps 4 and 6. The archive contains the token, so keep it private.

## Troubleshooting

| Problem | Fix |
|---|---|
| No sound, or `Failed to open ALSA device` | Recheck step 2, then `docker compose up -d --force-recreate mpd`. Check the host volume with `alsamixer`. |
| `Device or resource busy` | Another program on the host is using the sound card. Find it with `sudo fuser -v /dev/snd/*`. |
| myMPD reports permission errors | Repeat step 3, then restart `mympd`. |
| YouTube downloads fail | `yt-dlp` is probably outdated. Rebuild `mympd` as shown above. |
| NCT returns 404 | The token may have expired, or the link is unavailable. Replace `token.txt`, restart `nct-proxy` and check its logs. |
| `nct-proxy` takes a while to start, or fails offline | It installs its Python packages when it starts, so it needs internet access. |
| `Failed to create Avahi client` in the `mpd` logs | Harmless. Only network auto-discovery is affected. |

## Security

The web UI has no login by default. Keep port `8085` on the local network, and do not expose it to the internet.
