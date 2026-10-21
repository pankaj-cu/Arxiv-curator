#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# This Codespace retains an iptables-legacy DROP policy after Docker restarts.
# Scope any repair to the current Compose bridge; never change the default policy.
if ! command -v iptables-legacy >/dev/null || [[ "$(sudo -n iptables-legacy -S FORWARD | head -n 1)" != '-P FORWARD DROP' ]]; then
  exit 0
fi

container_id="$(docker compose ps -aq postgres)"
[[ -n "$container_id" ]] || { echo 'Postgres container not created; cannot identify Compose bridge.' >&2; exit 1; }
network_name="$(docker inspect "$container_id" --format '{{.HostConfig.NetworkMode}}')"
network_id="$(docker network inspect "$network_name" --format '{{.Id}}')"
[[ "$network_id" =~ ^[0-9a-f]{64}$ ]] || { echo 'Could not identify a single Docker network.' >&2; exit 1; }
bridge="br-${network_id:0:12}"
ip link show "$bridge" >/dev/null
restored=false

if ! sudo -n iptables-legacy -C FORWARD -i "$bridge" -j ACCEPT 2>/dev/null; then
  sudo -n iptables-legacy -I FORWARD 1 -i "$bridge" -j ACCEPT
  restored=true
fi
if ! sudo -n iptables-legacy -C FORWARD -o "$bridge" -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT 2>/dev/null; then
  sudo -n iptables-legacy -I FORWARD 2 -o "$bridge" -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
  restored=true
fi
if [[ "$restored" == true ]]; then
  echo "Docker forwarding restored for $bridge"
else
  echo "Docker forwarding ready for $bridge"
fi
