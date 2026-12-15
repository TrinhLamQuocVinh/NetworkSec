#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

REDESIGN_ENV="${REDESIGN_ENV:-${PROJECT_DIR}/../redesign/.env}"
MIN_SEVERITY=""
SYNC_REDESIGN="true"
DISABLE_MODE="false"
ONE_ORIGIN_MODE="auto"

usage() {
  cat <<'EOF'
Usage: ./scripts/configure-telegram.sh [options]

Securely configures live Telegram ChatOps for NetworkSec (and optionally syncs redesign in
non-polling mode so only the NetworkSec bot container polls getUpdates), then
starts the stack with `--with-bot` and verifies Gate 6 + `/api/v1/telegram/status`.

Token input is read silently via stdin (`read -s`), never printed or passed via CLI args.

Options:
  --min-severity <level>  Set TELEGRAM_MIN_SEVERITY (low|medium|high|critical)
  --redesign-env <path>   Path to redesign .env (default: ../redesign/.env)
  --no-redesign-sync      Do not update redesign .env
  --1origin               Force compose.1origin.yaml overlay (auto-enabled when APP_URL is https://)
  --no-1origin            Do not pass compose.1origin.yaml overlay
  --disable               Stop bot container & switch redesign back to simulated mode
  -h, --help              Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --min-severity)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "[FAIL] --min-severity requires a value." >&2; exit 2; }
      case "$2" in
        low|medium|high|critical) MIN_SEVERITY="$2" ;;
        *) echo "[FAIL] Invalid severity '$2' (use: low, medium, high, critical)." >&2; exit 2 ;;
      esac
      shift 2
      ;;
    --redesign-env)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "[FAIL] --redesign-env requires a file path." >&2; exit 2; }
      REDESIGN_ENV="$2"
      shift 2
      ;;
    --no-redesign-sync)
      SYNC_REDESIGN="false"
      shift
      ;;
    --1origin)
      ONE_ORIGIN_MODE="true"
      shift
      ;;
    --no-1origin)
      ONE_ORIGIN_MODE="false"
      shift
      ;;
    --disable)
      DISABLE_MODE="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

