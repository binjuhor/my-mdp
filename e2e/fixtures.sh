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
mkdir -p "/music/Folder & Co"
ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=660:duration=50" -metadata title="It's \"quoted\"" \
    -metadata artist="Dana" -metadata album="Other Album" -metadata track=1 "/music/Folder & Co/it's.mp3"
printf '[00:00.00]Paper boats on a quiet lake\n[00:40.00]Counting lights along the shore\n[01:20.00]Row me home\n' > /music/one.lrc
printf 'Just a line about the rain\n' > /music/two.txt
mkdir -p /music/youtube
cp /real-scripts/*.lua /test-scripts/*.lua /scripts/
chown -R 1000:1000 /scripts
chown 1000:1000 /music/youtube
chmod -R a+rX /music
