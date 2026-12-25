FROM ghcr.io/jcorporation/mympd/mympd:latest

USER root
RUN apk add --no-cache yt-dlp curl python3 ffmpeg
USER mympd