resolve_use_1origin() {
  if [[ "${ONE_ORIGIN_MODE}" == "true" || "${ONE_ORIGIN_MODE}" == "false" ]]; then
    printf '%s\n' "${ONE_ORIGIN_MODE}"
    return 0
  fi
  if [[ -f "${PROJECT_DIR}/.env" ]]; then
    local app_url=""
    app_url="$(
      set -a
      # shellcheck disable=SC1091
      source "${PROJECT_DIR}/.env"
      set +a
      printf '%s' "${APP_URL:-}"
    )"
    if [[ "${app_url}" == https://* ]]; then
      printf 'true\n'
      return 0
    fi
  fi
  printf 'false\n'
}

USE_1ORIGIN="$(resolve_use_1origin)"
COMPOSE_ARGS=(-f compose.yaml)
if [[ "${USE_1ORIGIN}" == "true" ]]; then
  COMPOSE_ARGS+=(-f compose.1origin.yaml)
fi

PYTHON_BIN="${PROJECT_DIR}/.venv/bin/python"
if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi

if [[ "${DISABLE_MODE}" == "true" ]]; then
  echo "[INFO] Stopping NetworkSec Telegram bot container..."
  docker compose "${COMPOSE_ARGS[@]}" --profile notifications stop bot >/dev/null 2>&1 || true
  if [[ "${SYNC_REDESIGN}" == "true" && -f "${REDESIGN_ENV}" ]]; then
    "${PYTHON_BIN}" - "${REDESIGN_ENV}" <<'PY'
import datetime, os, shutil, sys
from pathlib import Path

env_path = Path(sys.argv[1])
ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
bak = env_path.with_name(f".env.bak.tg-disable.{ts}")
shutil.copy2(env_path, bak)
os.chmod(bak, 0o600)

updates = {"TELEGRAM_MODE": "simulated", "TELEGRAM_POLLING_ENABLED": "false"}
lines = env_path.read_text(encoding="utf-8").splitlines()
out, seen = [], set()
for line in lines:
    s = line.strip()
    if s and not s.startswith("#") and "=" in line:
        k = line.split("=", 1)[0].strip()
        if k in updates:
            out.append(f"{k}={updates[k]}")
            seen.add(k)
            continue
    out.append(line)
for k, v in updates.items():
    if k not in seen:
        out.append(f"{k}={v}")
env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
os.chmod(env_path, 0o600)
PY
    bash -n "${REDESIGN_ENV}"
    if systemctl --user list-unit-files nem-redesign.service >/dev/null 2>&1; then
      systemctl --user restart nem-redesign.service
    fi
    echo "[PASS] Switched redesign back to TELEGRAM_MODE=simulated (polling disabled)"
  fi
  echo "[PASS] Telegram bot stopped."
  exit 0
fi

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  echo "[FAIL] Missing ${PROJECT_DIR}/.env" >&2
  exit 1
fi

read -r -s -p "Enter TELEGRAM_BOT_TOKEN (input hidden): " TG_TOKEN_RAW
echo ""
TG_TOKEN="$(printf '%s' "${TG_TOKEN_RAW}" | tr -d '[:space:]')"
unset TG_TOKEN_RAW

if [[ -z "${TG_TOKEN}" ]] || ! [[ "${TG_TOKEN}" =~ ^[0-9]+:[A-Za-z0-9_-]{20,}$ ]]; then
  unset TG_TOKEN
  echo "[FAIL] Invalid Telegram bot token format (expected <digits>:<secret>)." >&2
  exit 1
fi

export TG_BOT_TOKEN_INPUT="${TG_TOKEN}"
unset TG_TOKEN

cleanup_secret_env() {
  unset TG_BOT_TOKEN_INPUT TG_CHAT_IDS_INPUT 2>/dev/null || true
}
trap cleanup_secret_env EXIT

echo "[INFO] Verifying bot token via Telegram getMe..."
BOT_USERNAME="$(
  "${PYTHON_BIN}" - <<'PY'
import json, os, re, sys, time, urllib.error, urllib.request

token = os.environ.get("TG_BOT_TOKEN_INPUT", "")

def redact(msg: str) -> str:
    cleaned = str(msg).replace(f"bot{token}", "bot[REDACTED]").replace(token, "[REDACTED]")
    return re.sub(r"bot\d+:[^\s/\"'?]+", "bot[REDACTED]", cleaned, flags=re.IGNORECASE)

data = None
last_exc = None
for attempt in range(1, 4):
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/getMe")
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        break
    except urllib.error.HTTPError as exc:
        print(f"ERROR: {redact(str(exc))}", file=sys.stderr)
        sys.exit(1)
    except (TimeoutError, urllib.error.URLError, OSError) as exc:
        last_exc = exc
        if attempt < 3:
            time.sleep(2)
    except Exception as exc:
        print(f"ERROR: {redact(str(exc))}", file=sys.stderr)
        sys.exit(1)

if data is None:
    print(f"ERROR: {redact(str(last_exc))}", file=sys.stderr)
    sys.exit(1)

if not data.get("ok"):
    print("ERROR: Telegram getMe returned ok=false", file=sys.stderr)
    sys.exit(1)

print(data.get("result", {}).get("username", "verified"))
PY
)"
echo "[PASS] Token verified for bot @${BOT_USERNAME}"

echo ""
echo "Enter ALLOWED_CHAT_IDS (comma-separated, e.g. 123456789 or -1001234567890)."
read -r -p "Press Enter to auto-detect from recent /start messages to @${BOT_USERNAME}: " CHAT_IDS_RAW
CHAT_IDS="$(printf '%s' "${CHAT_IDS_RAW}" | tr -d '[:space:]')"

if [[ -z "${CHAT_IDS}" ]]; then
  echo "[INFO] Temporarily stopping any running bot container to avoid 409 Conflict on getUpdates..."
  docker compose "${COMPOSE_ARGS[@]}" --profile notifications stop bot >/dev/null 2>&1 || true

  CANDIDATES_TEXT="$(
    "${PYTHON_BIN}" - <<'PY'
import json, os, re, sys, time, urllib.error, urllib.request

token = os.environ.get("TG_BOT_TOKEN_INPUT", "")

def redact(msg: str) -> str:
    cleaned = str(msg).replace(f"bot{token}", "bot[REDACTED]").replace(token, "[REDACTED]")
    return re.sub(r"bot\d+:[^\s/\"'?]+", "bot[REDACTED]", cleaned, flags=re.IGNORECASE)

def mask_id(cid: str) -> str:
    if cid.startswith("-100") and len(cid) > 8:
        return f"-100***{cid[-4:]}"
    if cid.startswith("-") and len(cid) > 5:
        return f"-***{cid[-4:]}"
    if len(cid) > 4:
        return f"***{cid[-4:]}"
    return "***"

data = None
last_exc = None
for attempt in range(1, 4):
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/getUpdates?limit=20")
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        break
    except urllib.error.HTTPError as exc:
        print(f"ERROR: {redact(str(exc))}", file=sys.stderr)
        sys.exit(1)
    except (TimeoutError, urllib.error.URLError, OSError) as exc:
        last_exc = exc
        if attempt < 3:
            time.sleep(2)
    except Exception as exc:
        print(f"ERROR: {redact(str(exc))}", file=sys.stderr)
        sys.exit(1)

