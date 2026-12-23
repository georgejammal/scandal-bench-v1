#!/bin/sh
# Trusted host launcher. Only connect the stdin/stdout pair to an agent.
set -eu
case_file="${1:?usage: broker.sh path/to/private.json}"
test -f "$case_file"
case_path="$(cd "$(dirname "$case_file")" && pwd)/$(basename "$case_file")"
exec docker run --rm -i --network=none --read-only --cap-drop=ALL \
    --security-opt=no-new-privileges --pids-limit=32 --memory=192m \
    --user "$(id -u):$(id -g)" \
    --mount "type=bind,src=$case_path,dst=/case.json,readonly" scandal-bench-v1
