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

TEMPLATES = {
    "1x1": (1080, 1080),      # 1:1 Square
    "3x4": (1080, 1440),      # 3:4 Portrait
    "4x5": (1080, 1350),      # 4:5 Instagram Portrait
    "9x16": (1080, 1920),     # 9:16 Story/Reels
    "9x16_alt": (820, 1440),  # 9:16 Alternative (Pinterest)
    "16x9": (1920, 1080)      # 16:9 YouTube/Landscape
}

CROP_POSITIONS = ["top", "center", "bottom"]  # le tre posizioni di crop

# ============================================================================
# 🎨 PARAMETRI OTTIMIZZAZIONE CROMATICA
# ============================================================================
ENHANCE_COLORS_ALPHA = 1.05      # Contrasto (1.0 = nessuna modifica, >1.0 aumenta)
ENHANCE_COLORS_BETA = 10        # Luminosità (0 = nessuna modifica, >0 schiarisce)
CLEAN_BORDERS_DIAMETER = 5      # Diametro filtro bilateral (smoothing bordi)
CLEAN_BORDERS_SIGMA_COLOR = 50  # Intensità smoothing colore
CLEAN_BORDERS_SIGMA_SPACE = 50  # Intensità smoothing spaziale

def crop_and_resize(image, target_w, target_h, position="center"):
    img_w, img_h = image.size
    scale = max(target_w / img_w, target_h / img_h)
    new_w = int(img_w * scale)
    new_h = int(img_h * scale)
    img_resized = image.resize((new_w, new_h), Image.LANCZOS)

    # calcolo offset verticale
    if position == "top":
        top = 0
    elif position == "center":
        top = (new_h - target_h) // 2
    elif position == "bottom":
        top = new_h - target_h
    else:
        top = (new_h - target_h) // 2  # fallback

    left = (new_w - target_w) // 2
    right = left + target_w
    bottom = top + target_h

    return img_resized.crop((left, top, right, bottom))