if data is None:
    print(f"ERROR: {redact(str(last_exc))}", file=sys.stderr)
    sys.exit(1)

chats = {}
for upd in data.get("result", []):
    for key in ("message", "edited_message", "channel_post", "my_chat_member"):
        obj = upd.get(key)
        if isinstance(obj, dict) and isinstance(obj.get("chat"), dict):
            chat = obj["chat"]
            cid = str(chat.get("id", ""))
            if cid:
                label = chat.get("title") or " ".join(
                    p for p in (chat.get("first_name"), chat.get("last_name")) if p
                ) or chat.get("username") or "unknown"
                ctype = chat.get("type", "unknown")
                chats[cid] = (ctype, label, mask_id(cid))

if not chats:
    sys.exit(2)

for idx, (cid, (ctype, label, masked)) in enumerate(chats.items(), start=1):
    print(f"{idx}|{cid}|{ctype}|{label}|{masked}")
PY
  )" || DETECT_RC=$?
  DETECT_RC="${DETECT_RC:-0}"

  if [[ "${DETECT_RC}" -eq 2 || -z "${CANDIDATES_TEXT}" ]]; then
    echo "[FAIL] No recent chat updates found for @${BOT_USERNAME}." >&2
    echo "Open Telegram, send /start to @${BOT_USERNAME}, then run this script again." >&2
    exit 1
  elif [[ "${DETECT_RC}" -ne 0 ]]; then
    exit 1
  fi

  echo "Detected Telegram chats:"
  mapfile -t CAND_LINES <<< "${CANDIDATES_TEXT}"
  for line in "${CAND_LINES[@]}"; do
    IFS='|' read -r idx _cid ctype label masked <<< "${line}"
    echo "  [${idx}] ${label} (type=${ctype}, id=${masked})"
  done

  if [[ "${#CAND_LINES[@]}" -eq 1 ]]; then
    read -r -p "Press Enter to select [1], or enter Chat ID(s): " PICK_RAW
    PICK="$(printf '%s' "${PICK_RAW}" | tr -d '[:space:]')"
    if [[ -z "${PICK}" ]]; then
      PICK="1"
    fi
  else
    read -r -p "Select index (e.g. 1 or 1,2) or enter Chat ID(s): " PICK_RAW
    PICK="$(printf '%s' "${PICK_RAW}" | tr -d '[:space:]')"
  fi

  if [[ "${PICK}" =~ ^[0-9]+(,[0-9]+)*$ ]] && [[ "${#PICK}" -le 12 ]]; then
    SELECTED_IDS=""
    IFS=',' read -ra PICK_IDXS <<< "${PICK}"
    for p in "${PICK_IDXS[@]}"; do
      MATCHED=""
      for line in "${CAND_LINES[@]}"; do
        IFS='|' read -r idx cid _rest <<< "${line}"
        if [[ "${idx}" == "${p}" ]]; then
          MATCHED="${cid}"
          break
        fi
      done
      if [[ -n "${MATCHED}" ]]; then
        SELECTED_IDS="${SELECTED_IDS:+${SELECTED_IDS},}${MATCHED}"
      fi
    done
    if [[ -n "${SELECTED_IDS}" ]]; then
      CHAT_IDS="${SELECTED_IDS}"
    else
      CHAT_IDS="${PICK}"
    fi
  else
    CHAT_IDS="${PICK}"
  fi
fi

if ! [[ "${CHAT_IDS}" =~ ^-?[0-9]+(,-?[0-9]+)*$ ]]; then
  echo "[FAIL] Invalid ALLOWED_CHAT_IDS format (expected comma-separated integers)." >&2
  exit 1
fi

export TG_CHAT_IDS_INPUT="${CHAT_IDS}"

echo "[INFO] Updating ${PROJECT_DIR}/.env (mode 0600)..."
"${PYTHON_BIN}" - "${PROJECT_DIR}/.env" "${MIN_SEVERITY}" <<'PY'
import datetime, os, shutil, sys
from pathlib import Path

env_path = Path(sys.argv[1])
min_sev = sys.argv[2].strip()
ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
bak = env_path.with_name(f".env.bak.tg.{ts}")
shutil.copy2(env_path, bak)
os.chmod(bak, 0o600)

updates = {
    "TELEGRAM_BOT_TOKEN": os.environ["TG_BOT_TOKEN_INPUT"],
    "ALLOWED_CHAT_IDS": os.environ["TG_CHAT_IDS_INPUT"],
}
if min_sev:
    updates["TELEGRAM_MIN_SEVERITY"] = min_sev

