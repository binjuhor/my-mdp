# HomeJuke depends on this version of the API. Run the e2e tests before changing it.
FROM ghcr.io/jcorporation/mympd/mympd:27.0.0

USER root
RUN apk add --no-cache yt-dlp curl python3 ffmpeg
USER mympd

