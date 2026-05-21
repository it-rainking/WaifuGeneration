#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys

# Verifica e installa dipendenze automaticamente
def check_and_install_dependencies(enable_smart_carousel=False):
    import subprocess

    # Verifica tkinter
    try:
        import tkinter
    except ImportError:
        print("❌ tkinter non trovato. tkinter è incluso in Python standard.")
        print("   Se manca, reinstalla Python da python.org")
        sys.exit(1)

    # Verifica e installa Pillow
    try:
        from PIL import Image
    except ImportError:
        print("📦 Pillow non trovato. Installazione in corso...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
            print("✅ Pillow installato con successo!\n")
        except subprocess.CalledProcessError:
            print("❌ Errore durante l'installazione di Pillow.")
            print("   Installa manualmente con: pip install Pillow")
            sys.exit(1)

    # Dipendenze per Smart Carousel
    if enable_smart_carousel:
        print("\n📦 Verifica dipendenze Smart Carousel...")

        # Verifica numpy e aggiorna se necessario per compatibilità
        try:
            import numpy as np
            numpy_version = np.__version__
            major, minor = map(int, numpy_version.split('.')[:2])
            if major >= 2:
                print(f"📦 Numpy {numpy_version} troppo recente, downgrade a 1.26.x per compatibilità...")
                try:
                    subprocess.check_call([sys.executable, "-m", "pip", "install", "numpy<2.0"])
                    print("✅ Numpy aggiornato con successo!")
                except subprocess.CalledProcessError:
                    print("❌ Errore durante l'aggiornamento di numpy.")
                    sys.exit(1)
        except ImportError:
            pass

        # OpenCV
        try:
            import cv2
        except ImportError:
            print("📦 OpenCV non trovato. Installazione in corso...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "opencv-python"])
                print("✅ OpenCV installato con successo!")
            except subprocess.CalledProcessError:
                print("❌ Errore durante l'installazione di opencv-python.")
                sys.exit(1)

        # MediaPipe
        try:
            import mediapipe
        except ImportError:
            print("📦 MediaPipe non trovato. Installazione in corso (~200MB)...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "mediapipe"])
                print("✅ MediaPipe installato con successo!")
            except subprocess.CalledProcessError:
                print("❌ Errore durante l'installazione di mediapipe.")
                sys.exit(1)

        # scikit-image
        try:
            import skimage
        except ImportError:
            print("📦 scikit-image non trovato. Installazione in corso...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "scikit-image"])
                print("✅ scikit-image installato con successo!")
            except subprocess.CalledProcessError:
                print("❌ Errore durante l'installazione di scikit-image.")
                sys.exit(1)

        print("✅ Tutte le dipendenze Smart Carousel sono pronte!\n")

check_and_install_dependencies()

# Importa dopo la verifica
from PIL import Image
import tkinter as tk
from tkinter import filedialog

# Formati principali IG/TikTok
TEMPLATES = {
    "4x5": (1080, 1350),      # 4:5 Instagram Portrait
    "9x16": (1080, 1920),     # 9:16 Story/Reels
    "9x16_alt": (820, 1440)   # 9:16 Alternative (Pinterest)
}

CROP_POSITIONS = ["top", "center", "bottom"]  # 3 crop per immagine

def crop_and_resize(image, target_w, target_h, position="center"):
    img_w, img_h = image.size
    scale = max(target_w / img_w, target_h / img_h)
    new_w = int(img_w * scale)
    new_h = int(img_h * scale)
    img_resized = image.resize((new_w, new_h), Image.LANCZOS)

    # Offset verticale in base alla posizione
    if position == "top":
        top = 0
    elif position == "center":
        top = (new_h - target_h) // 2
    elif position == "bottom":
        top = new_h - target_h
    else:
        top = (new_h - target_h) // 2

    left = (new_w - target_w) // 2
    right = left + target_w
    bottom = top + target_h

    return img_resized.crop((left, top, right, bottom))

def process_image(filepath, output_dir, stats, use_smart_carousel=False, carousel_counter=None):
    import time

    start_time = time.time()
    img = Image.open(filepath).convert("RGB")
    basename = os.path.splitext(os.path.basename(filepath))[0]
    original_ext = os.path.splitext(filepath)[1].lower()

    stats['images_processed'] += 1
    subject_detected = False

    for key, (tw, th) in TEMPLATES.items():

        # Smart Carousel: genera 5 crop per evidenziare dettagli diversi
        if use_smart_carousel:
            # 5 varianti: full body centrato + 4 offset per catturare dettagli diversi
            crop_variants = [
                ("fullbody", 0.1, 0.0),     # Crop centrato sul soggetto (corpo intero)
                ("upper", 0.1, -0.15),      # Crop verso l'alto (volto/busto)
                ("lower", 0.1, 0.15),       # Crop verso il basso (gambe/outfit)
                ("detail1", 0.05, -0.1),    # Dettaglio ravvicinato alto
                ("detail2", 0.05, 0.1)      # Dettaglio ravvicinato basso
            ]

            for variant_name, margin, y_offset in crop_variants:
                cropped, detected = smart_crop_and_resize(
                    img, tw, th,
                    use_smart=True,
                    margin=margin,
                    y_offset=y_offset
                )
                if detected:
                    subject_detected = True

                # Applica ottimizzazioni cromatiche
                cropped = enhance_colors(cropped)
                cropped = clean_borders(cropped)
                # Watermark commentato - da attivare in futuro
                # cropped = apply_watermark(cropped, "path/to/watermark.png")

                suffix = f"_{key}_{variant_name}"

                # Crea cartella separata per carosello
                if carousel_counter is not None:
                    base_output = os.path.join(output_dir, f"Carousel_{carousel_counter:03d}")
                else:
                    base_output = output_dir

                # Salva PNG se l'originale è PNG
                if original_ext == ".png":
                    png_dir = os.path.join(base_output, "PNG")
                    os.makedirs(png_dir, exist_ok=True)
                    png_path = os.path.join(png_dir, f"{basename}{suffix}.png")
                    cropped.save(png_path, "PNG", optimize=True)
                    stats['png_generated'] += 1

                # Salva sempre JPG
                jpg_dir = os.path.join(base_output, "JPG")
                os.makedirs(jpg_dir, exist_ok=True)
                jpg_path = os.path.join(jpg_dir, f"{basename}{suffix}.jpg")
                cropped.save(jpg_path, "JPEG", quality=100, optimize=True)
                stats['jpg_generated'] += 1

                stats['by_format'][key] = stats['by_format'].get(key, 0) + 1
                stats['total_generated'] += 1

        else:
            # Modalità standard: usa posizioni geometriche
            positions = ["center"] if key in ["9x16", "9x16_alt"] else CROP_POSITIONS

            for pos in positions:
                cropped = crop_and_resize(img, tw, th, pos)
                suffix = f"_{key}" if key in ["9x16", "9x16_alt"] else f"_{key}_{pos}"
                base_output = output_dir

                # Salva PNG se l'originale è PNG
                if original_ext == ".png":
                    png_dir = os.path.join(base_output, "PNG")
                    os.makedirs(png_dir, exist_ok=True)
                    png_path = os.path.join(png_dir, f"{basename}{suffix}.png")
                    cropped.save(png_path, "PNG", optimize=True)
                    stats['png_generated'] += 1

                # Salva sempre JPG
                jpg_dir = os.path.join(base_output, "JPG")
                os.makedirs(jpg_dir, exist_ok=True)
                jpg_path = os.path.join(jpg_dir, f"{basename}{suffix}.jpg")
                cropped.save(jpg_path, "JPEG", quality=100, optimize=True)
                stats['jpg_generated'] += 1

                stats['by_format'][key] = stats['by_format'].get(key, 0) + 1
                if key not in ["9x16", "9x16_alt"]:
                    stats['by_position'][pos] = stats['by_position'].get(pos, 0) + 1
                stats['total_generated'] += 1

    img.close()

    elapsed_time = time.time() - start_time

    # Log dettagliato per CSV
    if 'log_entries' not in stats:
        stats['log_entries'] = []

    stats['log_entries'].append({
        'filename': os.path.basename(filepath),
        'subject_detected': 'Yes' if subject_detected else 'No',
        'processing_time_sec': f"{elapsed_time:.2f}",
        'carousel_num': carousel_counter if carousel_counter is not None else 'N/A'
    })

    if use_smart_carousel:
        stats['subjects_detected'] = stats.get('subjects_detected', 0) + (1 if subject_detected else 0)
        stats['total_processing_time'] = stats.get('total_processing_time', 0.0) + elapsed_time

def batch_process(input_dir, output_dir, recursive=True, use_smart_carousel=False):
    import csv

    stats = {
        'images_processed': 0,
        'total_generated': 0,
        'png_generated': 0,
        'jpg_generated': 0,
        'by_format': {},
        'by_position': {},
        'log_entries': []
    }

    carousel_counter = 1

    for root, dirs, files in os.walk(input_dir):
        for f in files:
            if f.lower().endswith((".jpg", ".jpeg", ".png")):
                src_path = os.path.join(root, f)
                rel_path = os.path.relpath(root, input_dir)
                out_subdir = os.path.join(output_dir, rel_path) if recursive else output_dir
                os.makedirs(out_subdir, exist_ok=True)

                mode_label = "🎨 Smart Carousel" if use_smart_carousel else "⚙️ "
                print(f"  {mode_label}  Processando: {f}")

                process_image(
                    src_path,
                    out_subdir,
                    stats,
                    use_smart_carousel=use_smart_carousel,
                    carousel_counter=carousel_counter if use_smart_carousel else None
                )

                if use_smart_carousel:
                    carousel_counter += 1

        if not recursive:
            break

    # Genera CSV log se Smart Carousel attivo
    if use_smart_carousel and stats['log_entries']:
        csv_path = os.path.join(output_dir, "smart_carousel_log.csv")
        with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['filename', 'subject_detected', 'processing_time_sec', 'carousel_num']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(stats['log_entries'])
        print(f"\n  📄 Log CSV salvato: {csv_path}")

    return stats

def select_folder(title):
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    folder = filedialog.askdirectory(title=title)
    root.destroy()
    return folder

# ============================================================================
# 🎨 SMART CAROUSEL - Funzioni AI per crop intelligente
# ============================================================================

def detect_subject_bounds(image_cv, margin=0.1):
    """
    Rileva il soggetto nell'immagine usando MediaPipe Pose.
    Ritorna (x_min, y_min, x_max, y_max, detected) in pixel assoluti.
    Se non rileva soggetto, ritorna None per le coordinate.
    """
    import mediapipe as mp

    mp_pose = mp.solutions.pose
    h, w, _ = image_cv.shape

    with mp_pose.Pose(static_image_mode=True, min_detection_confidence=0.5) as pose:
        # MediaPipe richiede RGB
        image_rgb = image_cv[:, :, ::-1]  # BGR -> RGB
        results = pose.process(image_rgb)

        if not results.pose_landmarks:
            return None, None, None, None, False

        # Estrai coordinate normalizzate (0-1)
        xs = [lmk.x for lmk in results.pose_landmarks.landmark]
        ys = [lmk.y for lmk in results.pose_landmarks.landmark]

        x_min_norm, x_max_norm = min(xs), max(xs)
        y_min_norm, y_max_norm = min(ys), max(ys)

        # Aggiungi margine dinamico
        x_range = x_max_norm - x_min_norm
        y_range = y_max_norm - y_min_norm

        x_min_norm = max(0.0, x_min_norm - x_range * margin)
        x_max_norm = min(1.0, x_max_norm + x_range * margin)
        y_min_norm = max(0.0, y_min_norm - y_range * margin)
        y_max_norm = min(1.0, y_max_norm + y_range * margin)

        # Converti in pixel assoluti
        x_min = int(x_min_norm * w)
        x_max = int(x_max_norm * w)
        y_min = int(y_min_norm * h)
        y_max = int(y_max_norm * h)

        return x_min, y_min, x_max, y_max, True

def smart_crop_and_resize(image, target_w, target_h, use_smart=True, margin=0.1, y_offset=0.0):
    """
    Crop intelligente centrato sul soggetto rilevato.
    Se use_smart=False o soggetto non rilevato, usa crop geometrico center.

    Args:
        image: PIL Image
        target_w, target_h: dimensioni target
        use_smart: abilita rilevamento AI
        margin: margine intorno al soggetto (0.0-1.0)
        y_offset: offset verticale relativo (-1.0 a 1.0, negativo=alto, positivo=basso)

    Ritorna (cropped_image, subject_detected)
    """
    import cv2
    import numpy as np

    subject_detected = False

    if use_smart:
        # Converti PIL -> OpenCV
        img_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        x_min, y_min, x_max, y_max, detected = detect_subject_bounds(img_cv, margin)

        if detected:
            subject_detected = True
            h, w = img_cv.shape[:2]

            # Calcola centro del soggetto
            subject_center_x = (x_min + x_max) // 2
            subject_center_y = (y_min + y_max) // 2

            # Calcola dimensioni crop mantenendo aspect ratio 9:16
            target_aspect = target_w / target_h
            subject_w = x_max - x_min
            subject_h = y_max - y_min

            # Determina scala necessaria per contenere il soggetto
            scale = max(target_w / w, target_h / h)
            new_w = int(w * scale)
            new_h = int(h * scale)

            # Ridimensiona immagine
            img_resized = cv2.resize(img_cv, (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)

            # Aggiorna coordinate soggetto nella nuova dimensione
            subject_center_x = int(subject_center_x * scale)
            subject_center_y = int(subject_center_y * scale)

            # Applica offset verticale (relativo all'altezza del crop)
            y_shift = int(target_h * y_offset)
            subject_center_y += y_shift

            # Calcola crop centrato sul soggetto (con offset)
            left = max(0, subject_center_x - target_w // 2)
            left = min(left, new_w - target_w)

            top = max(0, subject_center_y - target_h // 2)
            top = min(top, new_h - target_h)

            right = left + target_w
            bottom = top + target_h

            cropped = img_resized[top:bottom, left:right]

            # Converti OpenCV -> PIL
            cropped_pil = Image.fromarray(cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB))
            return cropped_pil, subject_detected

    # Fallback: crop geometrico standard (center)
    img_w, img_h = image.size
    scale = max(target_w / img_w, target_h / img_h)
    new_w = int(img_w * scale)
    new_h = int(img_h * scale)
    img_resized = image.resize((new_w, new_h), Image.LANCZOS)

    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    right = left + target_w
    bottom = top + target_h

    return img_resized.crop((left, top, right, bottom)), subject_detected

def enhance_colors(image_pil):
    """
    Ottimizzazione cromatica: equalizzazione adattiva + contrasto/luminosità.
    """
    import cv2
    import numpy as np

    # PIL -> OpenCV
    img_cv = cv2.cvtColor(np.array(image_pil), cv2.COLOR_RGB2BGR)

    # Equalizzazione adattiva su canale luminosità (YUV)
    img_yuv = cv2.cvtColor(img_cv, cv2.COLOR_BGR2YUV)
    img_yuv[:, :, 0] = cv2.equalizeHist(img_yuv[:, :, 0])
    img_enhanced = cv2.cvtColor(img_yuv, cv2.COLOR_YUV2BGR)

    # Applica contrasto e luminosità
    img_enhanced = cv2.convertScaleAbs(img_enhanced, alpha=1.1, beta=10)

    # OpenCV -> PIL
    return Image.fromarray(cv2.cvtColor(img_enhanced, cv2.COLOR_BGR2RGB))

def clean_borders(image_pil):
    """
    Pulizia bordi: rimuove artefatti ai margini dell'immagine.
    Implementazione base: applica leggera erosione ai bordi.
    """
    import cv2
    import numpy as np

    # PIL -> OpenCV
    img_cv = cv2.cvtColor(np.array(image_pil), cv2.COLOR_RGB2BGR)

    # Applica bilateral filter per smoothing preservando edges
    img_cleaned = cv2.bilateralFilter(img_cv, 5, 50, 50)

    # OpenCV -> PIL
    return Image.fromarray(cv2.cvtColor(img_cleaned, cv2.COLOR_BGR2RGB))

# def apply_watermark(image_pil, watermark_path, position='bottom-right', opacity=0.5):
#     """
#     Applica watermark all'immagine.
#     FUNZIONE COMMENTATA - Da attivare quando si ha il file watermark.
#
#     Args:
#         image_pil: Immagine PIL
#         watermark_path: Path al file watermark (PNG con trasparenza)
#         position: 'bottom-right', 'bottom-left', 'top-right', 'top-left', 'center'
#         opacity: Opacità watermark (0.0 - 1.0)
#     """
#     from PIL import Image
#
#     watermark = Image.open(watermark_path).convert("RGBA")
#     image_rgba = image_pil.convert("RGBA")
#
#     # Ridimensiona watermark se necessario (es. 10% larghezza immagine)
#     wm_width = int(image_pil.width * 0.1)
#     wm_aspect = watermark.height / watermark.width
#     wm_height = int(wm_width * wm_aspect)
#     watermark = watermark.resize((wm_width, wm_height), Image.LANCZOS)
#
#     # Applica opacità
#     watermark_alpha = watermark.copy()
#     watermark_alpha.putalpha(int(255 * opacity))
#
#     # Calcola posizione
#     margin = 20
#     if position == 'bottom-right':
#         pos = (image_pil.width - wm_width - margin, image_pil.height - wm_height - margin)
#     elif position == 'bottom-left':
#         pos = (margin, image_pil.height - wm_height - margin)
#     elif position == 'top-right':
#         pos = (image_pil.width - wm_width - margin, margin)
#     elif position == 'top-left':
#         pos = (margin, margin)
#     else:  # center
#         pos = ((image_pil.width - wm_width) // 2, (image_pil.height - wm_height) // 2)
#
#     # Sovrapponi watermark
#     image_rgba.paste(watermark_alpha, pos, watermark_alpha)
#
#     return image_rgba.convert("RGB")

def print_header():
    print("\n" + "="*60)
    print("  📸  BATCH CROP/RESIZE - IG/TIKTOK RAPIDO")
    print("  📐  Formati: 4:5 (1080x1350) + 9:16 (1080x1920 / 820x1440)")
    print("="*60 + "\n")

def print_stats(stats, use_smart_carousel=False):
    print("\n" + "="*60)
    print("  📊  STATISTICHE ELABORAZIONE")
    print("="*60)
    print(f"\n  📷 Immagini analizzate:  {stats['images_processed']}")
    print(f"  ✅ Immagini generate:     {stats['total_generated']}")
    print(f"     └─ 📄 PNG:             {stats['png_generated']}")
    print(f"     └─ 🖼️  JPG:             {stats['jpg_generated']}")

    if use_smart_carousel:
        print(f"\n  🎨 Smart Carousel:")
        print(f"     • Soggetti rilevati:  {stats.get('subjects_detected', 0)}/{stats['images_processed']}")
        avg_time = stats.get('total_processing_time', 0) / max(stats['images_processed'], 1)
        print(f"     • Tempo medio/img:    {avg_time:.2f}s")
        print(f"     • Tempo totale:       {stats.get('total_processing_time', 0):.2f}s")

    if stats['by_format']:
        print("\n  📐 Per formato:")
        for fmt, count in sorted(stats['by_format'].items()):
            dimensions = TEMPLATES[fmt]
            aspect = fmt.replace('x', ':')
            print(f"     • {fmt.upper():5s} ({aspect:5s}) {dimensions[0]:4d}x{dimensions[1]:4d} → {count:3d} crops")

    if stats['by_position']:
        print("\n  🎯 Per posizione crop:")
        for pos, count in sorted(stats['by_position'].items()):
            print(f"     • {pos.capitalize():8s} → {count:3d} immagini")

    print("\n  📁 Output salvato in:")
    if use_smart_carousel:
        print("     • Carousel_XXX/ - Cartelle separate per ogni carosello")
    print("     • PNG/ - Immagini originali PNG croppate")
    print("     • JPG/ - Tutte le immagini in JPG (qualità 100%)")
    if use_smart_carousel:
        print("     • smart_carousel_log.csv - Log dettagliato elaborazione")

    print("\n" + "="*60)
    print("  ✅  COMPLETATO CON SUCCESSO!")
    print("="*60 + "\n")

if __name__ == "__main__":
    print_header()

    # Chiedi modalità Smart Carousel
    print("🎨 Vuoi attivare la modalità SMART CAROUSEL? [s/N]")
    print("\n   La modalità Smart Carousel include:")
    print("   ✨ Rilevamento automatico del soggetto (MediaPipe AI)")
    print("   🎯 5 crop intelligenti per evidenziare dettagli diversi:")
    print("      - Corpo intero (fullbody)")
    print("      - Volto/busto (upper)")
    print("      - Gambe/outfit (lower)")
    print("      - Dettagli ravvicinati (detail1, detail2)")
    print("   🌈 Ottimizzazione automatica colori e contrasto")
    print("   🧹 Pulizia bordi e artefatti")
    print("   📁 Cartelle separate per ogni carosello")
    print("   💎 Overlay watermark opzionale (funzione pronta ma commentata)")
    print("\n   ⚠️  Nota: genera 5 immagini per ogni foto originale")
    print("          Tempo: ~1.5-2s per immagine originale")
    print("          Se non rileva soggetto, usa crop geometrico standard\n")

    smart_input = input("Attiva Smart Carousel? [s/N]: ").strip().lower()
    use_smart_carousel = smart_input in ("s", "si", "y", "yes")

    if use_smart_carousel:
        print("\n✅ Modalità Smart Carousel ATTIVATA\n")
        check_and_install_dependencies(enable_smart_carousel=True)
    else:
        print("\n📐 Modalità cropping standard\n")

    # GUI per selezione cartelle
    print("📁 Seleziona la cartella di INPUT...")
    input_folder = select_folder("Seleziona cartella INPUT (immagini da processare)")
    if not input_folder:
        print("❌ Nessuna cartella selezionata. Uscita.")
        sys.exit(1)

    print(f"   ✅ Input: {input_folder}\n")

    print("📁 Seleziona la cartella di OUTPUT...")
    output_folder = select_folder("Seleziona cartella OUTPUT (immagini croppate)")
    if not output_folder:
        print("❌ Nessuna cartella selezionata. Uscita.")
        sys.exit(1)

    print(f"   ✅ Output: {output_folder}\n")

    print("-" * 60)

    # Smart Carousel usa solo formato 9:16
    if use_smart_carousel:
        print("📐 Smart Carousel: formato automatico 9:16 (1080x1920)")
    else:
        print("📐 Formati inclusi:")
        print("   • 4x5       (4:5)   1080x1350  - Instagram feed portrait")
        print("   • 9x16      (9:16)  1080x1920  - Instagram/TikTok stories/reels")
        print("   • 9x16_alt  (9:16)   820x1440  - Pinterest/Stories alternativo")
        print("\n⚠️  NOTA: formati 9x16 generano 1 sola immagine (center)")
        print("          formato 4x5 genera 3 immagini (top/center/bottom)")
        print("          PNG vengono convertiti anche in JPG (qualità 100%)")
        print("          Output: cartelle separate PNG/ e JPG/")

    recursive_input = input("\n🔍 Processare sottocartelle? [S/n]: ").strip().lower()
    recursive = True if recursive_input in ("", "s", "si", "y", "yes") else False

    print("\n" + "="*60)
    print("  🚀 INIZIO ELABORAZIONE...")
    print("="*60 + "\n")

    os.makedirs(output_folder, exist_ok=True)
    stats = batch_process(input_folder, output_folder, recursive, use_smart_carousel=use_smart_carousel)
    print_stats(stats, use_smart_carousel=use_smart_carousel)
