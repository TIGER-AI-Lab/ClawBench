#!/bin/bash

# Call before terminating the agent, in the shell that launched it: a command
# substitution or a separate process cannot wait for this shell's child.
# A running child will be stopped by the watchdog, so its exit code is unknown.
record_agent_status() {
  local agent_pid="$1"
  local failure_reason="${2:-agent_failed}"
  local exit_code=null
  if ! kill -0 "$agent_pid" 2>/dev/null; then
    exit_code=0
    wait "$agent_pid" || exit_code=$?
    if [ "$exit_code" -ne 0 ] && [ "$STOP_REASON" = "agent_exited" ]; then
      STOP_REASON="$failure_reason"
    fi
  fi
  printf '%s\n' "$exit_code" > /data/agent-exit-code.json
}