def process_image(filepath, output_dir, templates, stats, use_smart_carousel=False, carousel_counter=None,
                  character_name=None, enable_watermark=False,
                  hashtag_style="soft", carousel_data_collector=None):
    import time

    start_time = time.time()
    img = Image.open(filepath).convert("RGB")
    basename = os.path.splitext(os.path.basename(filepath))[0]
    # original_ext = os.path.splitext(filepath)[1].lower()  # Commentato: PNG generation disabilitata

    # Usa character name se fornito, altrimenti basename
    if character_name is None:
        character_name = basename

    stats['images_processed'] += 1
    subject_detected = False
    detection_methods_used = []  # Traccia i metodi usati
    image_paths_generated = []  # Per Metricool CSV

    for key in templates:
        target_w, target_h = TEMPLATES[key]

        # Smart Carousel: genera 6 crop per evidenziare dettagli diversi
        if use_smart_carousel:
            # 6 varianti: full body in alto + blur + 4 offset per catturare dettagli diversi
            # (nome, margin, y_offset, scale_factor, numero_progressivo, apply_blur)
            crop_variants = [
                ("upper", 0.05, -0.30, 1.3, 1, False),      # 1 - Crop verso l'alto (volto/busto) + zoom
                ("detail1", 0.0, -0.20, 1.5, 2, False),     # 2 - Dettaglio ravvicinato alto + zoom maggiore
                ("lower", 0.05, 0.30, 1.3, 3, False),       # 3 - Crop verso il basso (gambe/outfit) + zoom
                ("detail2", 0.0, 0.20, 1.5, 4, False),      # 4 - Dettaglio ravvicinato basso + zoom maggiore
                ("fullbody", 0.1, -0.40, 1.0, 5, False),    # 5 - Crop in alto sul soggetto (corpo intero)
                ("fullbody_blur", 0.1, -0.40, 1.0, 6, True) # 6 - Come #5 ma con blur 50%
            ]

            for variant_name, margin, y_offset, scale_factor, progressive_num, apply_blur in crop_variants:
                cropped, detected, detection_method = smart_crop_and_resize(
                    img, target_w, target_h,
                    use_smart=True,
                    margin=margin,
                    y_offset=y_offset,
                    scale_factor=scale_factor
                )

                # Applica blur se richiesto
                if apply_blur:
                    from PIL import ImageFilter
                    cropped = cropped.filter(ImageFilter.GaussianBlur(radius=15))

                method_label = detection_method if detection_method else "geometric"
                blur_label = " + blur" if apply_blur else ""
                print(f"     → [{progressive_num}] {variant_name}: method={method_label}, detected={detected}{blur_label}")
                if detected:
                    subject_detected = True
                    if detection_method and detection_method not in detection_methods_used:
                        detection_methods_used.append(detection_method)

                # Applica watermark testuale "@WaifuLullabies" in basso a sinistra (prime 5 immagini)
                if enable_watermark:
                    cropped = add_text_watermark_bottom_left(cropped, text="@WaifuLullabies")

                # Nome file con naming sistematico (senza estensione)
                frame_type = variant_name
                filename_base = generate_filename(character_name, frame_type, use_timestamp=False, extension="")
                filename_with_number = f"{progressive_num}.{filename_base}"

                # Crea cartella separata per carosello
                if carousel_counter is not None:
                    base_output = os.path.join(output_dir, f"Carousel_{carousel_counter:03d}")
                else:
                    base_output = output_dir

                # Salva PNG se l'originale è PNG
                # if original_ext == ".png":
                #     png_dir = os.path.join(base_output, "PNG")
                #     os.makedirs(png_dir, exist_ok=True)
                #     png_path = os.path.join(png_dir, f"{filename_with_number}.png")
                #     cropped.save(png_path, "PNG", optimize=True)
                #     stats['png_generated'] += 1
                #     image_paths_generated.append(png_path)

                # Salva sempre JPG
                # jpg_dir = os.path.join(base_output, "JPG")
                os.makedirs(base_output, exist_ok=True)
                jpg_path = os.path.join(base_output, f"{filename_with_number}.jpg")
                cropped.save(jpg_path, "JPEG", quality=100, optimize=True)
                stats['jpg_generated'] += 1
                image_paths_generated.append(jpg_path)

                stats['by_format'][key] = stats['by_format'].get(key, 0) + 1
                stats['total_generated'] += 1

            # Genera CTA Frame (6° frame del carosello) - COMMENTATO: ora la 6a immagine è fullbody_blur
            # if enable_cta_frame and use_smart_carousel:
            #     cta_text = f"Save your favorite\n{character_name} vibe"
            #     cta_image = create_cta_frame(img, text=cta_text, font_size_ratio=0.04)
            #
            #     # Applica watermark logo PNG al CTA (in alto/centro, non in basso)
            #     if enable_watermark:
            #         logo_path = "/Volumes/Dati/Dropbox/Applicazioni/WaifuLullabies/WaifuLullabies_logo.png"
            #         cta_image = apply_watermark(cta_image, watermark_path=logo_path, position='top-right', opacity=0.7)
            #
            #     # Nome file CTA (senza estensione)
            #     cta_filename_base = generate_filename(character_name, 'cta', use_timestamp=False, extension='')
            #     cta_filename = f"6.{cta_filename_base}.jpg"
            #
            #     # Salva CTA frame
            #     # jpg_dir = os.path.join(base_output, "JPG")
            #     cta_path = os.path.join(base_output, cta_filename)
            #     cta_image.save(cta_path, "JPEG", quality=100, optimize=True)
            #     stats['jpg_generated'] += 1
            #     stats['total_generated'] += 1
            #     image_paths_generated.append(cta_path)
            #     print(f"     → [6] CTA Frame generato: {cta_filename}")

        else:
            # Modalità standard: usa posizioni geometriche
            positions = ["center"] if key in ["9x16", "9x16_alt"] else CROP_POSITIONS

            for pos in positions:
                cropped = crop_and_resize(img, target_w, target_h, position=pos)
                suffix = f"_{key}" if key in ["9x16", "9x16_alt"] else f"_{key}_{pos}"
                base_output = output_dir

                # Salva PNG se l'originale è PNG
                # if original_ext == ".png":
                #     png_dir = os.path.join(base_output, "PNG")
                #     os.makedirs(png_dir, exist_ok=True)
                #     png_path = os.path.join(png_dir, f"{basename}{suffix}.png")
                #     cropped.save(png_path, "PNG", optimize=True)
                #     stats['png_generated'] += 1

                # Salva sempre JPG
                # jpg_dir = os.path.join(base_output, "JPG")
                os.makedirs(base_output, exist_ok=True)
                jpg_path = os.path.join(base_output, f"{basename}{suffix}.jpg")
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

    detection_method_str = ', '.join(detection_methods_used) if detection_methods_used else 'geometric'

    stats['log_entries'].append({
        'filename': os.path.basename(filepath),
        'subject_detected': 'Yes' if subject_detected else 'No',
        'detection_method': detection_method_str,
        'processing_time_sec': f"{elapsed_time:.2f}",
        'carousel_num': carousel_counter if carousel_counter is not None else 'N/A'
    })

    if use_smart_carousel:
        stats['subjects_detected'] = stats.get('subjects_detected', 0) + (1 if subject_detected else 0)
        stats['total_processing_time'] = stats.get('total_processing_time', 0.0) + elapsed_time

        # Genera hashtag e salva caption
        # if carousel_counter is not None:
        #     hashtags = generate_hashtags(theme="waifu", style=hashtag_style)
        #     base_output = os.path.join(output_dir, f"Carousel_{carousel_counter:03d}")
        #
        #     # Salva caption + hashtag in TXT
        #     caption_path = save_caption_and_hashtags(
        #         base_output, character_name, carousel_counter, hashtags
        #     )
        #     print(f"     → Caption salvata: {os.path.basename(caption_path)}")
        #
        #     # Raccoglie dati per CSV Metricool
        #     if carousel_data_collector is not None:
        #         carousel_data_collector.append({
        #             'carousel_num': carousel_counter,
        #             'character': character_name,
        #             'image_links': image_paths_generated,  # Nota: vanno sostituiti con URL pubblici
        #             'caption': f"✨ {character_name} vibes\n\nWhich frame is your favorite? 💫",
        #             'hashtags': hashtags
        #         })

