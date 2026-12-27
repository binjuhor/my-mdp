# Using HomeJuke outside your home

HomeJuke is made for the local network. Never forward port `8085` of your router to it: passwords and sessions would travel unencrypted.

## Easiest: a VPN

With [Tailscale](https://tailscale.com/) or [WireGuard](https://www.wireguard.com/) on the server and on your phone, `http://<server's VPN address>:8085` works from anywhere, and nobody else can reach it. Nothing needs to change in HomeJuke.

## With your own domain: an HTTPS proxy

You need a domain that points to your home, and ports 80 and 443 forwarded to the proxy. Port `8085` stays closed on the router.

The proxy has to:

- pass on the `Host` header, or logging out and live updates are refused,
- pass on WebSockets, or changes show up late,
- set `X-Real-IP` to the client's address, and replace what the client sent, or the login limit counts everyone together or can be avoided,
- set `X-Forwarded-Proto` to `https`, or browsers may send the session over plain HTTP.

### Caddy

```
music.example.com {
    header Strict-Transport-Security "max-age=31536000"
    reverse_proxy 127.0.0.1:8085 {
        header_up X-Real-IP {remote_host}
    }
}
```

Caddy gets the certificate, handles WebSockets and sets `X-Forwarded-Proto` by itself.

### nginx

```nginx
server {
    listen 443 ssl;
    server_name music.example.com;
    ssl_certificate     /etc/letsencrypt/live/music.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/music.example.com/privkey.pem;
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        proxy_pass http://127.0.0.1:8085;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 1h;
    }
}
```

### A proxy in a container or on another machine

HomeJuke believes `X-Real-IP` only from the machine it runs on. For any other proxy, add its address to `.env` and run `docker compose up -d`:

```bash
TRUSTED_PROXIES=192.168.1.5
```

Several addresses are separated by spaces, and ranges such as `172.20.0.0/16` work too. List only proxies: whoever has one of these addresses can get around the login limit.

## Before you open it up

- Give each person an account of their own, with the role `user` unless they manage the server. Admins can run commands on the server through scripts.
- Use long passwords. Only the login limit slows down guessing.
- Update regularly, as described in the [README](../README.md#everyday-use).
