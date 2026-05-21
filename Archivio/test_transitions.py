#!/usr/bin/env python3
"""
Script per testare tutte le transizioni di MoviePy con VERE sovrapposizioni
Usa 4 immagini per creare mini video con transizioni visibili tra le immagini
"""

import sys
from pathlib import Path
from moviepy import ImageClip, CompositeVideoClip, concatenate_videoclips, vfx
from PIL import Image
import numpy as np

# === CONFIG ===
VIDEO_SIZE = (1080, 1920)
DURATION_PER_IMG = 2.0
TRANSITION_DURATION = 1.0  # Durata della sovrapposizione
OUTPUT_FOLDER = Path("test_transitions_output")
TEST_IMAGES_FOLDER = Path("test_images")  # Metti qui le 4 immagini

# Transizioni da testare - ora con vere sovrapposizioni
TRANSITIONS_TO_TEST = [
    # Slide transitions - la nuova immagine scorre sopra la vecchia
    ("SlideIn_Bottom", "slidein", {'side': 'bottom'}),
    ("SlideIn_Top", "slidein", {'side': 'top'}),
    ("SlideIn_Left", "slidein", {'side': 'left'}),
    ("SlideIn_Right", "slidein", {'side': 'right'}),

    # CrossFade - dissolvenza incrociata tra le due immagini
    ("CrossFade", "crossfade", {}),

    # Fade through black - prima fade out, poi fade in
    ("Fade_Black", "fade_black", {}),

    # Fade through white - prima fade out bianco, poi fade in bianco
    ("Fade_White", "fade_white", {}),

    # Nessuna transizione - taglio netto
    ("Cut_NoTransition", "cut", {}),
]

def pad_image(img_path, target_size=VIDEO_SIZE):
    """Adatta l'immagine al formato video con sfondo sfocato"""
    from PIL import ImageFilter

    img = Image.open(img_path).convert("RGB")
    img_ratio = img.width / img.height
    target_ratio = target_size[0] / target_size[1]

    if img_ratio > target_ratio:
        new_width = target_size[0]
        new_height = int(target_size[0] / img_ratio)
    else:
        new_height = target_size[1]
        new_width = int(target_size[1] * img_ratio)

    img_resized = img.resize((new_width, new_height))
    background = img.resize(target_size).filter(ImageFilter.GaussianBlur(15))
    offset = ((target_size[0]-new_width)//2, (target_size[1]-new_height)//2)
    background.paste(img_resized, offset)

    return np.array(background)

def add_text_overlay(img_array, text):
    """Aggiunge testo in alto all'immagine"""
    from PIL import ImageDraw, ImageFont

    img = Image.fromarray(img_array)
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Sfondo nero semitrasparente per il testo
    draw.rectangle([0, 0, VIDEO_SIZE[0], 150], fill=(0, 0, 0, 200))

    # Font per il testo
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 60)
    except:
        font = ImageFont.load_default()

    # Centra il testo
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    x = (VIDEO_SIZE[0] - text_width) // 2

    # Disegna il testo
    draw.text((x, 50), text, font=font, fill=(255, 255, 255, 255))

    # Combina
    img_rgba = img.convert('RGBA')
    img_final = Image.alpha_composite(img_rgba, overlay)
    return np.array(img_final.convert('RGB'))

def apply_transition(clip1, clip2, transition_type, params):
    """
    Applica una transizione tra due clip con sovrapposizione

    clip1: clip uscente
    clip2: clip entrante
    transition_type: tipo di transizione
    params: parametri specifici della transizione

    Returns: clip combinata con la transizione
    """
    t_dur = TRANSITION_DURATION

    if transition_type == "cut":
        # Nessuna transizione - concatenazione diretta
        return concatenate_videoclips([clip1, clip2])

    elif transition_type == "crossfade":
        # CrossFade: dissolvenza incrociata
        clip1_out = clip1.with_effects([vfx.CrossFadeOut(duration=t_dur)])
        clip2_in = clip2.with_effects([vfx.CrossFadeIn(duration=t_dur)])

        # Sovrapponi le due clip
        clip2_shifted = clip2_in.with_start(clip1.duration - t_dur)
        return CompositeVideoClip([clip1_out, clip2_shifted])

    elif transition_type == "fade_black":
        # Fade through black: fade out + fade in
        clip1_out = clip1.with_effects([vfx.FadeOut(duration=t_dur)])
        clip2_in = clip2.with_effects([vfx.FadeIn(duration=t_dur)])

        # Crea un piccolo gap nero tra le clip
        return concatenate_videoclips([clip1_out, clip2_in])

    elif transition_type == "fade_white":
        # Fade through white: fade out bianco + fade in bianco
        clip1_out = clip1.with_effects([vfx.FadeOut(duration=t_dur, final_color=(255, 255, 255))])
        clip2_in = clip2.with_effects([vfx.FadeIn(duration=t_dur, initial_color=(255, 255, 255))])

        return concatenate_videoclips([clip1_out, clip2_in])

    elif transition_type == "slidein":
        # SlideIn: la nuova clip scorre sopra la vecchia
        side = params.get('side', 'left')

        # La vecchia clip rimane statica
        clip1_static = clip1

        # La nuova clip scorre dall'esterno
        clip2_slide = clip2.with_effects([vfx.SlideIn(duration=t_dur, side=side)])

        # Sovrapponi: la nuova clip inizia quando la vecchia sta per finire
        clip2_shifted = clip2_slide.with_start(clip1.duration - t_dur)
        return CompositeVideoClip([clip1_static, clip2_shifted])

    else:
        # Default: nessuna transizione
        return concatenate_videoclips([clip1, clip2])


