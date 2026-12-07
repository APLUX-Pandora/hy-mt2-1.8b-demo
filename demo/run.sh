#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

python="${PYTHON:-$PWD/.venv/bin/python}"
if [[ ! -x "$python" ]]; then
    echo 'Project environment missing. Run: python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt' >&2
    exit 1
fi
if ! "$python" -c 'import sys; raise SystemExit(sys.prefix == sys.base_prefix)'; then
    echo 'Use a dedicated project virtual environment; PYTHON must not select system Python.' >&2
    exit 1
fi

usage() {
    cat <<'USAGE'
Usage: bash demo/run.sh [options]

Web Demo options:
  --host HOST               Web Demo bind host (default: 0.0.0.0)
  --port PORT               Web Demo listen port (default: 51106)
  --timeout SECONDS         Per-request/per-segment timeout (default: 120)
  --api-base URL            Reuse an existing OpenAI-compatible API server
  --api-key KEY             Optional API key for the OpenAI API server
  --ca-cert PATH            Optional PEM CA certificate for HTTPS API servers

Local OpenAI API auto-start options (used when --api-base is omitted):
  --models, --model-dir DIR Model directory (default: HY_MT2_MODELS or models)
  --api-host HOST           Local OpenAI API bind host (default: 127.0.0.1)
  --api-port PORT           Local OpenAI API port (default: 7863)
  --max-concurrency N       Max concurrent requests for openai/serve.py
  --async-init              Enable asynchronous multi-shard initialization
  -h, --help                Show this help message
USAGE
}

web_args=()
explicit_api_base=0
explicit_model_opts=0
model_dir=""
api_host="127.0.0.1"
api_port="7863"
max_concurrency=""
async_init=0

require_value() {
    if [[ $# -lt 2 || -z "$2" ]]; then
        echo "Option $1 requires a value." >&2
        exit 2
    fi
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        --host|--port|--timeout|--api-key|--ca-cert)
            require_value "$@"
            web_args+=("$1" "$2")
            shift 2
            ;;
        --host=*|--port=*|--timeout=*|--api-key=*|--ca-cert=*)
            web_args+=("${1%%=*}" "${1#*=}")
            shift
            ;;
        --api-base)
            require_value "$@"
            explicit_api_base=1
            web_args+=("$1" "$2")
            shift 2
            ;;
        --api-base=*)
            explicit_api_base=1
            web_args+=("--api-base" "${1#*=}")
            shift
            ;;
        --models|--model-dir)
            require_value "$@"
            model_dir="$2"
            explicit_model_opts=1
            shift 2
            ;;
        --models=*|--model-dir=*)
            model_dir="${1#*=}"
            explicit_model_opts=1
            shift
            ;;
        --api-host)
            require_value "$@"
            api_host="$2"
            shift 2
            ;;
        --api-host=*)
            api_host="${1#*=}"
            shift
            ;;
        --api-port)
            require_value "$@"
            api_port="$2"
            shift 2
            ;;
        --api-port=*)
            api_port="${1#*=}"
            shift
            ;;
        --max-concurrency)
            require_value "$@"
            max_concurrency="$2"
            explicit_model_opts=1
            shift 2
            ;;
        --max-concurrency=*)
            max_concurrency="${1#*=}"
            explicit_model_opts=1
            shift
            ;;
        --async-init)
            async_init=1
            explicit_model_opts=1
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ "$explicit_api_base" -eq 1 ]]; then
    exec "$python" demo/runtime_logging.py -- "$python" demo/server.py "${web_args[@]}"
fi

check_api_health() {
    local url="$1"
    "$python" - "$url" <<'PY' >/dev/null 2>&1
import json
import sys
import urllib.request

with urllib.request.urlopen(sys.argv[1].rstrip("/") + "/health", timeout=2) as resp:
    if resp.status != 200:
        raise SystemExit(1)
    data = json.loads(resp.read().decode("utf-8"))
    if data.get("status") != "ok":
        raise SystemExit(1)
PY
}

api_base="http://127.0.0.1:${api_port}"

if [[ "$explicit_model_opts" -eq 0 ]] && check_api_health "$api_base"; then
    echo "Reusing running OpenAI API server at ${api_base}" >&2
    exec "$python" demo/runtime_logging.py -- "$python" demo/server.py --api-base "$api_base" "${web_args[@]}"
fi

if [[ -z "$model_dir" ]]; then
    model_dir="${HY_MT2_MODELS:-models}"
fi
if [[ ! -f "${model_dir}/models.json" && ! -f "${model_dir}/hy-mt2/models.json" ]]; then
    echo "Model setup failed: model directory must contain models.json: ${model_dir}" >&2
    exit 1
fi

api_cmd=("$python" openai/serve.py --host "$api_host" --port "$api_port" --model-dir "$model_dir")
if [[ -n "$max_concurrency" ]]; then
    api_cmd+=(--max-concurrency "$max_concurrency")
fi
if [[ "$async_init" -eq 1 ]]; then
    api_cmd+=(--async-init)
fi

api_pid=""
web_pid=""
cleaned_up=0

stop_process() {
    local pid="$1"
    local max_wait="$2"
    if [[ -z "$pid" ]] || ! kill -0 "$pid" 2>/dev/null; then
        return 0
    fi
    kill -TERM "$pid" 2>/dev/null || true
    local waited=0
    while kill -0 "$pid" 2>/dev/null && [[ "$waited" -lt "$max_wait" ]]; do
        sleep 0.2
        waited=$((waited + 1))
    done
    if kill -0 "$pid" 2>/dev/null; then
        kill -KILL "$pid" 2>/dev/null || true
    fi
    wait "$pid" 2>/dev/null || true
}

cleanup() {
    if [[ "$cleaned_up" -eq 1 ]]; then
        return 0
    fi
    cleaned_up=1
    stop_process "$web_pid" 50
    stop_process "$api_pid" 75
}

trap cleanup EXIT
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM

echo "Starting local OpenAI API server on ${api_host}:${api_port}..." >&2
"${api_cmd[@]}" &
api_pid=$!

ready=0
for _ in $(seq 1 360); do
    if ! kill -0 "$api_pid" 2>/dev/null; then
        wait "$api_pid" 2>/dev/null || true
        echo "OpenAI API server exited before becoming ready." >&2
        exit 1
    fi
    if check_api_health "$api_base"; then
        ready=1
        break
    fi
    sleep 0.5
done

if [[ "$ready" -ne 1 ]]; then
    echo "Timed out waiting for OpenAI API server at ${api_base}/health." >&2
    exit 1
fi

"$python" demo/runtime_logging.py -- "$python" demo/server.py --api-base "$api_base" "${web_args[@]}" &
web_pid=$!

status=0
wait "$web_pid" || status=$?
web_pid=""
exit "$status"
