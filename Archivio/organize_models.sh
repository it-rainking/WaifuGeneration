#!/bin/bash
# 1. Definizione cartelle
SOURCE_DIRS=("/workspace/stable-diffusion-webui/models/Stable-diffusion")
TARGET_DIR="/workspace/stable-diffusion-webui/models/Stable-diffusion"

# 2. Creazione cartella modelli se non esiste
mkdir -p "$TARGET_DIR"

# 3. Ricerca modelli
echo "🔍 Scansione modelli nelle cartelle: ${SOURCE_DIRS[*]}"
MODEL_FILES=()
for DIR in "${SOURCE_DIRS[@]}"; do
    if [ -d "$DIR" ]; then
        while IFS= read -r -d '' file; do
            MODEL_FILES+=("$file")
        done < <(find "$DIR" -maxdepth 1 -type f \( -iname "*.ckpt" -o -iname "*.safetensors" \) -print0)
    fi
done

# 4. Lista dei modelli trovati
if [ ${#MODEL_FILES[@]} -eq 0 ]; then
    echo "❌ Nessun modello trovato nelle cartelle indicate."
    exit 0
fi

echo "✅ Modelli trovati:"
for i in "${!MODEL_FILES[@]}"; do
    echo "$((i+1))) ${MODEL_FILES[$i]}"
done

# 5. Chiede conferma
read -p "Vuoi spostare questi modelli in $TARGET_DIR? (y/n) " CONFIRM
if [[ "$CONFIRM" != "y" ]]; then
    echo "Operazione annullata."
    exit 0
fi

# 6. Sposta i file
for FILE in "${MODEL_FILES[@]}"; do
    mv "$FILE" "$TARGET_DIR/"
    echo "📦 Spostato: $FILE"
done

echo "🎉 Tutti i modelli sono stati organizzati correttamente!"
