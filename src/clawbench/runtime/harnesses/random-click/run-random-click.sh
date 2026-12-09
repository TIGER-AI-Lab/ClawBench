#!/bin/bash
set -e
#
# Random-click baseline — a NON-TRIVIAL floor: it clicks at random but with no
# task intent, so it should still score ~0. Shows that browsing activity alone
# (without hitting the target action) does not pass the interceptor.
#
/setup-random-click.sh
mkdir -p /data
: > /data/agent-messages.jsonl
AGENT_STATUS=0
python3 /random_clicker.py || AGENT_STATUS=$?
printf '%s\n' "$AGENT_STATUS" > /data/agent-exit-code.json
if [ "$AGENT_STATUS" -ne 0 ]; then
  echo "agent_failed" > /data/.stop-reason
else
  echo "agent_exited" > /data/.stop-reason
fi
exit 0