def batch_process(input_dir, output_dir, templates, recursive, use_smart_carousel=False,
                 enable_watermark=False, hashtag_style="soft",
                 character_name=None):
    # import csv  # Non più necessario - log CSV commentato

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
    carousel_data_collector = [] if use_smart_carousel else None

    for root, dirs, files in os.walk(input_dir):
        for f in files:
            if f.lower().endswith((".jpg", ".jpeg", ".png")):
                src_path = os.path.join(root, f)
                rel_path = os.path.relpath(root, input_dir)
                out_subdir = os.path.join(output_dir, rel_path) if recursive else output_dir
                os.makedirs(out_subdir, exist_ok=True)

                mode_label = "🎨 Smart Carousel" if use_smart_carousel else "⚙️ "
                if use_smart_carousel:
                    print(f"\n  {mode_label}  Processando [{carousel_counter:03d}]: {f}")
                else:
                    print(f"  {mode_label}  Processando: {f}")

                # Estrai character name dal filename se non fornito
                current_char_name = character_name if character_name else os.path.splitext(f)[0]

                process_image(
                    src_path,
                    out_subdir,
                    templates,
                    stats,
                    use_smart_carousel=use_smart_carousel,
                    carousel_counter=carousel_counter if use_smart_carousel else None,
                    character_name=current_char_name,
                    enable_watermark=enable_watermark,
                    hashtag_style=hashtag_style,
                    carousel_data_collector=carousel_data_collector
                )

                if use_smart_carousel:
                    carousel_counter += 1

        if not recursive:
            break

    # Genera CSV log se Smart Carousel attivo - COMMENTATO
    # if use_smart_carousel and stats['log_entries']:
    #     csv_path = os.path.join(output_dir, "smart_carousel_log.csv")
    #     with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
    #         fieldnames = ['filename', 'subject_detected', 'detection_method', 'processing_time_sec', 'carousel_num']
    #         writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    #         writer.writeheader()
    #         writer.writerows(stats['log_entries'])
    #     print(f"\n  📄 Log CSV salvato: {csv_path}")
    #
    #     # Genera report HTML
    #     html_path = generate_html_report(csv_path, output_dir)
    #     print(f"  📊 Report HTML salvato: {html_path}")
    #
    #     # Genera CSV Metricool se ci sono dati
    #     # if carousel_data_collector:
    #     #     metricool_csv = build_metricool_csv(output_dir, carousel_data_collector)
    #     #     print(f"  📅 CSV Metricool salvato: {metricool_csv}")
    #     #     print(f"      ⚠️  NOTA: Sostituisci i path locali con URL pubblici (Dropbox/hosting)")

    return stats

