#!/bin/sh
# Monta em site/ a demonstração estática publicada na Vercel: as mesmas telas, com as regras no navegador.
set -e
mkdir -p site
cp -R static site/
cat static/base.js demo/dados.js demo/demo.js > site/static/base.js
cp static/casa.html site/index.html
