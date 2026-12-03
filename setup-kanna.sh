#!/bin/bash
# setup-kanna.sh — prepara o Kanna-X no Python 3.10+ reaproveitando as VARs do
# CatUserbot (CAT_DIR) ou, na ausência dele, as variáveis de ambiente.
# Faz: venv + deps (requirements-py314.txt) + shim youtube_dl + jq local
#      + gera config.env preservando sessão/banco já existentes.
# Uso: ./setup-kanna.sh   (rode uma vez; depois use ./run-kanna.sh)

set -u
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CAT_DIR="${CAT_DIR:-$HOME/catuserbot}"
VENV="$DIR/.venv"
PY="$VENV/bin/python"
ENV_FILE="$DIR/config.env"

die() { echo "❌ $*" >&2; exit 1; }
ok()  { echo "✅ $*"; }
info(){ echo "ℹ️  $*"; }

echo "=== Setup Kanna-X (Python 3.14 + VARs do Cat ou ambiente) ==="

# 1. venv -----------------------------------------------------------------
if [[ ! -x "$PY" ]]; then
  info "criando venv em $VENV ..."
  python3 -m venv "$VENV" || die "falha ao criar venv"
  ok "venv criada"
else
  ok "venv já existe"
fi
SITE="$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')" \
  || die "falha ao descobrir o diretório site-packages"
"$PY" -m pip install -q --upgrade pip || die "falha no pip"

# 2. dependências ----------------------------------------------------------
info "instalando dependências (requirements-py314.txt, pode demorar) ..."
"$VENV/bin/pip" install -r "$DIR/requirements-py314.txt" || die "falha ao instalar requirements"
ok "dependências instaladas"

# 3. shim youtube_dl (plugin bot/utube_inline importa youtube_dl; usamos yt-dlp) --
info "criando shim de compatibilidade youtube_dl -> yt_dlp ..."
rm -rf "$SITE/youtube_dl"
mkdir -p "$SITE/youtube_dl"
cat > "$SITE/youtube_dl/__init__.py" <<'EOF'
# Shim: expõe a API do youtube_dl usando yt_dlp (Kanna-X py3.14).
from yt_dlp import YoutubeDL  # noqa
from yt_dlp import *  # noqa
from yt_dlp.utils import DownloadError, ExtractorError  # noqa
try:
    from yt_dlp.utils import GeoRestrictedError  # noqa
except ImportError:  # versões que renomearam
    class GeoRestrictedError(ExtractorError):  # noqa
        pass
EOF
cat > "$SITE/youtube_dl/utils.py" <<'EOF'
# Shim: youtube_dl.utils -> yt_dlp.utils
from yt_dlp.utils import *  # noqa
from yt_dlp.utils import DownloadError, ExtractorError  # noqa
try:
    from yt_dlp.utils import GeoRestrictedError  # noqa
except ImportError:
    class GeoRestrictedError(ExtractorError):  # noqa
        pass
EOF
"$PY" -c "import youtube_dl, youtube_dl.utils; print('shim youtube_dl OK:', youtube_dl.YoutubeDL)" \
  || die "shim youtube_dl falhou"
ok "shim youtube_dl OK"

# 4. jq local (init/checks.sh exige; sem root usamos binário estático) -----
if command -v jq >/dev/null 2>&1; then
  ok "jq já instalado no sistema"
else
  mkdir -p "$DIR/tools/bin"
  if [[ ! -x "$DIR/tools/bin/jq" ]]; then
    info "baixando jq estático para tools/bin/jq ..."
    curl -sSL -o "$DIR/tools/bin/jq" \
      "https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-linux64" \
      || die "falha ao baixar jq (sem internet?). Instale jq manualmente."
    chmod +x "$DIR/tools/bin/jq"
  fi
  ok "jq disponível em tools/bin/jq"
fi

# 5. ler VARs do Cat (ou do ambiente) ---------------------------------------
CAT_PY="${CAT_PY:-$CAT_DIR/.venv/bin/python}"
if [[ -x "$CAT_PY" && -f "$CAT_DIR/config.py" ]]; then
  info "lendo VARs do Cat ($CAT_DIR/config.py) ..."
  eval "$("$CAT_PY" - "$CAT_DIR" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
from config import Config
def q(v): return "'" + str(v).replace("'", "'\\''") + "'"
print(f"CAT_API_ID={Config.APP_ID}")
print(f"CAT_API_HASH={q(Config.API_HASH)}")
print(f"CAT_BOT_TOKEN={q(Config.TG_BOT_TOKEN)}")
print(f"CAT_STRING_SESSION={q(Config.STRING_SESSION)}")
print(f"CAT_CMD={q(Config.COMMAND_HAND_LER)}")
print(f"CAT_SUDO_CMD={q(Config.SUDO_COMMAND_HAND_LER)}")
print(f"CAT_DOWN={q(Config.TMP_DOWNLOAD_DIRECTORY)}")
EOF
  )" || die "falha ao ler config do Cat"
else
  info "Cat não encontrado em $CAT_DIR; usando variáveis de ambiente ..."
  CAT_API_ID="${CAT_API_ID:-${API_ID:-}}"
  CAT_API_HASH="${CAT_API_HASH:-${API_HASH:-}}"
  CAT_BOT_TOKEN="${CAT_BOT_TOKEN:-${BOT_TOKEN:-}}"
  CAT_STRING_SESSION="${CAT_STRING_SESSION:-${HU_STRING_SESSION:-}}"
  CAT_CMD="${CAT_CMD:-${CMD_TRIGGER:-.}}"
  CAT_SUDO_CMD="${CAT_SUDO_CMD:-${SUDO_TRIGGER:-!}}"
  CAT_DOWN="${CAT_DOWN:-${DOWN_PATH:-downloads/}}"
