#!/usr/bin/env bash
# Instalador do Leads CNPJ para Linux:
#   curl -fsSL https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/instalar.sh | bash
# Baixa o programa, prepara as dependencias e cria o atalho no menu de aplicativos.
# Rodar de novo atualiza para a versao mais recente; dados e configuracoes ficam onde estao.
set -e
DESTINO="${XDG_DATA_HOME:-$HOME/.local/share}/leads-cnpj"
ZIP="https://github.com/renanstreckdonato/leads-cnpj/archive/refs/heads/main.zip"

if ! command -v python3 >/dev/null || ! python3 -c "import venv, ensurepip" 2>/dev/null; then
    echo "Falta o Python 3 com venv. No Ubuntu/Debian rode:"
    echo "    sudo apt install python3 python3-venv python3-tk"
    echo "e depois rode este instalador de novo."
    exit 1
fi

echo "1/3 Baixando o programa..."
mkdir -p "$DESTINO"
# o proprio Python baixa e descompacta: nao depende de curl, wget nem unzip
python3 - "$ZIP" "$DESTINO" <<'PY'
import io, shutil, sys, tempfile, urllib.request, zipfile
from pathlib import Path
dados = urllib.request.urlopen(sys.argv[1], timeout=120).read()
with tempfile.TemporaryDirectory() as tmp:
    zipfile.ZipFile(io.BytesIO(dados)).extractall(tmp)
    shutil.copytree(next(Path(tmp).iterdir()), sys.argv[2], dirs_exist_ok=True)
PY
chmod +x "$DESTINO/iniciar.sh"

echo "2/3 Instalando os componentes (alguns minutos na primeira vez)..."
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/leads-cnpj-venv"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet -r "$DESTINO/requirements.txt"

echo "3/3 Criando o atalho..."
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS"
cat > "$APPS/leads-cnpj.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Leads CNPJ
Comment=Listas de empresas a partir dos dados abertos da Receita Federal
Exec=$DESTINO/iniciar.sh
Icon=$DESTINO/docs/icone.png
Terminal=true
Categories=Office;
DESK

python3 -c "import tkinter" 2>/dev/null || \
    echo "Aviso: sem o pacote python3-tk o botão Escolher pasta não abre (dá para digitar o caminho)."
echo
echo "Pronto. Abra o Leads CNPJ pelo menu de aplicativos ou rode: $DESTINO/iniciar.sh"