def generate_html_report(csv_path, output_dir):
    """
    Genera un report HTML dettagliato dal CSV log.
    """
    import csv
    from datetime import datetime

    html_path = os.path.join(output_dir, "smart_carousel_report.html")

    # Leggi CSV
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        entries = list(reader)

    # Calcola statistiche
    total_images = len(entries)
    detected_count = sum(1 for e in entries if e['subject_detected'] == 'Yes')
    detection_rate = (detected_count / total_images * 100) if total_images > 0 else 0

    # Conta metodi di detection
    method_counts = {}
    for entry in entries:
        method = entry.get('detection_method', 'geometric')
        method_counts[method] = method_counts.get(method, 0) + 1

    avg_time = sum(float(e['processing_time_sec']) for e in entries) / total_images if total_images > 0 else 0
    total_time = sum(float(e['processing_time_sec']) for e in entries)

    # Genera HTML
    html_content = f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Smart Carousel Report</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        .header p {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            padding: 40px;
            background: #f8f9fa;
        }}
        .stat-card {{
            background: white;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            text-align: center;
            transition: transform 0.3s ease;
        }}
        .stat-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        }}
        .stat-value {{
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }}
        .stat-label {{
            color: #6c757d;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .methods-section {{
            padding: 40px;
        }}
        .methods-section h2 {{
            color: #333;
            margin-bottom: 20px;
            font-size: 1.8em;
        }}
        .method-bar {{
            margin-bottom: 15px;
        }}
        .method-label {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 5px;
            font-weight: 500;
        }}
        .method-progress {{
            height: 30px;
            background: #e9ecef;
            border-radius: 15px;
            overflow: hidden;
            position: relative;
        }}
        .method-fill {{
            height: 100%;
            background: linear-gradient(90deg, #667eea, #764ba2);
            transition: width 1s ease;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: bold;
        }}
        .table-section {{
            padding: 40px;
            background: #f8f9fa;
        }}
        .table-section h2 {{
            color: #333;
            margin-bottom: 20px;
            font-size: 1.8em;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        th {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }}
        td {{
            padding: 12px 15px;
            border-bottom: 1px solid #e9ecef;
        }}
        tr:hover {{
            background: #f8f9fa;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
        }}
        .badge-success {{
            background: #d4edda;
            color: #155724;
        }}
        .badge-warning {{
            background: #fff3cd;
            color: #856404;
        }}
        .badge-pose {{
            background: #cfe2ff;
            color: #084298;
        }}
        .badge-face {{
            background: #e2d9f3;
            color: #432874;
        }}
        .badge-saliency {{
            background: #f8d7da;
            color: #721c24;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #6c757d;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎨 Smart Carousel Report</h1>
            <p>Generato il {datetime.now().strftime("%d/%m/%Y alle %H:%M:%S")}</p>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-label">Immagini Processate</div>
                <div class="stat-value">{total_images}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Soggetti Rilevati</div>
                <div class="stat-value">{detected_count}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Tasso Successo</div>
                <div class="stat-value">{detection_rate:.1f}%</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Tempo Medio</div>
                <div class="stat-value">{avg_time:.1f}s</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Tempo Totale</div>
                <div class="stat-value">{total_time/60:.1f}m</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Crop Generati</div>
                <div class="stat-value">{total_images * 6}</div>
            </div>
        </div>

        <div class="methods-section">
            <h2>📊 Metodi di Detection Utilizzati</h2>
"""

    # Aggiungi barre per metodi
    for method, count in sorted(method_counts.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / total_images * 100) if total_images > 0 else 0
        html_content += f"""
            <div class="method-bar">
                <div class="method-label">
                    <span>{method.upper()}</span>
                    <span>{count} immagini ({percentage:.1f}%)</span>
                </div>
                <div class="method-progress">
                    <div class="method-fill" style="width: {percentage}%">{percentage:.0f}%</div>
                </div>
            </div>
"""

    html_content += """
        </div>

        <div class="table-section">
            <h2>📋 Dettaglio Elaborazione</h2>
            <table>
                <thead>
                    <tr>
                        <th>Carousel #</th>
                        <th>Nome File</th>
                        <th>Soggetto</th>
                        <th>Metodo</th>
                        <th>Tempo (s)</th>
                    </tr>
                </thead>
                <tbody>
"""

    # Aggiungi righe tabella
    for entry in entries:
        detected_badge = "badge-success" if entry['subject_detected'] == 'Yes' else "badge-warning"
        detected_text = "✓ Rilevato" if entry['subject_detected'] == 'Yes' else "✗ Non rilevato"

        method = entry.get('detection_method', 'geometric')
        method_badge = "badge-pose" if "pose" in method else ("badge-face" if "face" in method else ("badge-saliency" if "saliency" in method else "badge-warning"))

        html_content += f"""
                    <tr>
                        <td><strong>#{entry['carousel_num']}</strong></td>
                        <td>{entry['filename']}</td>
                        <td><span class="badge {detected_badge}">{detected_text}</span></td>
                        <td><span class="badge {method_badge}">{method}</span></td>
                        <td>{entry['processing_time_sec']}</td>
                    </tr>
"""

    html_content += """
                </tbody>
            </table>
        </div>

        <div class="footer">
            <p>🤖 Generato automaticamente da Smart Carousel Cropping System</p>
        </div>
    </div>
</body>
</html>
"""

    # Salva HTML
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    return html_path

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
    Rileva il soggetto nell'immagine usando un sistema a cascata:
    1. MediaPipe Pose (persone reali)
    2. Face Detection (volti, anche anime/cartoon)
    3. Saliency Detection (zone visivamente interessanti)

    Ritorna (x_min, y_min, x_max, y_max, detected, method) in pixel assoluti.
    method: 'pose', 'face', 'saliency', o None
    """
    import mediapipe as mp
    import cv2
    import numpy as np

    h, w, _ = image_cv.shape

    # METODO 1: MediaPipe Pose Detection
    mp_pose = mp.solutions.pose
    with mp_pose.Pose(static_image_mode=True, min_detection_confidence=0.5) as pose:
        image_rgb = image_cv[:, :, ::-1]  # BGR -> RGB
        results = pose.process(image_rgb)

        if results.pose_landmarks:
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

            return x_min, y_min, x_max, y_max, True, 'pose'

    # METODO 2: Face Detection (funziona con anime/cartoon)
    mp_face = mp.solutions.face_detection
    with mp_face.FaceDetection(model_selection=1, min_detection_confidence=0.3) as face_detection:
        results = face_detection.process(image_rgb)

        if results.detections:
            # Usa il volto più grande
            largest_face = max(results.detections,
                             key=lambda d: d.location_data.relative_bounding_box.width *
                                         d.location_data.relative_bounding_box.height)

            bbox = largest_face.location_data.relative_bounding_box
            x_min_norm = bbox.xmin
            y_min_norm = bbox.ymin
            x_max_norm = bbox.xmin + bbox.width
            y_max_norm = bbox.ymin + bbox.height

            # Espandi il bbox per includere più del volto (corpo)
            # Assumi che il volto sia circa 1/7 del corpo intero
            face_height = y_max_norm - y_min_norm
            body_height = face_height * 7

            # Centra verticalmente rispetto al volto e espandi
            y_center = (y_min_norm + y_max_norm) / 2
            y_min_norm = max(0.0, y_center - body_height / 2)
            y_max_norm = min(1.0, y_center + body_height / 2)

            # Espandi orizzontalmente proporzionalmente
            face_width = x_max_norm - x_min_norm
            body_width = face_width * 3
            x_center = (x_min_norm + x_max_norm) / 2
            x_min_norm = max(0.0, x_center - body_width / 2)
            x_max_norm = min(1.0, x_center + body_width / 2)

            # Aggiungi margine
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

            return x_min, y_min, x_max, y_max, True, 'face'

    # METODO 3: Saliency Detection (zone interessanti)
    gray = cv2.cvtColor(image_cv, cv2.COLOR_BGR2GRAY)
    saliency = cv2.saliency.StaticSaliencySpectralResidual_create()
    success, saliency_map = saliency.computeSaliency(image_cv)

    if success:
        # Trova regione con maggiore saliency
        saliency_map = (saliency_map * 255).astype(np.uint8)
        _, thresh = cv2.threshold(saliency_map, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Trova contorni
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            # Usa il contorno più grande
            largest_contour = max(contours, key=cv2.contourArea)
            x, y, w_box, h_box = cv2.boundingRect(largest_contour)

            # Aggiungi margine
            margin_px_x = int(w_box * margin)
            margin_px_y = int(h_box * margin)

            x_min = max(0, x - margin_px_x)
            y_min = max(0, y - margin_px_y)
            x_max = min(w, x + w_box + margin_px_x)
            y_max = min(h, y + h_box + margin_px_y)

            return x_min, y_min, x_max, y_max, True, 'saliency'

    # Nessun metodo ha funzionato
    return None, None, None, None, False, None

def smart_crop_and_resize(image, target_w, target_h, use_smart=True, margin=0.1, y_offset=0.0, scale_factor=1.0):
    """
    Crop intelligente centrato sul soggetto rilevato.
    Se use_smart=False o soggetto non rilevato, usa crop geometrico center.

    Args:
        image: PIL Image
        target_w, target_h: dimensioni target
        use_smart: abilita rilevamento AI
        margin: margine intorno al soggetto (0.0-1.0)
        y_offset: offset verticale relativo (-1.0 a 1.0, negativo=alto, positivo=basso)
        scale_factor: fattore zoom aggiuntivo (>1.0 per zoom in, <1.0 per zoom out)

    Ritorna (cropped_image, subject_detected, detection_method)
    """
    import cv2
    import numpy as np

    subject_detected = False

    if use_smart:
        # Converti PIL -> OpenCV
        img_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        x_min, y_min, x_max, y_max, detected, method = detect_subject_bounds(img_cv, margin)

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

            # Determina scala necessaria per contenere il soggetto + scale_factor per zoom
            scale = max(target_w / w, target_h / h) * scale_factor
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
            return cropped_pil, subject_detected, method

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

    return img_resized.crop((left, top, right, bottom)), subject_detected, None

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
    img_enhanced = cv2.convertScaleAbs(img_enhanced, alpha=ENHANCE_COLORS_ALPHA, beta=ENHANCE_COLORS_BETA)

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
    img_cleaned = cv2.bilateralFilter(img_cv, CLEAN_BORDERS_DIAMETER, CLEAN_BORDERS_SIGMA_COLOR, CLEAN_BORDERS_SIGMA_SPACE)

    # OpenCV -> PIL
    return Image.fromarray(cv2.cvtColor(img_cleaned, cv2.COLOR_BGR2RGB))

def save_caption_and_hashtags(output_path, character_name, carousel_num, hashtags, caption=None):
    """
    Salva caption e hashtag in file TXT separato per ogni carosello.

    Args:
        output_path: Directory output
        character_name: Nome personaggio
        carousel_num: Numero carosello
        hashtags: Lista hashtag
        caption: Caption personalizzata (opzionale, se None genera default)
    """
    if caption is None:
        caption = f"✨ {character_name} vibes\n\nWhich frame is your favorite? 💫"

    # Formatta hashtag
    hashtag_str = " ".join([f"#{tag}" for tag in hashtags])

    # Testo completo
    full_text = f"{caption}\n\n{hashtag_str}\n\n📸 Generated with Smart Carousel"

    # Salva file
    txt_filename = f"Carousel_{carousel_num:03d}_caption.txt"
    txt_path = os.path.join(output_path, txt_filename)

    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write(full_text)

    return txt_path

def build_metricool_csv(output_dir, carousel_data, start_date=None, post_time="18:00"):
    """
    Crea CSV compatibile Metricool per scheduling automatico post Instagram.

    Args:
        output_dir: Directory dove salvare il CSV
        carousel_data: Lista dizionari con dati caroselli
                       [{'carousel_num': 1, 'character': 'Aria', 'image_links': [...], 'caption': '...', 'hashtags': [...]}]
        start_date: Data inizio posting (datetime), se None usa oggi
        post_time: Ora posting (formato HH:MM)

    Returns:
        Path al CSV generato
    """
    import csv
    from datetime import datetime, timedelta

    if start_date is None:
        start_date = datetime.now()

    csv_path = os.path.join(output_dir, "metricool_schedule.csv")

    with open(csv_path, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)

        # Header Metricool
        writer.writerow(["Platform", "Date", "Time", "Content", "Image", "Status"])

        for i, data in enumerate(carousel_data):
            # Calcola data progressiva (1 post al giorno)
            post_date = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")

            # Formatta caption + hashtag
            hashtag_str = " ".join([f"#{tag}" for tag in data['hashtags']])
            full_caption = f"{data['caption']}\n\n{hashtag_str}"

            # Link immagini (separato da virgola per caroselli multi-immagine)
            image_links = ",".join(data.get('image_links', []))

            # Scrivi riga
            writer.writerow([
                "Instagram",
                post_date,
                post_time,
                full_caption,
                image_links,
                "Ready"
            ])

    return csv_path

def generate_hashtags(theme="waifu", style="soft", max_tags=30):
    """
    Genera set di hashtag coerenti per Instagram basati su tema e stile.

    Args:
        theme: Tema principale ('waifu', 'anime', 'fantasy', ecc.)
        style: Stile contenuto ('soft', 'spicy', 'dreamy', 'cyberpunk')
        max_tags: Numero massimo hashtag da ritornare

    Returns:
        Lista di hashtag (senza #, da aggiungere in fase di posting)
    """
    # Base tags sempre presenti
    base_tags = [
        "waifu", "animeart", "digitalart", "aesthetic",
        "animeartwork", "animegirl", "waifuart", "aiart",
        "characterart", "conceptart", "illustration"
    ]

    # Style-specific tags
    style_tags = {
        "soft": [
            "softvibes", "dreamyaesthetic", "etherealbeauty", "pastelart",
            "softaesthetic", "gentlevibes", "calmvibes", "peacefulart"
        ],
        "spicy": [
            "spicywaifu", "sensualart", "boldaesthetic", "fiercevibes",
            "seductiveart", "passionateart", "intenseart"
        ],
        "dreamy": [
            "dreamyart", "fantasyart", "magicalvibes", "whimsicalart",
            "enchantedart", "mysticalart", "dreamscape"
        ],
        "cyberpunk": [
            "cyberpunk", "futuristicart", "neonart", "scifiart",
            "cyberpunkart", "technoir", "futureart", "digitalfuture"
        ]
    }

    # Theme-specific tags
    theme_tags = {
        "waifu": [
            "waifuwednesday", "waifucommunity", "waifuforlife", "bestgirl",
            "animewaifu", "waifumaterial"
        ],
        "anime": [
            "animeworld", "animecommunity", "animelover", "animelife",
            "otaku", "animefan", "weeb"
        ],
        "fantasy": [
            "fantasycharacter", "fantasygirl", "magicalcreature", "fantasyworld"
        ]
    }

    # Combina tutti i tag
    all_tags = base_tags.copy()
    all_tags.extend(style_tags.get(style, style_tags["soft"]))
    all_tags.extend(theme_tags.get(theme, theme_tags["waifu"]))

    # Rimuovi duplicati e limita
    unique_tags = list(dict.fromkeys(all_tags))
    return unique_tags[:max_tags]

def generate_filename(character_name="character", frame_type="fullbody", use_timestamp=True, extension="jpg"):
    """
    Genera nome file sistematico con pattern configurabile.

    Args:
        character_name: Nome personaggio (sanitizzato automaticamente)
        frame_type: Tipo frame (fullbody, upper, lower, detail1, detail2, cta)
        use_timestamp: Aggiunge timestamp unix
        extension: Estensione file (jpg, png)

    Returns:
        Nome file formattato
    """
    import time

    # Sanitizza nome personaggio
    clean_name = character_name.replace(" ", "_").replace("-", "_")
    clean_name = "".join(c for c in clean_name if c.isalnum() or c == "_")

    # Crea pattern
    if use_timestamp:
        timestamp = int(time.time())
        if extension:
            return f"{clean_name}_{frame_type}_{timestamp}.{extension}"
        else:
            return f"{clean_name}_{frame_type}_{timestamp}"
    else:
        if extension:
            return f"{clean_name}_{frame_type}.{extension}"
        else:
            return f"{clean_name}_{frame_type}"

def add_text_watermark_bottom_left(image_pil, text="@WaifuLullabies", font_size_ratio=0.025, padding=15):
    """
    Aggiunge watermark testuale in basso a sinistra con sfondo nero.

    Args:
        image_pil: Immagine PIL
        text: Testo del watermark
        font_size_ratio: Dimensione font relativa all'altezza (default 2.5%)
        padding: Padding interno al box nero

    Returns:
        PIL Image con watermark testuale
    """
    from PIL import Image, ImageDraw, ImageFont

    img = image_pil.copy()
    draw = ImageDraw.Draw(img)

    # Carica font
    try:
        font_size = int(img.height * font_size_ratio)
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
    except:
        try:
            font = ImageFont.truetype("/Library/Fonts/Arial.ttf", 30)
        except:
            font = ImageFont.load_default()

    # Calcola dimensioni testo
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    # Posizione in basso a sinistra
    margin = 20
    box_x = margin
    box_y = img.height - text_height - (padding * 2) - margin

    # Disegna box nero di sfondo
    box_coords = [
        (box_x, box_y),
        (box_x + text_width + (padding * 2), box_y + text_height + (padding * 2))
    ]
    draw.rectangle(box_coords, fill=(0, 0, 0, 255))

    # Disegna testo bianco
    text_x = box_x + padding
    text_y = box_y + padding
    draw.text((text_x, text_y), text, font=font, fill=(255, 255, 255, 255))

    return img

def create_cta_frame(image_pil, text="Save your favorite vibe 🌸", blur_intensity=15, font_size_ratio=0.06):
    """
    Crea un frame CTA (Call-To-Action) con sfondo blur e testo centrato.
    Ideale come ultimo frame di un carosello.

    Args:
        image_pil: Immagine PIL di base
        text: Testo CTA da visualizzare (supporta \n per multilinea)
        blur_intensity: Intensità blur sfondo (default 15)
        font_size_ratio: Dimensione font relativa all'altezza immagine (default 6%)

    Returns:
        PIL Image con CTA frame
    """
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    # Crea sfondo blur
    blurred = image_pil.filter(ImageFilter.GaussianBlur(blur_intensity))

    # Crea layer per testo
    draw = ImageDraw.Draw(blurred)

    # Carica font (senza emoji - usa font di sistema standard)
    try:
        font_size = int(image_pil.height * font_size_ratio)
        # Usa Helvetica Bold per meglio leggibilità
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
    except:
        try:
            font = ImageFont.truetype("/Library/Fonts/Arial.ttf", 60)
        except:
            font = ImageFont.load_default()

    # Rimuovi emoji dal testo (non supportate bene da tutti i font)
    text_clean = text.replace("🌸", "").replace("✨", "").replace("💫", "").strip()

    # Calcola dimensioni testo multilinea
    W, H = blurred.size

    # Usa multiline_textbbox per calcolare dimensioni corrette
    bbox = draw.multiline_textbbox((0, 0), text_clean, font=font, align='center')
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    # Centra il testo
    position = ((W - text_width) // 2, (H - text_height) // 2)

    # Disegna testo con ombra per leggibilità
    shadow_offset = 4
    draw.multiline_text(
        (position[0] + shadow_offset, position[1] + shadow_offset),
        text_clean,
        font=font,
        fill=(0, 0, 0, 200),
        align='center'
    )
    draw.multiline_text(
        position,
        text_clean,
        font=font,
        fill=(255, 255, 255, 255),
        align='center'
    )

    return blurred

def apply_watermark(image_pil, watermark_path=None, watermark_text="WaifuLullabies", position='bottom-right', opacity=0.5):
    """
    Applica watermark all'immagine (PNG o testo).

    Args:
        image_pil: Immagine PIL
        watermark_path: Path al file watermark PNG (opzionale, se None usa testo)
        watermark_text: Testo watermark se watermark_path=None
        position: 'bottom-right', 'bottom-left', 'top-right', 'top-left', 'center'
        opacity: Opacità watermark (0.0 - 1.0)
    """
    from PIL import Image, ImageDraw, ImageFont

    image_rgba = image_pil.convert("RGBA")

    # MODALITÀ 1: Watermark PNG
    if watermark_path and os.path.exists(watermark_path):
        watermark = Image.open(watermark_path).convert("RGBA")

        # Ridimensiona watermark (10% larghezza immagine)
        wm_width = int(image_pil.width * 0.1)
        wm_aspect = watermark.height / watermark.width
        wm_height = int(wm_width * wm_aspect)
        watermark = watermark.resize((wm_width, wm_height), Image.LANCZOS)

        # Applica opacità
        watermark_alpha = watermark.copy()
        watermark_alpha.putalpha(int(255 * opacity))

        # Calcola posizione
        margin = 20
        if position == 'bottom-right':
            pos = (image_pil.width - wm_width - margin, image_pil.height - wm_height - margin)
        elif position == 'bottom-left':
            pos = (margin, image_pil.height - wm_height - margin)
        elif position == 'top-right':
            pos = (image_pil.width - wm_width - margin, margin)
        elif position == 'top-left':
            pos = (margin, margin)
        else:  # center
            pos = ((image_pil.width - wm_width) // 2, (image_pil.height - wm_height) // 2)

        # Sovrapponi watermark
        image_rgba.paste(watermark_alpha, pos, watermark_alpha)

    # MODALITÀ 2: Watermark TESTO
    else:
        txt_layer = Image.new('RGBA', image_rgba.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(txt_layer)

        # Font: prova a usare un font di sistema, altrimenti default
        try:
            font_size = int(image_pil.height * 0.03)  # 3% altezza immagine
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
        except:
            try:
                font = ImageFont.truetype("/Library/Fonts/Arial Unicode.ttf", 40)
            except:
                font = ImageFont.load_default()

        # Calcola dimensioni testo
        bbox = draw.textbbox((0, 0), watermark_text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        # Calcola posizione
        margin = 20
        if position == 'bottom-right':
            pos = (image_pil.width - text_width - margin, image_pil.height - text_height - margin)
        elif position == 'bottom-left':
            pos = (margin, image_pil.height - text_height - margin)
        elif position == 'top-right':
            pos = (image_pil.width - text_width - margin, margin)
        elif position == 'top-left':
            pos = (margin, margin)
        else:  # center
            pos = ((image_pil.width - text_width) // 2, (image_pil.height - text_height) // 2)

        # Disegna testo con opacità
        text_opacity = int(255 * opacity)
        draw.text(pos, watermark_text, fill=(255, 255, 255, text_opacity), font=font)

        # Sovrapponi layer testo
        image_rgba = Image.alpha_composite(image_rgba, txt_layer)

    return image_rgba.convert("RGB")

def print_header():
    print("\n" + "="*60)
    print("  📸  BATCH IMAGE CROP/RESIZE - SOCIAL MEDIA FORMATS")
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
        print("     • Carousel_XXX/ - JPG delle immagini croppate")
        # print("     • smart_carousel_log.csv - Log dettagliato elaborazione")  # Commentato
        # print("     • smart_carousel_report.html - Report HTML interattivo")  # Commentato
        # print("     • Carousel_XXX_caption.txt - Caption + hashtag per ogni carosello")  # Commentato
        # print("     • metricool_schedule.csv - CSV per scheduling Metricool")  # Commentato
    else:
        print("     • JPG/ - Tutte le immagini in JPG (qualità 100%)")
    # print("     • PNG/ - Immagini originali PNG croppate")  # Commentato: PNG generation disabilitata

    print("\n" + "="*60)
    print("  ✅  COMPLETATO CON SUCCESSO!")
    print("="*60 + "\n")

if __name__ == "__main__":
    print_header()

    # Smart Carousel è ora l'unica modalità
    print("🎨 MODALITÀ SMART CAROUSEL")
    print("\n   Questo script genera:")
    print("   ✨ Rilevamento automatico del soggetto (MediaPipe AI)")
    print("   🎯 6 crop intelligenti per evidenziare dettagli diversi:")
    print("      - Volto/busto (upper)")
    print("      - Dettagli ravvicinati alto (detail1)")
    print("      - Gambe/outfit (lower)")
    print("      - Dettagli ravvicinati basso (detail2)")
    print("      - Corpo intero in alto (fullbody)")
    print("      - Corpo intero con blur (fullbody_blur)")
    print("   🌈 Ottimizzazione automatica colori e contrasto")
    print("   🧹 Pulizia bordi e artefatti")
    print("   📁 Cartelle separate per ogni carosello")
    print("   💎 Overlay watermark opzionale")
    print("\n   ⚠️  Nota: genera 6 immagini per ogni foto originale")
    print("          Tempo: ~1.5-2s per immagine originale")
    print("          Se non rileva soggetto, usa crop geometrico standard\n")

    use_smart_carousel = True

    print("\n✅ Installazione dipendenze...\n")
    check_and_install_dependencies(enable_smart_carousel=True)

    # Variabili per nuove funzionalità
    hashtag_style = "soft"  # Default fisso

    # Chiedi opzioni
    print("\n" + "="*60)
    print("  ⚙️  OPZIONI")
    print("="*60 + "\n")

    # Watermark
    watermark_input = input("💧 Attivare watermark 'WaifuLullabies'? [S/n]: ").strip().lower()
    enable_watermark = watermark_input in ("", "s", "si", "y", "yes")

    # Character name
    char_input = input("\n👤 Nome personaggio (opzionale, default: nome file): ").strip()
    character_name = char_input if char_input else None

    # TikTok cropping
    tiktok_input = input("\n📱 Generare anche cropping per TikTok (9:16)? [S/n]: ").strip().lower()
    enable_tiktok = tiktok_input in ("", "s", "si", "y", "yes")

    print("\n" + "-"*60)
    print(f"  ✅ Watermark: {'ATTIVO' if enable_watermark else 'DISATTIVATO'}")
    print(f"  ✅ Character: {character_name if character_name else 'Auto (da nome file)'}")
    print(f"  ✅ TikTok (9:16): {'ATTIVO' if enable_tiktok else 'DISATTIVATO'}")
    print("-"*60 + "\n")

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

    # Opzioni
    print("-" * 60)
    recursive_input = input("🔍 Processare sottocartelle? [S/n]: ").strip().lower()
    recursive = True if recursive_input in ("", "s", "si", "y", "yes") else False

    # =====================================================================
    # ELABORAZIONE INSTAGRAM (4:5)
    # =====================================================================
    templates_instagram = ["4x5"]
    print("\n📐 Formato Instagram: 4:5 (1080x1350) - Instagram feed portrait")

    print("\n" + "="*60)
    print("  🚀 INIZIO ELABORAZIONE INSTAGRAM...")
    print("="*60 + "\n")

    os.makedirs(output_folder, exist_ok=True)
    stats_instagram = batch_process(
        input_folder,
        output_folder,
        templates_instagram,
        recursive,
        use_smart_carousel=use_smart_carousel,
        enable_watermark=enable_watermark,
        hashtag_style=hashtag_style,
        character_name=character_name
    )
    print_stats(stats_instagram, use_smart_carousel=use_smart_carousel)

    # =====================================================================
    # ELABORAZIONE TIKTOK (9:16) - SE RICHIESTO
    # =====================================================================
    if enable_tiktok:
        print("\n" + "="*60)
        print("  📱 ELABORAZIONE TIKTOK")
        print("="*60 + "\n")

        print("📁 Seleziona la cartella di OUTPUT per TikTok...")
        output_folder_tiktok = select_folder("Seleziona cartella OUTPUT TikTok (immagini 9:16)")
        if not output_folder_tiktok:
            print("❌ Nessuna cartella selezionata. Salto elaborazione TikTok.")
        else:
            print(f"   ✅ Output TikTok: {output_folder_tiktok}\n")

            templates_tiktok = ["9x16"]
            print("📐 Formato TikTok: 9:16 (1080x1920) - TikTok/Reels vertical")

            print("\n" + "="*60)
            print("  🚀 INIZIO ELABORAZIONE TIKTOK...")
            print("="*60 + "\n")

            os.makedirs(output_folder_tiktok, exist_ok=True)
            stats_tiktok = batch_process(
                input_folder,
                output_folder_tiktok,
                templates_tiktok,
                recursive,
                use_smart_carousel=use_smart_carousel,
                enable_watermark=enable_watermark,
                hashtag_style=hashtag_style,
                character_name=character_name
            )
            print_stats(stats_tiktok, use_smart_carousel=use_smart_carousel)

    # =====================================================================
    # MESSAGGIO FINALE
    # =====================================================================
    print("\n" + "="*60)
    print("  📋 ALTRI FORMATI DISPONIBILI")
    print("="*60)
    print("\n  Per utilizzare altri formati di cropping, modifica manualmente")
    print("  la linea 1478 dello script cambiando:")
    print("     templates_instagram = [\"4x5\"]")
    print("\n  Formati disponibili:")
    print("     • 1x1       (1:1)   1080x1080  - Instagram post quadrato")
    print("     • 3x4       (3:4)   1080x1440  - Instagram portrait")
    print("     • 4x5       (4:5)   1080x1350  - Instagram feed portrait [ATTUALE]")
    print("     • 9x16      (9:16)  1080x1920  - TikTok/Reels vertical")
    print("     • 9x16_alt  (9:16)   820x1440  - Pinterest/Stories alternativo")
    print("     • 16x9      (16:9)  1920x1080  - YouTube thumbnail/landscape")
    print("\n  Esempio per usare più formati:")
    print("     templates_instagram = [\"4x5\", \"1x1\"]")
    print("\n" + "="*60 + "\n")
