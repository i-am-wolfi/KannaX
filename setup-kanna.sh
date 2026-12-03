#!/bin/bash
# setup-kanna.sh — prepara o Kanna-X (venv + deps + shims), sem depender de outro bot.
# Se config.env não existir, cria uma cópia de config.env.sample para você preencher.
# Uso: ./setup-kanna.sh   (rode uma vez; depois use ./run-kanna.sh)

set -u
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$DIR/.venv"
PY="$VENV/bin/python"
ENV_FILE="$DIR/config.env"

die() { echo "❌ $*" >&2; exit 1; }
ok()  { echo "✅ $*"; }
info(){ echo "ℹ️  $*"; }

echo "=== Setup Kanna-X (ambiente local, independente) ==="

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

# 5. config.env ------------------------------------------------------------
# Nunca mexe num config.env existente: ele é só seu.
if [[ -f "$ENV_FILE" ]]; then
  ok "config.env já existe (mantido intacto)"
else
  [[ -f "$DIR/config.env.sample" ]] || die "config.env.sample não encontrado"
  cp "$DIR/config.env.sample" "$ENV_FILE"
  sed -i '/^_____REMOVE_____THIS_____LINE_____=/d' "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  ok "config.env criado a partir de config.env.sample"
fi

echo
echo "=== Próximos passos ==="
echo "1) Edite config.env com SUAS credenciais (my.telegram.org, botfather, MongoDB)."
echo "2) Gere a sessão Pyrogram com os mesmos API_ID/API_HASH: ./run-kanna.sh genstr"
echo "3) Inicie: ./run-kanna.sh start"