fi

[[ -n "${CAT_API_ID:-}" ]] || die "API_ID ausente (defina CAT_DIR ou API_ID)"
[[ -n "${CAT_API_HASH:-}" ]] || die "API_HASH ausente (defina CAT_DIR ou API_HASH)"

# 6. descobrir OWNER_ID + grupo de log -------------------------------------
DETECTED_OWNER="${OWNER_ID:-}"
DETECTED_LOG="${LOG_CHANNEL_ID:-}"
if [[ -f "$ENV_FILE" ]]; then
  DETECTED_OWNER="${DETECTED_OWNER:-$(grep -E '^OWNER_ID=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"')}"
  DETECTED_LOG="${DETECTED_LOG:-$(grep -E '^LOG_CHANNEL_ID=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"')}"
fi
if [[ -x "$CAT_PY" && -f "$CAT_DIR/config.py" ]]; then
  info "conectando com a sessão do Cat para descobrir OWNER_ID ..."
  eval "$("$CAT_PY" - "$CAT_DIR" <<'EOF'
import sys, sqlite3
sys.path.insert(0, sys.argv[1])
from config import Config
try:
    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession
    c = TelegramClient(StringSession(Config.STRING_SESSION), Config.APP_ID, Config.API_HASH)
    c.start()
    me = c.get_me()
    print(f"DETECTED_OWNER={me.id}")
    c.disconnect()
except Exception:
    print(f"DETECTED_OWNER=", file=sys.stderr)
try:
    con = sqlite3.connect(sys.argv[1] + "/catuserbot.db")
    cur = con.cursor()
    cur.execute("SELECT value FROM globals WHERE key='PRIVATE_GROUP_BOT_API_ID'")
    row = cur.fetchone()
    if row: print(f"DETECTED_LOG={row[0]}")
except Exception:
    pass
EOF
  )" 2>/dev/null || true
fi
[[ -n "$DETECTED_OWNER" ]] || die "OWNER_ID não detectado; defina OWNER_ID no ambiente ou em config.env"
[[ -n "$DETECTED_LOG" ]] || die "LOG_CHANNEL_ID não detectado; defina LOG_CHANNEL_ID no ambiente ou em config.env"
ok "OWNER_ID=$DETECTED_OWNER  LOG_GROUP=$DETECTED_LOG"

# 7. gerar config.env (preserva HU_STRING_SESSION/DATABASE_URL existentes) ---
OLD_HU=""; OLD_DB=""
if [[ -f "$ENV_FILE" ]]; then
  OLD_HU="$(grep -E '^HU_STRING_SESSION=' "$ENV_FILE" | cut -d= -f2- | tr -d '"')"
  OLD_DB="$(grep -E '^DATABASE_URL=' "$ENV_FILE" | cut -d= -f2- | tr -d '"')"
  cp "$ENV_FILE" "$ENV_FILE.bak"
  info "config.env existente salvo em config.env.bak"
fi

cat > "$ENV_FILE" <<EOF
# config.env — Kanna-X (gerado por setup-kanna.sh a partir das VARs do CatUserbot)
# API_ID / API_HASH / BOT_TOKEN reaproveitados do Cat.
# ATENÇÃO:
#  - HU_STRING_SESSION é Pyrogram e NÃO pode ser a STRING_SESSION do Cat
#    (Telethon). Gere com:  ./run-kanna.sh genstr
#  - DATABASE_URL precisa ser MongoDB (o Cat usa sqlite, não serve).
#    Crie grátis em https://cloud.mongodb.com/ e cole abaixo.

API_ID="${CAT_API_ID}"
API_HASH="${CAT_API_HASH}"

DATABASE_URL="${OLD_DB}"

LOG_CHANNEL_ID="${DETECTED_LOG}"

HU_STRING_SESSION="${OLD_HU}"

BOT_TOKEN="${CAT_BOT_TOKEN}"
OWNER_ID="${DETECTED_OWNER}"

LOAD_UNOFFICIAL_PLUGINS=true
CUSTOM_PLUGINS_REPO=false
WORKERS=""
DOWN_PATH="downloads/"
PREFERRED_LANGUAGE="pt"
CMD_TRIGGER="${CAT_CMD}"
SUDO_TRIGGER="${CAT_SUDO_CMD}"
UPSTREAM_REPO="https://github.com/fnixdev/Kanna-X"
FINISHED_PROGRESS_STR='█'
UNFINISHED_PROGRESS_STR='░'
EOF
chmod 600 "$ENV_FILE"
ok "config.env gerado (a partir das VARs do Cat)"

echo
echo "=== Próximos passos ==="
if [[ -z "$OLD_HU" ]]; then
  echo "1) Gere a sessão Pyrogram:  ./run-kanna.sh genstr   (use o MESMO api_id/api_hash)"
else
  echo "1) HU_STRING_SESSION já preenchida ✔"
fi
if [[ -z "$OLD_DB" ]]; then
  echo "2) Crie um MongoDB grátis em https://cloud.mongodb.com/ e cole a URL em config.env (DATABASE_URL)"
else
  echo "2) DATABASE_URL já preenchida ✔"
fi
echo "3) Inicie:  ./run-kanna.sh start"