def create_transition_video(transition_name, transition_type, transition_params, images):
    """Crea un video con la transizione specificata tra tutte le immagini"""
    print(f"🎬 Creazione video: {transition_name}")

    # Prepara tutte le clip base
    base_clips = []
    for idx, img_path in enumerate(images):
        # Prepara l'immagine
        img_array = pad_image(img_path)

        # Aggiungi overlay con nome transizione sulla prima immagine
        if idx == 0:
            img_array = add_text_overlay(img_array, transition_name)

        # Crea clip base
        clip = ImageClip(img_array).with_duration(DURATION_PER_IMG)
        base_clips.append(clip)

    # Applica le transizioni tra le clip
    if len(base_clips) == 0:
        raise ValueError("Nessuna clip da processare")

    # Inizia con la prima clip
    result = base_clips[0]

    # Aggiungi le altre clip con transizioni
    for i in range(1, len(base_clips)):
        result = apply_transition(result, base_clips[i], transition_type, transition_params)

    # Salva il video
    output_file = OUTPUT_FOLDER / f"{transition_name}.mp4"
    result.write_videofile(
        str(output_file),
        fps=30,
        codec="libx264",
        audio=False,
        threads=4,
        preset="fast"
    )

    print(f"✅ Creato: {output_file}")
    return output_file

def main():
    # Verifica che la cartella test_images esista
    if not TEST_IMAGES_FOLDER.exists():
        print(f"❌ Errore: La cartella '{TEST_IMAGES_FOLDER}' non esiste!")
        print(f"   Crea la cartella e metti dentro 4 immagini (JPG/PNG)")
        sys.exit(1)

    # Cerca le immagini
    images = sorted([
        f for f in TEST_IMAGES_FOLDER.iterdir()
        if f.suffix.lower() in ('.jpg', '.jpeg', '.png')
    ])

    if len(images) < 4:
        print(f"❌ Errore: Servono almeno 4 immagini nella cartella '{TEST_IMAGES_FOLDER}'")
        print(f"   Trovate solo {len(images)} immagini")
        sys.exit(1)

    # Usa le prime 4 immagini
    images = images[:4]
    print(f"📸 Trovate {len(images)} immagini:")
    for img in images:
        print(f"   - {img.name}")

    # Crea cartella output
    OUTPUT_FOLDER.mkdir(exist_ok=True)

    # Genera un video per ogni transizione
    print(f"\n🎥 Generazione di {len(TRANSITIONS_TO_TEST)} video di test...\n")

    created_videos = []
    for transition_name, transition_type, transition_params in TRANSITIONS_TO_TEST:
        try:
            video_path = create_transition_video(transition_name, transition_type, transition_params, images)
            created_videos.append(video_path)
        except Exception as e:
            print(f"⚠️ Errore con {transition_name}: {e}")
            import traceback
            traceback.print_exc()

    # Riepilogo
    print(f"\n{'='*70}")
    print(f"✅ COMPLETATO!")
    print(f"{'='*70}")
    print(f"Video creati: {len(created_videos)}/{len(TRANSITIONS_TO_TEST)}")
    print(f"Cartella output: {OUTPUT_FOLDER.absolute()}")
    print(f"\n📁 Video generati:")
    for video in created_videos:
        print(f"   - {video.name}")

    print(f"\n💡 Suggerimento: Guarda i video per scegliere la transizione preferita,")
    print(f"   poi modifica autorender.py alla riga ~284 per applicarla!")

if __name__ == "__main__":
    main()
