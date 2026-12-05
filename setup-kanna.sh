#!/bin/bash
# setup-kanna.sh — prepara o Kanna-X (venv + deps + shims) em várias distros.
# Detecta a distro para instalar pacotes de sistema quando necessário.
# Se config.env já existir, nunca mexe nele.
# Uso: ./setup-kanna.sh   (rode uma vez; depois use ./run-kanna.sh)

set -u
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$DIR/.venv"
PY="$VENV/bin/python"
ENV_FILE="$DIR/config.env"
SAMPLE="$DIR/config.env.sample"

DISTRO_ID="unknown"
DISTRO_FAMILY="unknown"

die() { echo "❌ $*" >&2; exit 1; }
ok()  { echo "✅ $*"; }
info(){ echo "ℹ️  $*"; }

_detect_distro() {
  if [[ -f /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    DISTRO_ID="${ID:-unknown}"
    case "$DISTRO_ID" in
      debian|ubuntu|linuxmint|pop|raspbian|zorin) DISTRO_FAMILY=debian ;;
      arch|manjaro|endeavouros|artix) DISTRO_FAMILY=arch ;;
      alpine) DISTRO_FAMILY=alpine ;;
      fedora|rhel|centos|rocky|almalinux|nobara) DISTRO_FAMILY=fedora ;;
      void) DISTRO_FAMILY=void ;;
      *) DISTRO_FAMILY=unknown ;;
    esac
  fi
}

# Instala pacotes do sistema (se houver sudo); senão só avisa.
_pkg_install() {
  local pkgs="$*"
  command -v sudo >/dev/null 2>&1 || die "sem sudo; instale manualmente: $pkgs"
  case "$DISTRO_FAMILY" in
    debian) sudo apt-get update -qq && sudo apt-get install -y $pkgs ;;
    arch)   sudo pacman -S --noconfirm $pkgs ;;
    alpine) sudo apk add --no-cache $pkgs ;;
    fedora) sudo dnf install -y $pkgs ;;
    void)   sudo xbps-install -Sy $pkgs ;;
    *)      die "distro $DISTRO_ID não mapeada; instale manualmente: $pkgs" ;;
  esac
}

_detect_distro
echo "=== Setup Kanna-X ($DISTRO_ID / $(uname -m)) ==="

# 1. venv -----------------------------------------------------------------
if [[ ! -x "$PY" ]]; then
  info "criando venv em $VENV ..."
  if ! python3 -m venv "$VENV" 2>/dev/null; then
    case "$DISTRO_FAMILY" in
      debian) _pkg_install python3-venv python3-pip ;;
      arch)   _pkg_install python ;;
      alpine) _pkg_install py3-virtualenv py3-pip ;;
      fedora) _pkg_install python3-pip python3-virtualenv ;;
      void)   _pkg_install python3-virtualenv ;;
      *)      die "python3 -m venv falhou; instale o módulo venv da sua distro" ;;
    esac
    python3 -m venv "$VENV" || die "falha ao criar venv"
  fi
  ok "venv criada"
else
  ok "venv já existe"
fi

# venvs criadas sem pip (ex.: --without-pip) são comuns em imagens mínimas
if ! "$PY" -m pip --version >/dev/null 2>&1; then
  info "pip ausente na venv; rodando ensurepip ..."
  "$PY" -m ensurepip --upgrade || die "ensurepip falhou (instale python3-venv/python3-pip)"
fi
SITE="$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')" \
  || die "falha ao descobrir o diretório site-packages"
"$PY" -m pip install -q --upgrade pip || die "falha no pip"

# 2. dependências ----------------------------------------------------------
info "instalando dependências (requirements-py314.txt, pode demorar) ..."
"$VENV/bin/pip" install -r "$DIR/requirements-py314.txt" || die "falha ao instalar requirements"
ok "dependências instaladas"

# 3. shim youtube_dl -------------------------------------------------------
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

# 4. jq local --------------------------------------------------------------
if command -v jq >/dev/null 2>&1; then
  ok "jq já instalado no sistema"
else
  mkdir -p "$DIR/tools/bin"
  if [[ ! -x "$DIR/tools/bin/jq" ]] || ! "$DIR/tools/bin/jq" --version >/dev/null 2>&1; then
    case "$(uname -m)" in
      x86_64|amd64)   JQ_ASSET=jq-linux64 ;;
      aarch64|arm64)  JQ_ASSET=jq-linux-arm64 ;;
      armv7l|armhf)   JQ_ASSET=jq-linux-armhf ;;
      *)              JQ_ASSET= ;;
    esac
    if [[ -n "$JQ_ASSET" ]]; then
      info "baixando jq estático ($JQ_ASSET) para tools/bin/jq ..."
      curl -sSL -o "$DIR/tools/bin/jq" \
        "https://github.com/jqlang/jq/releases/download/jq-1.7.1/$JQ_ASSET" \
        || die "falha ao baixar jq"
      chmod +x "$DIR/tools/bin/jq"
      if ! "$DIR/tools/bin/jq" --version >/dev/null 2>&1; then
        rm -f "$DIR/tools/bin/jq"
        info "binário incompatível; instalando jq via pacote do sistema ..."
        _pkg_install jq
      fi
    else
      info "arquitetura $(uname -m) sem binário conhecido; instalando jq via pacote ..."
      _pkg_install jq
    fi
  fi
  ok "jq disponível"
fi

# 5. config.env ------------------------------------------------------------
# Nunca mexe num config.env existente: ele é só seu.
if [[ -f "$ENV_FILE" ]]; then
  ok "config.env já existe (mantido intacto)"
else
  if [[ ! -f "$SAMPLE" ]]; then
    (cd "$DIR" && git checkout -- config.env.sample) 2>/dev/null || true
  fi
  if [[ -f "$SAMPLE" ]]; then
    cp "$SAMPLE" "$ENV_FILE"
    sed -i '/^_____REMOVE_____THIS_____LINE_____=/d' "$ENV_FILE"
  else
    cat > "$ENV_FILE" <<'EOF'
# config.env — Kanna-X (preencha com suas próprias credenciais)
API_ID=""
API_HASH=""
DATABASE_URL=""
LOG_CHANNEL_ID=""
HU_STRING_SESSION=""
BOT_TOKEN=""
OWNER_ID=""
LOAD_UNOFFICIAL_PLUGINS=true
DOWN_PATH="downloads/"
PREFERRED_LANGUAGE="pt"
CMD_TRIGGER="."
SUDO_TRIGGER="!"
UPSTREAM_REPO="https://github.com/i-am-wolfi/KannaX"
EOF
  fi
  chmod 600 "$ENV_FILE"
  ok "config.env criado — preencha antes de iniciar"
fi

echo
echo "=== Próximos passos ==="
echo "1) Confira config.env (API_ID/API_HASH/DATABASE_URL/sessão)."
echo "2) Gere a sessão Pyrogram com os mesmos API_ID/API_HASH: ./run-kanna.sh genstr"
echo "3) Inicie: ./run-kanna.sh start"
