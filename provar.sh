#!/usr/bin/env bash
set -euo pipefail
mkdir -p evidencia
provar() {
  agent-browser open "http://127.0.0.1:8123/$1.html"
  agent-browser snapshot -i
  agent-browser screenshot "evidencia/$1-antes.png"
  agent-browser click "#somar"
  agent-browser screenshot "evidencia/$1-depois.png"
  lido=$(agent-browser get text "#total" | tr -d '\r\n ')
  echo "$1: depois do clique o total na tela é '$lido'"
}
provar boa
[ "$lido" = "1" ] || { echo "ERRO: a página boa não contou"; exit 1; }
provar defeito
[ "$lido" = "0" ] || { echo "ERRO: o defeito plantado não apareceu"; exit 1; }
agent-browser close
echo "PROVADO: a página boa passou e o defeito foi pego no navegador"
