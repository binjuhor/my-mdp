#!/usr/bin/env bash
# Runs the browser tests. Each copy of the test stack has its own player and takes a share of them.
#   e2e/run.sh [copies]          default: 3
#   e2e/run.sh 1 -g "timer"      everything after the number goes to Playwright
#   KEEP=1 e2e/run.sh            leaves the stacks running, for a closer look
set -uo pipefail
cd "$(dirname "$0")/.."
copies=${1:-3}
shift || true
logs=$(mktemp -d)

stack() {
    local number=$1
    shift
    E2E_PORT=$((18084 + number)) docker compose -p "homejuke-e2e-$number" -f e2e/compose.yml "$@"
}

run_share() {
    local number=$1
    shift
    # Old scripts and songs would still be there otherwise.
    stack "$number" down -v
    stack "$number" up -d --build --wait gateway || { echo "Error: the stack did not start"; stack "$number" logs --tail 15; return 1; }
    cd web && HOMEJUKE_E2E_URL="http://127.0.0.1:$((18084 + number))" HOMEJUKE_E2E_OUTPUT="test-results/$number" \
        npx playwright test --reporter=line --shard="$number/$copies" "$@"
}

# Built once up front, so the copies don't all build the same images.
stack 1 build --quiet || exit 1

pids=()
for number in $(seq "$copies"); do
    run_share "$number" "$@" >"$logs/$number" 2>&1 &
    pids+=($!)
done
failed=0
for index in "${!pids[@]}"; do
    number=$((index + 1))
    wait "${pids[$index]}" || failed=1
    echo "== Stack $number of $copies"
    sed -n '/^Error: the stack/,$p; /^ *[0-9]* failed/,$p; /^ *[0-9]* passed/p; /^Error/p; / *[0-9]*) e2e/,/^ *at /p' "$logs/$number" | awk '!seen[$0]++' | head -120
    [ -n "${KEEP:-}" ] || stack "$number" down -v >/dev/null 2>&1
done
echo "Full logs: $logs"
exit "$failed"
