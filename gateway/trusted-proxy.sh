#!/bin/sh
# Requests from a proxy on the Docker host arrive from the address of the Docker network's gateway.
# People on the local network keep their own address, so nothing they send is trusted.
# Set TRUSTED_PROXIES for a proxy elsewhere, such as in another container.
set -e
host=$(ip -4 route | awk '/^default/ { print $3; exit }')
for address in $host $TRUSTED_PROXIES; do
    echo "set_real_ip_from $address;"
done > /etc/nginx/trusted-proxy.conf
