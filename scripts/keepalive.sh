#!/usr/bin/env bash
# LLM Tuner VPS team-instance keepalive (:8090).
# Usage: keepalive.sh check|start|stop|status
REPO="/home/hermes/llm-fine-tuner-agent-tester"
LOG="/tmp/llmtuner-keepalive.log"
PORT=8090
healthy() {
  curl -sf --max-time 5 "http://localhost:$PORT/health" >/dev/null
}
start_it() {
  cd "$REPO/backend" || return 1
  set -a; . /home/hermes/llmtuner-vps/env; set +a
  .venv-smoke/bin/python -m uvicorn main:app --host 0.0.0.0 --port "$PORT" >> "$LOG" 2>&1 &
  disown
}
case "${1:-check}" in
  status) healthy && echo "UP" || echo "DOWN";;
  stop)   pkill -f "uvicorn main:app --host 0.0.0.0 --port $PORT" && echo stopped || echo "not running";;
  start)  start_it && echo starting;;
  check)
    # Both guards must agree: a dying predecessor can still answer /health for
    # a second after `stop` (seen 12-28: old check saw "healthy", exited 0,
    # and the box stayed DOWN until the next tick).
    PIDPAT="uvicorn main:app --host 0.0.0.0 --port $PORT"
    if healthy; then
      # stability re-probe: a predecessor killed by `stop` can still answer
      # /health for ~1 s while shutting down (seen 12-28 — check exited 0 on a
      # dying process and the box stayed DOWN until the next tick).
      sleep 1
      healthy && exit 0
    fi
    echo "$(date -u +%FT%TZ) DOWN -> restarting" >> "$LOG"
    pkill -f "$PIDPAT"
    sleep 2
    # Boot takes ~6-12 s and a dying predecessor can still hold the port, so
    # one probe at the 6 s mark false-logged "STILL DOWN" (seen 12-07, 12-11,
    # 12-28). Poll up to 30 s; re-launch whenever no process is alive, so a
    # boot that lost the bind race is retried inside the same tick.
    for i in $(seq 1 15); do
      pgrep -f "$PIDPAT" >/dev/null || start_it
      healthy && pgrep -f "$PIDPAT" >/dev/null && break
      sleep 2
    done
    if healthy && pgrep -f "$PIDPAT" >/dev/null; then
      echo "$(date -u +%FT%TZ) recovered (poll ${i}/15)" >> "$LOG"
    else
      echo "$(date -u +%FT%TZ) STILL DOWN after restart" >> "$LOG"
    fi
    ;;
esac
