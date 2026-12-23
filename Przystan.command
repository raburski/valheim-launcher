#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")" || exit 1
python3 panel.py || read -r -p 'Nie udało się otworzyć panelu. Enter, aby zakończyć.'
