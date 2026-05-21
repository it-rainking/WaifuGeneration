#!/bin/bash
# Pulizia semi-automatica del pod Stable Diffusion

WORKSPACE="/workspace/stable-diffusion-webui"
TMP_DIR="/workspace/tmp"
REPORT_FILE="/workspace/clean_report.txt"

echo "🧹 Pulizia iniziale: $(date)" > "$REPORT_FILE"

# 1️⃣ Cancellazione output
if [ -d "$WORKSPACE/output" ]; then
    OUTPUT_SIZE=$(du -sh "$WORKSPACE/output" | cut -f1)
    rm -rf "$WORKSPACE/output"/*
    echo "✅ Output cancellati ($OUTPUT_SIZE liberati)" >> "$REPORT_FILE"
fi

# 2️⃣ Cancellazione log
if [ -d "$WORKSPACE/log" ]; then
    LOG_SIZE=$(du -sh "$WORKSPACE/log" | cut -f1)
    rm -rf "$WORKSPACE/log"/*
    echo "✅ Log cancellati ($LOG_SIZE liberati)" >> "$REPORT_FILE"
fi

# 3️⃣ Pulizia tmp
if [ -d "$TMP_DIR" ]; then
    TMP_SIZE=$(du -sh "$TMP_DIR" | cut -f1)
    rm -rf "$TMP_DIR"/*
    echo "✅ /tmp cancellato ($TMP_SIZE liberati)" >> "$REPORT_FILE"
fi

# 4️⃣ Rilevamento duplicati ckpt vs safetensors
echo "🔍 Verifica checkpoint duplicati..." >> "$REPORT_FILE"
CKPT_DIR="$WORKSPACE/models"
DUPLICATES=0
for CKPT_FILE in "$CKPT_DIR"/*.ckpt; do
    BASENAME=$(basename "$CKPT_FILE" .ckpt)
    if [ -f "$CKPT_DIR/$BASENAME.safetensors" ]; then
        echo "⚠️ Duplice checkpoint trovato: $CKPT_FILE <-> $BASENAME.safetensors" >> "$REPORT_FILE"
        DUPLICATES=$((DUPLICATES+1))
    fi
done
echo "✅ Totale duplicati rilevati: $DUPLICATES" >> "$REPORT_FILE"

# 5️⃣ Report finale
TOTAL_SIZE=$(du -sh "$WORKSPACE" | cut -f1)
echo "📊 Dimensione totale workspace dopo pulizia: $TOTAL_SIZE" >> "$REPORT_FILE"

echo "🎉 Pulizia completata! Report disponibile in $REPORT_FILE"
