#!/usr/bin/env bash
# Abre o Leads CNPJ no Linux. Na primeira vez cria o ambiente com as dependencias.
set -e
cd "$(dirname "$(readlink -f "$0")")"
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/leads-cnpj-venv"

if ! command -v python3 >/dev/null; then
    echo "O Python 3 não está instalado. No Ubuntu/Debian: sudo apt install python3 python3-venv"
    read -rp "Aperte Enter para fechar." _; exit 1
fi
if [ ! -x "$VENV/bin/python" ]; then
    echo "Preparando o programa pela primeira vez. Isso leva alguns minutos, aguarde..."
    if ! python3 -m venv "$VENV" || ! "$VENV/bin/pip" install --quiet -r requirements.txt; then
        rm -rf "$VENV"
        echo
        echo "Não consegui preparar o programa. No Ubuntu/Debian, instale: sudo apt install python3-venv"
        echo "Se continuar, abra um chamado em https://github.com/renanstreckdonato/leads-cnpj/issues"
        read -rp "Aperte Enter para fechar." _; exit 1
    fi
fi
echo
echo "O Leads CNPJ vai abrir no navegador."
echo "Deixe esta janela aberta enquanto usa. Para encerrar, feche esta janela ou aperte Ctrl+C."
echo
exec "$VENV/bin/python" -m streamlit run app.py
