#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
NIX_SHELL_FILE="${MODELSIM_NIX_SHELL:-$HOME/intelFPGA/18.1/shell.nix}"

TIER="all"
RTL_ONLY=0
LINT_ONLY=0
STRICT=0
SELF_TEST=0
KEEP_TMP=0

usage() {
    cat <<'EOF'
Usage: bash e2e_tests/run_e2e.sh [options]
  --tier 1|2|3|4|all   Select E2E tier to run (default: all)
  --rtl-only           Skip additional repository deliverable checks
  --lint-only          Compile RTL + E2E testbenches only (no vsim)
  --strict             In --lint-only, fail if M2/M3 accelerator RTL is missing
  --self-test          Run Python oracle/generator unit tests only
  --keep-tmp           Preserve temporary ModelSim work directory on exit
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --tier)
            shift
            if [[ $# -eq 0 ]]; then
                echo "Error: --tier requires an argument" >&2
                exit 2
            fi
            TIER="$1"
            ;;
        --rtl-only) RTL_ONLY=1 ;;
        --lint-only) LINT_ONLY=1 ;;
        --strict) STRICT=1 ;;
        --self-test) SELF_TEST=1 ;;
        --keep-tmp) KEEP_TMP=1 ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
    shift
done

case "$TIER" in
    1|2|3|4|all) ;;
    *)
        echo "Invalid --tier '$TIER' (expected 1|2|3|4|all)" >&2
        exit 2
        ;;
esac

cd "$REPO_ROOT"

PY_ARGS=(--tier "$TIER")
[[ $RTL_ONLY -eq 1 ]] && PY_ARGS+=(--rtl-only)
[[ $LINT_ONLY -eq 1 ]] && PY_ARGS+=(--lint-only)
[[ $STRICT -eq 1 ]] && PY_ARGS+=(--strict)
[[ $SELF_TEST -eq 1 ]] && PY_ARGS+=(--self-test)
[[ $KEEP_TMP -eq 1 ]] && PY_ARGS+=(--keep-tmp)

# Pure Python self-test does not require ModelSim
if [[ $SELF_TEST -eq 1 ]]; then
    exec python3 "${SCRIPT_DIR}/run_e2e.py" "${PY_ARGS[@]}"
fi

# Re-exec inside Nix ModelSim 18.1 environment if vlog/vsim/vlib are not in PATH
if ! command -v vlog >/dev/null 2>&1 || ! command -v vsim >/dev/null 2>&1 || ! command -v vlib >/dev/null 2>&1; then
    if [[ -n "${E2E_IN_NIX_SHELL:-}" ]]; then
        echo "Error: vlog/vsim/vlib still unavailable inside Nix shell" >&2
        exit 1
    fi
    if [[ ! -f "$NIX_SHELL_FILE" ]]; then
        echo "Error: ModelSim Nix shell file not found: $NIX_SHELL_FILE" >&2
        exit 1
    fi

    # Rebuild original bash CLI flags for clean re-entry
    REEXEC_FLAGS=("--tier" "$TIER")
    [[ $RTL_ONLY -eq 1 ]] && REEXEC_FLAGS+=("--rtl-only")
    [[ $LINT_ONLY -eq 1 ]] && REEXEC_FLAGS+=("--lint-only")
    [[ $STRICT -eq 1 ]] && REEXEC_FLAGS+=("--strict")
    [[ $KEEP_TMP -eq 1 ]] && REEXEC_FLAGS+=("--keep-tmp")

    CMD_STR="$(printf '%q ' "$0" "${REEXEC_FLAGS[@]}")"
    exec nix-shell "$NIX_SHELL_FILE" <<EOF
export E2E_IN_NIX_SHELL=1
exec bash $CMD_STR
EOF
fi

TMP_WORK="$(mktemp -d "${TMPDIR:-/tmp}/e2e_modelsim.XXXXXX")"
cleanup() {
    if [[ $KEEP_TMP -eq 0 ]]; then
        rm -rf "$TMP_WORK"
    else
        echo "Preserved temporary work directory: $TMP_WORK"
    fi
}
trap cleanup EXIT

python3 "${SCRIPT_DIR}/run_e2e.py" "${PY_ARGS[@]}" --work-dir "$TMP_WORK"
