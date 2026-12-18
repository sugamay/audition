#!/bin/sh
# Starts every agent plus the public web link, keeps the Mac awake, and prints the live URL.
# Usage: scripts/start_all.sh        (from the repo folder)
cd "$(dirname "$0")/.." || exit 1
pkill -f "python -u run.py" 2>/dev/null; pkill -f "cloudflared tunnel" 2>/dev/null; sleep 2
nohup .venv/bin/python -u run.py > /tmp/audition_run.log 2>&1 &
echo $! > /tmp/audition_run.pid
nohup caffeinate -i -w "$(cat /tmp/audition_run.pid)" >/dev/null 2>&1 &
until grep -q "Web app on" /tmp/audition_run.log; do sleep 1; done
nohup scripts/tunnel.sh > /tmp/audition_tunnel.log 2>&1 &
until grep -q -o "https://[a-z0-9-]*\.trycloudflare\.com" /tmp/audition_tunnel.log; do sleep 1; done
URL=$(grep -o "https://[a-z0-9-]*\.trycloudflare\.com" /tmp/audition_tunnel.log | head -1)
echo "$URL" > /tmp/audition_public_url
echo "Agents running. Live app: $URL"
echo "(If this URL is new, update 'Live app URL' on the submission form.)"
