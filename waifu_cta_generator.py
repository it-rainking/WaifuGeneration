#!/usr/bin/env python3
"""
WaifuLullabies CTA Image Generator
Automatizza: caricamento immagini → applicazione testo CTA → watermark → export
"""

import os
import sys
import subprocess

# ==================== VERIFICA DIPENDENZE ====================
def check_and_install_dependencies():
    """
    Verifica la presenza delle dipendenze e le installa se mancanti
    """
    required_packages = {
        'PIL': 'Pillow',  # nome import: nome package
        'numpy': 'numpy'
    }

    missing_packages = []

    print("🔍 Verifica dipendenze...")
    for import_name, package_name in required_packages.items():
        try:
            __import__(import_name)
            print(f"  ✅ {package_name} installato")
        except ImportError:
            print(f"  ❌ {package_name} mancante")
            missing_packages.append(package_name)

    if missing_packages:
        print(f"\n📦 Installazione pacchetti mancanti: {', '.join(missing_packages)}")
        try:
            subprocess.check_call([
                sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'
            ])
            subprocess.check_call([
                sys.executable, '-m', 'pip', 'install', *missing_packages
            ])
            print("✅ Tutti i pacchetti sono stati installati con successo!")
        except subprocess.CalledProcessError as e:
            print(f"❌ Errore durante l'installazione: {e}")
            print("Prova a installare manualmente con: pip install Pillow numpy")
            sys.exit(1)
    else:
        print("✅ Tutte le dipendenze sono soddisfatte!\n")

# Esegui verifica prima di importare
check_and_install_dependencies()

# Importa le dipendenze dopo la verifica
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

# ==================== CONFIGURAZIONE ====================
CONFIG = {
    # Testo 
    'font_path': '/Users/nf/Library/Fonts/BricolageGrotesque-VariableFont_opsz,wdth,wght.ttf',  # Font di sistema macOS
    'font_size': 70,
    'text_color': '#ff3131',  # Rosso intenso per il testo principale
    'text_position_y': 250,  # Distanza dal bordo superiore
    'text_max_width': 950,  # Larghezza massima per word wrap (margini 65px per lato)
    
    # Effetto Neon
    'neon_enabled': True,
    'neon_blur_radius': 40,  # ✏️ Aumentato blur per glow più ampio
    'neon_glow_color': (255, 200, 200, 255),  # ✏️ ROSA CHIARISSIMO quasi bianco (#ffc8c8)
    'neon_inner_glow_color': (255, 100, 100, 255),  # ✏️ Rosa medio per layer interno
    'neon_layers': 5,  # ✏️ 5 layer per intensità massima
    
    # Watermark
    'watermark_opacity': 10,  # 10% trasparenza
    'watermark_scale': 0.7,  # 70% della larghezza immagine
    'watermark_position': 'center',  # 'center', 'bottom-right', 'bottom-left'
    
    # Dimensioni immagine
    'target_width': 1080,
    'target_height': 1350,
    
    # Output
    'output_suffix': '_CTA'
}

