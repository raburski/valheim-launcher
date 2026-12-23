#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/../src" || exit 1
python3 launcher.py
read -r -p "Enter, aby zamknąć okno. "
