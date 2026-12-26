#!/bin/sh
# Submit Python source on stdin to the already isolated local worker.
set -eu
cd "$(dirname "$0")/.queue"
umask 077
job=$(mktemp job.XXXXXXXX)
cat > "$job"
mv "$job" "$job.ready"
while [ ! -s "$job.done" ]; do sleep 0.1; done
cat "$job.out"
exit "$(cat "$job.done")"
