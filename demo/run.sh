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
Usage: bash demo/run.sh --model-file PATH [options]

Options:
  --model-file PATH         Encrypted .pnpu model file (required)
  --host HOST               Web Demo bind host (default: 0.0.0.0)
  --port PORT               Web Demo listen port (default: 51106)
  --timeout SECONDS         Per-request/per-segment timeout (default: 120)
  --context-length N|auto   PNPU context length (default: auto = 8192)
  --kv-cache-type TYPE      PNPU KV cache type: auto | q8_0 | f16 (default: auto)
  --max-concurrency N       Max concurrent requests (default: 1)
  --load-threads N          Parallel model loading threads (default: 3)
  --async-init              Enable parallel initialization (default)
  --no-async-init           Disable parallel initialization
  -h, --help                Show this help text
USAGE
}

require_value() {
    if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Missing value for $1" >&2
        usage >&2
        exit 2
    fi
}

model_file=""
server_args=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        --model-file)
            require_value "$@"
            model_file="$2"
            server_args+=("--model-file" "$2")
            shift 2
            ;;
        --model-file=*)
            model_file="${1#*=}"
            server_args+=("$1")
            shift
            ;;
        --host|--port|--timeout|--context-length|--kv-cache-type|--max-concurrency|--load-threads)
            require_value "$@"
            server_args+=("$1" "$2")
            shift 2
            ;;
        --host=*|--port=*|--timeout=*|--context-length=*|--kv-cache-type=*|--max-concurrency=*|--load-threads=*)
            server_args+=("$1")
            shift
            ;;
        --async-init|--no-async-init)
            server_args+=("$1")
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ -z "$model_file" ]]; then
    echo "Model setup failed: --model-file is required (e.g. --model-file models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu)." >&2
    exit 2
fi
if [[ ! -f "$model_file" ]]; then
    echo "Model setup failed: PNPU model file not found: ${model_file}" >&2
    exit 1
fi

exec "$python" demo/runtime_logging.py -- "$python" demo/server.py "${server_args[@]}"