def create_neon_text_OLD_BLUR_APPROACH(base_image, text_lines, position, font, color, glow_color, blur_radius, line_spacing=20):
    """
    APPROCCIO PRECEDENTE - Commentato
    Crea effetto neon con glow CHIARO/LUMINOSO visibile
    Usa colori progressivamente più chiari per evitare alone scuro
    PROBLEMA: Il blur crea alone scuro su sfondi scuri
    """
    x, y = position
    img_size = base_image.size
    
    # Converti base in RGBA
    base = base_image.convert('RGBA')
    
    # Calcola altezza totale del blocco di testo
    if isinstance(text_lines, str):
        text_lines = [text_lines]
    
    # Colore inner glow (più scuro)
    inner_glow = CONFIG.get('neon_inner_glow_color', glow_color)
    
    # Layer 1: Glow ULTRA WIDE (massima diffusione, colore chiaro)
    glow_ultra = Image.new('RGBA', img_size, (0, 0, 0, 0))
    glow_draw_ultra = ImageDraw.Draw(glow_ultra)
    
    current_y = y
    for line in text_lines:
        glow_draw_ultra.text((x, current_y), line, font=font, fill=glow_color, anchor="ma")
        bbox = glow_draw_ultra.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    glow_ultra = glow_ultra.filter(ImageFilter.GaussianBlur(int(blur_radius * 1.8)))
    base = Image.alpha_composite(base, glow_ultra)
    
    # Layer 2: Glow esterno wide (colore chiaro)
    glow_outer = Image.new('RGBA', img_size, (0, 0, 0, 0))
    glow_draw_outer = ImageDraw.Draw(glow_outer)
    
    current_y = y
    for line in text_lines:
        glow_draw_outer.text((x, current_y), line, font=font, fill=glow_color, anchor="ma")
        bbox = glow_draw_outer.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    glow_outer = glow_outer.filter(ImageFilter.GaussianBlur(int(blur_radius * 1.2)))
    base = Image.alpha_composite(base, glow_outer)
    
    # Layer 3: Glow medio (colore chiaro)
    glow_medium = Image.new('RGBA', img_size, (0, 0, 0, 0))
    glow_draw_medium = ImageDraw.Draw(glow_medium)
    
    current_y = y
    for line in text_lines:
        glow_draw_medium.text((x, current_y), line, font=font, fill=glow_color, anchor="ma")
        bbox = glow_draw_medium.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    glow_medium = glow_medium.filter(ImageFilter.GaussianBlur(blur_radius))
    base = Image.alpha_composite(base, glow_medium)
    
    # Layer 4: Glow interno medio (colore medio)
    glow_inner = Image.new('RGBA', img_size, (0, 0, 0, 0))
    glow_draw_inner = ImageDraw.Draw(glow_inner)
    
    current_y = y
    for line in text_lines:
        glow_draw_inner.text((x, current_y), line, font=font, fill=inner_glow, anchor="ma")
        bbox = glow_draw_inner.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    glow_inner = glow_inner.filter(ImageFilter.GaussianBlur(blur_radius // 2))
    base = Image.alpha_composite(base, glow_inner)
    
    # Layer 5: Glow stretto (colore medio/scuro)
    glow_tight = Image.new('RGBA', img_size, (0, 0, 0, 0))
    glow_draw_tight = ImageDraw.Draw(glow_tight)
    
    current_y = y
    for line in text_lines:
        glow_draw_tight.text((x, current_y), line, font=font, fill=inner_glow, anchor="ma")
        bbox = glow_draw_tight.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    glow_tight = glow_tight.filter(ImageFilter.GaussianBlur(blur_radius // 4))
    base = Image.alpha_composite(base, glow_tight)
    
    # Layer 6: Testo principale (nitido, rosso scuro)
    text_layer = Image.new('RGBA', img_size, (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)
    
    current_y = y
    for line in text_lines:
        text_draw.text((x, current_y), line, font=font, fill=color, anchor="ma")
        bbox = text_draw.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    final = Image.alpha_composite(base, text_layer)
    return final


def create_neon_text(base_image, text_lines, position, font, color, glow_color, blur_radius, line_spacing=20):
    """
    APPROCCIO SEMPLIFICATO - 1 stroke sfumato
    Usa 1 solo stroke ben sfumato per effetto neon morbido e pulito
    """
    x, y = position
    img_size = base_image.size
    
    # Converti base in RGBA
    base = base_image.convert('RGBA')
    
    # Calcola altezza totale del blocco di testo
    if isinstance(text_lines, str):
        text_lines = [text_lines]
    
    # Layer 1: Stroke UNICO (rosa CHIARISSIMO) + BLUR per glow morbido
    glow_layer = Image.new('RGBA', img_size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    
    current_y = y
    for line in text_lines:
        # Stroke unico rosa CHIARISSIMO (#ffc8c8)
        glow_draw.text((x, current_y), line, font=font, fill=(255, 200, 200, 255), 
                       stroke_width=20, stroke_fill=(255, 200, 200, 255), anchor="ma")
        bbox = glow_draw.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    # Sfumo molto per effetto morbido
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(12))
    base = Image.alpha_composite(base, glow_layer)
    
    # Layer 2: Testo principale FINALE (nitido, rosso scuro)
    text_layer = Image.new('RGBA', img_size, (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)
    
    current_y = y
    for line in text_lines:
        # Testo nitido senza stroke
        text_draw.text((x, current_y), line, font=font, fill=color, anchor="ma")
        bbox = text_draw.textbbox((x, current_y), line, font=font, anchor="ma")
        line_height = bbox[3] - bbox[1]
        current_y += line_height + line_spacing
    
    final = Image.alpha_composite(base, text_layer)
    return final

def apply_watermark(image, watermark_path, opacity_percent, scale_percent, position='center'):
    """
    Applica watermark con trasparenza e dimensione specificate
    """
    if not os.path.exists(watermark_path):
        print(f"⚠️  Watermark non trovato: {watermark_path}")
        return image
    
    watermark = Image.open(watermark_path).convert('RGBA')
    
    # Ridimensiona watermark secondo scale_percent della larghezza immagine
    target_width = int(image.width * scale_percent)
    ratio = target_width / watermark.width
    new_size = (target_width, int(watermark.height * ratio))
    watermark = watermark.resize(new_size, Image.Resampling.LANCZOS)
    
    # Applica opacità
    alpha = watermark.getchannel('A')
    alpha = alpha.point(lambda p: int(p * (opacity_percent / 100)))
    watermark.putalpha(alpha)
    
    # Calcola posizione
    if position == 'center':
        x = (image.width - watermark.width) // 2
        y = (image.height - watermark.height) // 2
    elif position == 'bottom-right':
        x = image.width - watermark.width - 50
        y = image.height - watermark.height - 50
    elif position == 'bottom-left':
        x = 50
        y = image.height - watermark.height - 50
    else:
        x, y = 0, 0
    
    # Composite
    image_rgba = image.convert('RGBA')
    image_rgba.paste(watermark, (x, y), watermark)
    
    return image_rgba

def hex_to_rgb(hex_color):
    """Converte colore hex in RGB"""
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def wrap_text(text, font, max_width):
    """
    Divide il testo su più righe per rispettare la larghezza massima
    """
    words = text.split()
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word])
        # Usa un'immagine temporanea per calcolare la larghezza
        test_img = Image.new('RGB', (1, 1))
        test_draw = ImageDraw.Draw(test_img)
        bbox = test_draw.textbbox((0, 0), test_line, font=font)
        width = bbox[2] - bbox[0]
        
        if width <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
                current_line = [word]
            else:
                # Parola singola troppo lunga, la aggiungiamo comunque
                lines.append(word)
    
    if current_line:
        lines.append(' '.join(current_line))
    
    return lines

def get_font(font_size):
    """
    Cerca e carica un font disponibile sul sistema
    """
    # Lista di font da provare in ordine di preferenza
    font_paths = [
        CONFIG['font_path'],
        '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
        '/System/Library/Fonts/Helvetica.ttc',
        '/Library/Fonts/Arial Bold.ttf',
        '/System/Library/Fonts/SFNS.ttf',
    ]

    for font_path in font_paths:
        try:
            return ImageFont.truetype(font_path, font_size)
        except:
            continue

    # Se nessun font funziona, usa il font di default
    print(f"  ⚠️  Nessun font personalizzato trovato, uso font di default")
    return ImageFont.load_default()

def process_image(image_path, text, watermark_path, output_dir):
    """
    Processa singola immagine: applica testo + watermark
    """
    try:
        # Carica immagine
        img = Image.open(image_path).convert('RGB')

        # Ridimensiona se necessario
        if img.size != (CONFIG['target_width'], CONFIG['target_height']):
            print(f"  ↻ Ridimensionamento da {img.size} a {CONFIG['target_width']}x{CONFIG['target_height']}")
            img = img.resize((CONFIG['target_width'], CONFIG['target_height']), Image.Resampling.LANCZOS)

        # Converti in RGBA per trasparenze
        img = img.convert('RGBA')

        # Carica font con fallback automatico
        font = get_font(CONFIG['font_size'])
        
        # Applica word wrap al testo
        text_lines = wrap_text(text, font, CONFIG['text_max_width'])
        
        # Calcola posizione centrata orizzontalmente
        text_x = CONFIG['target_width'] // 2  # Centro dell'immagine
        text_y = CONFIG['text_position_y']
        
        # Applica testo (con o senza effetto neon)
        color_rgb = hex_to_rgb(CONFIG['text_color'])
        
        if CONFIG.get('neon_enabled', True):
            print(f"  ✨ Applicazione effetto neon ({len(text_lines)} righe)...")
            img = create_neon_text(
                img,
                text_lines,
                (text_x, text_y), 
                font, 
                color_rgb, 
                CONFIG['neon_glow_color'],
                CONFIG['neon_blur_radius']
            )
        else:
            print(f"  📝 Applicazione testo semplice ({len(text_lines)} righe)...")
            # Testo senza effetto neon (multiriga)
            text_layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
            text_draw = ImageDraw.Draw(text_layer)
            
            current_y = text_y
            for line in text_lines:
                text_draw.text((text_x, current_y), line, font=font, fill=color_rgb, anchor="ma")
                bbox = text_draw.textbbox((text_x, current_y), line, font=font, anchor="ma")
                line_height = bbox[3] - bbox[1]
                current_y += line_height + 20  # line spacing
            
            img = Image.alpha_composite(img, text_layer)
        
        # Applica watermark
        print(f"  🏷️  Applicazione watermark ({int(CONFIG['watermark_scale']*100)}% dimensione, opacità {CONFIG['watermark_opacity']}%)...")
        img = apply_watermark(img, watermark_path, CONFIG['watermark_opacity'], CONFIG['watermark_scale'])
        
        # Salva output
        base_name = os.path.splitext(os.path.basename(image_path))[0]
        output_name = f"{base_name}{CONFIG['output_suffix']}.png"
        output_path = os.path.join(output_dir, output_name)
        
        # Converti in RGB per PNG ottimizzato
        img_rgb = img.convert('RGB')
        img_rgb.save(output_path, 'PNG', quality=95)
        
        print(f"  ✅ Salvato: {output_name}")
        return output_path
        
    except Exception as e:
        print(f"  ❌ Errore: {str(e)}")
        return None

def read_texts_from_file(file_path):
    """
    Legge file TXT e ritorna lista di righe (frasi CTA)
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = [line.strip() for line in f.readlines() if line.strip()]
    return lines

def main():
    """
    Funzione principale di esecuzione
    """
    print("=" * 60)
    print("🎨 WaifuLullabies CTA Generator")
    print("=" * 60)

    # Percorsi - usa directory corrente se non specificato
    script_dir = os.path.dirname(os.path.abspath(__file__))

    # Cerca prima nella directory dello script, poi in Downloads
    if os.path.exists(os.path.join(script_dir, 'uploads')):
        input_dir = os.path.join(script_dir, 'uploads')
    else:
        downloads_dir = os.path.expanduser('~/Downloads')
        input_dir = os.path.join(downloads_dir, 'uploads')

    # Output nella stessa posizione dell'input
    output_dir = os.path.join(os.path.dirname(input_dir), 'outputs')

    text_file = os.path.join(input_dir, 'file_1_.txt')
    watermark_file = os.path.join(input_dir, 'WaifuLullabies_logo.png')

    print(f"\n📂 Directory input: {input_dir}")
    print(f"📂 Directory output: {output_dir}")
    
    # Crea directory output se non esiste
    os.makedirs(output_dir, exist_ok=True)
    
    # Leggi testi
    if not os.path.exists(text_file):
        print(f"❌ File testi non trovato: {text_file}")
        return
    
    texts = read_texts_from_file(text_file)
    print(f"\n📝 Testi caricati: {len(texts)} frasi")
    for i, text in enumerate(texts, 1):
        print(f"  {i}. {text}")
    
    # Trova immagini
    image_extensions = ('.jpg', '.jpeg', '.png', '.webp')
    images = [f for f in os.listdir(input_dir)
              if f.lower().endswith(image_extensions) and 'logo' not in f.lower()]

    # Ordina alfabeticamente
    images.sort()

    print(f"\n🖼️  Immagini trovate: {len(images)} (ordine alfabetico)")
    
    if len(images) == 0:
        print("❌ Nessuna immagine trovata!")
        return
    
    # Associa testi a immagini (ciclico se testi < immagini)
    print(f"\n⚙️  Avvio elaborazione...\n")
    
    processed = 0
    for i, image_name in enumerate(images):
        text = texts[i % len(texts)]  # Cicla i testi se finiscono
        
        print(f"[{i+1}/{len(images)}] {image_name}")
        print(f"  📄 Testo: \"{text}\"")
        
        image_path = os.path.join(input_dir, image_name)
        result = process_image(image_path, text, watermark_file, output_dir)
        
        if result:
            processed += 1
        print()
    
    print("=" * 60)
    print(f"✨ COMPLETATO: {processed}/{len(images)} immagini processate")
    print(f"📂 Output salvato in: {output_dir}")
    print("=" * 60)

if __name__ == '__main__':
    main()
