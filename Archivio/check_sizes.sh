#!/bin/bash
# Scansione avanzata delle dimensioni delle cartelle in MB
# Ordina dal più pesante al più leggero

BASE_DIR="/"

echo "🔍 Scansione ricorsiva di $BASE_DIR..."

# Trova tutte le cartelle, calcola dimensioni e ordina
du -sm "$BASE_DIR"/* | sort -nr | while read SIZE DIR; do
    echo "$DIR : ${SIZE}MB"
done

echo "✅ Scansione completata."
