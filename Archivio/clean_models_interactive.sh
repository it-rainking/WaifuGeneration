#!/bin/bash
# Script interattivo per pulizia modelli Stable Diffusion con controllo duplicati

MODEL_DIR="/workspace/stable-diffusion-webui/models/Stable-diffusion"
BACKUP_DIR="/workspace/backup_models/Stable-diffusion"

mkdir -p "$BACKUP_DIR"

echo "🔍 Scansione dei modelli nella cartella $MODEL_DIR ..."

# Trova tutti i file .ckpt e .safetensors
for CKPT in "$MODEL_DIR"/*.ckpt; do
    [ -e "$CKPT" ] || continue
    BASE=$(basename "$CKPT" .ckpt)
    SAFETENSORS="$MODEL_DIR/$BASE.safetensors"

    if [ -f "$SAFETENSORS" ]; then
        echo ""
        echo "⚠️ Duplicato trovato: $BASE.ckpt <-> $BASE.safetensors"
        echo "Puoi decidere cosa fare con ciascun file."
        
        # CKPT
        while true; do
            read -p "CKPT $BASE.ckpt: [b] Backup, [d] Cancella, [n] Niente: " CHOICE
            case "$CHOICE" in
                b|B)
                    mv "$CKPT" "$BACKUP_DIR/"
                    echo "✅ Spostato CKPT in backup."
                    break
                    ;;
                d|D)
                    rm "$CKPT"
                    echo "❌ CKPT cancellato."
                    break
                    ;;
                n|N)
                    echo "ℹ️ CKPT lasciato."
                    break
                    ;;
                *)
                    echo "⚠️ Scelta non valida. Riprova."
                    ;;
            esac
        done

        # SAFETENSORS
        while true; do
            read -p "SAFETENSORS $BASE.safetensors: [b] Backup, [d] Cancella, [n] Niente: " CHOICE
            case "$CHOICE" in
                b|B)
                    mv "$SAFETENSORS" "$BACKUP_DIR/"
                    echo "✅ Spostato SAFETENSORS in backup."
                    break
                    ;;
                d|D)
                    rm "$SAFETENSORS"
                    echo "❌ SAFETENSORS cancellato."
                    break
                    ;;
                n|N)
                    echo "ℹ️ SAFETENSORS lasciato."
                    break
                    ;;
                *)
                    echo "⚠️ Scelta non valida. Riprova."
                    ;;
            esac
        done

    else
        # File singolo, senza duplicato
        while true; do
            read -p "Modello $BASE.ckpt (nessun duplicato): [b] Backup, [d] Cancella, [n] Niente: " CHOICE
            case "$CHOICE" in
                b|B)
                    mv "$CKPT" "$BACKUP_DIR/"
                    echo "✅ Spostato in backup."
                    break
                    ;;
                d|D)
                    rm "$CKPT"
                    echo "❌ Modello cancellato."
                    break
                    ;;
                n|N)
                    echo "ℹ️ Nessuna azione."
                    break
                    ;;
                *)
                    echo "⚠️ Scelta non valida. Riprova."
                    ;;
            esac
        done
    fi
done

# Controllo dei .safetensors senza CKPT corrispondente
for SAFETENSORS in "$MODEL_DIR"/*.safetensors; do
    [ -e "$SAFETENSORS" ] || continue
    BASE=$(basename "$SAFETENSORS" .safetensors)
    CKPT="$MODEL_DIR/$BASE.ckpt"
    if [ ! -f "$CKPT" ]; then
        while true; do
            read -p "Modello $BASE.safetensors (nessun CKPT): [b] Backup, [d] Cancella, [n] Niente: " CHOICE
            case "$CHOICE" in
                b|B)
                    mv "$SAFETENSORS" "$BACKUP_DIR/"
                    echo "✅ Spostato in backup."
                    break
                    ;;
                d|D)
                    rm "$SAFETENSORS"
                    echo "❌ Modello cancellato."
                    break
                    ;;
                n|N)
                    echo "ℹ️ Nessuna azione."
                    break
                    ;;
                *)
                    echo "⚠️ Scelta non valida. Riprova."
                    ;;
            esac
        done
    fi
done

echo ""
echo "🎉 Pulizia completata. Tutti i modelli processati."
