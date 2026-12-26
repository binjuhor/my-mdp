#!/bin/sh
# Creates short tagged songs, plus one without tags like a YouTube download.
set -e
make_song() {
    ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=$2:duration=$3" \
        -metadata title="$4" -metadata artist="$5" -metadata album="Test Album" "/music/$1.mp3"
}
make_song one 220 120 "First Song" "Alice"
make_song two 330 90 "Second Song" "Bob"
make_song three 440 60 "Bài hát thứ ba" "Chi"
ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=550:duration=45" -map_metadata -1 /music/untagged.mp3
mkdir -p /music/youtube
chown 1000:1000 /music/youtube
chmod -R a+rX /music