lines = env_path.read_text(encoding="utf-8").splitlines()
out, seen = [], set()
for line in lines:
    s = line.strip()
    if s and not s.startswith("#") and "=" in line:
        k = line.split("=", 1)[0].strip()
        if k in updates:
            out.append(f"{k}={updates[k]}")
            seen.add(k)
            continue
    out.append(line)
for k, v in updates.items():
    if k not in seen:
        out.append(f"{k}={v}")

env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
os.chmod(env_path, 0o600)
PY
bash -n "${PROJECT_DIR}/.env"

if [[ "${SYNC_REDESIGN}" == "true" && -f "${REDESIGN_ENV}" ]]; then
  echo "[INFO] Syncing ${REDESIGN_ENV} (TELEGRAM_MODE=live, TELEGRAM_POLLING_ENABLED=false)..."
  "${PYTHON_BIN}" - "${REDESIGN_ENV}" "${MIN_SEVERITY}" <<'PY'
import datetime, os, shutil, sys
from pathlib import Path

env_path = Path(sys.argv[1])
min_sev = sys.argv[2].strip()
ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
bak = env_path.with_name(f".env.bak.tg.{ts}")
shutil.copy2(env_path, bak)
os.chmod(bak, 0o600)

updates = {
    "TELEGRAM_MODE": "live",
    "TELEGRAM_BOT_TOKEN": os.environ["TG_BOT_TOKEN_INPUT"],
    "TELEGRAM_ALLOWED_CHAT_IDS": os.environ["TG_CHAT_IDS_INPUT"],
    "TELEGRAM_POLLING_ENABLED": "false",
}
if min_sev:
    updates["TELEGRAM_MIN_SEVERITY"] = min_sev

lines = env_path.read_text(encoding="utf-8").splitlines()
out, seen = [], set()
for line in lines:
    s = line.strip()
    if s and not s.startswith("#") and "=" in line:
        k = line.split("=", 1)[0].strip()
        if k in updates:
            out.append(f"{k}={updates[k]}")
            seen.add(k)
            continue
    out.append(line)
for k, v in updates.items():
    if k not in seen:
        out.append(f"{k}={v}")

env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
os.chmod(env_path, 0o600)
PY
  bash -n "${REDESIGN_ENV}"
  if systemctl --user list-unit-files nem-redesign.service >/dev/null 2>&1; then
    systemctl --user restart nem-redesign.service
    systemctl --user is-active --quiet nem-redesign.service
    echo "[PASS] Restarted nem-redesign.service"
  fi
fi

cleanup_secret_env

LAB_UP_ARGS=(--with-bot --no-build)
if [[ "${USE_1ORIGIN}" == "true" ]]; then
  LAB_UP_ARGS+=(--1origin)
fi
echo "[INFO] Starting NetworkSec stack (${LAB_UP_ARGS[*]})..."
"${SCRIPT_DIR}/lab-up.sh" "${LAB_UP_ARGS[@]}"

echo "[INFO] Checking /api/v1/telegram/status..."
(
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
  STATUS_URL="${APP_URL%/}/api/v1/telegram/status"
  if [[ "${STATUS_URL}" != https://* && "${STATUS_URL}" != http://* ]]; then
    STATUS_URL="http://127.0.0.1:8000/api/v1/telegram/status"
  fi
  RESP_JSON="$(curl -fsS --max-time 5 -H "Authorization: Bearer ${API_BEARER_TOKEN:-}" "${STATUS_URL}")"
  "${PYTHON_BIN}" -c 'import json, sys; d=json.loads(sys.argv[1]); print(json.dumps({k: d.get(k) for k in ("mode","configured","bot_username","allowed_chat_ids_masked","min_severity")}, ensure_ascii=False))' "${RESP_JSON}"
)

PUBLIC_APP_URL="http://127.0.0.1:8000"
if [[ -f "${PROJECT_DIR}/.env" ]]; then
  ENV_APP_URL="$(
    set -a
    # shellcheck disable=SC1091
    source "${PROJECT_DIR}/.env"
    set +a
    printf '%s' "${APP_URL:-}"
  )"
  if [[ "${ENV_APP_URL}" == https://* || "${ENV_APP_URL}" == http://* ]]; then
    PUBLIC_APP_URL="${ENV_APP_URL%/}"
  fi
fi

echo ""
echo "=== Telegram ChatOps Ready ==="
echo "1. Open Telegram and send '/status' to @${BOT_USERNAME}"
echo "2. Or open ${PUBLIC_APP_URL}/console -> Telegram tab -> Send Test"
