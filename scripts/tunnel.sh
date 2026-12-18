#!/bin/sh
# Publishes the local web app (127.0.0.1:8080) at a public https://….trycloudflare.com address. No account needed.
# The address stays the same while this keeps running; it changes if you restart it.
exec cloudflared tunnel --no-autoupdate --url "http://127.0.0.1:${WEB_PORT:-8080}"
