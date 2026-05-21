# video_autorender_batch_gui_full.py
import sys, subprocess, importlib.util, os, random, datetime
from pathlib import Path

# === Verifica/installazione dipendenze ===
def check_and_install_dependencies():
    required = {"moviepy": "moviepy", "PIL": "Pillow", "numpy": "numpy"}
    missing = []
    for module_name, package_name in required.items():
        if importlib.util.find_spec(module_name) is None:
            missing.append(package_name)
    if missing:
        print(f"⚙️ Installazione dipendenze mancanti: {', '.join(missing)}")
        subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
        print("✅ Dipendenze installate. Riavvia lo script.")
        sys.exit(0)

check_and_install_dependencies()

# Importa dopo aver verificato le dipendenze
from PIL import Image, ImageFilter, ImageDraw, ImageFont
from moviepy import ImageClip, CompositeVideoClip, concatenate_videoclips, vfx, AudioFileClip
import numpy as np
import tkinter as tk
from tkinter import filedialog

# === CONFIG ===
VIDEO_SIZE = (1080, 1920)
DURATION_PER_IMG = 2.0
AUDIO_FOLDER = Path("audio")  # mettere file mp3 o wav qui
WATERMARK_IMAGE = Path("watermark.png")  # immagine watermark 250x250 trasparente

HOOKS = [
    "Can you guess what happens next? 👀",
    "Wait for the final reveal...",
    "Something unexpected is coming!",
    "Watch closely, you won’t believe this!",
    "The ending will shock you!"
]

TENSIONS = [
    "Don’t miss the last image!",
    "Only true fans will notice this...",
    "Pay attention, the ending is wild!",
    "See how this unfolds!",
    "Hold on for the final surprise!"
]

CTAS = [
    "Comment your guess! 🔥",
    "Save this for later 💾",
    "Share with a friend who would love this!",
    "Double-tap if you like this!",
    "Tag someone who needs to see this!"
]

CLOSING_TEXTS = [
    "Can you guess what happens next? 👀",
    "What do you think happens after this moment?",
    "Would you dare to find out what comes next?",
    "You’ve seen the calm... ready for the storm?",
    "This was just the beginning — can you handle the rest?"
]

# === GUI per selezione cartelle ===
# Sopprime il warning NSOpenPanel di macOS
import warnings
warnings.filterwarnings("ignore")
stderr_backup = sys.stderr
sys.stderr = open(os.devnull, 'w')

root = tk.Tk()
root.withdraw()

sys.stderr.close()
sys.stderr = stderr_backup

input_root = filedialog.askdirectory(title="Seleziona cartella principale batch input")
if not input_root:
    print("Nessuna cartella selezionata, esco.")
    sys.exit(0)
output_root = filedialog.askdirectory(title="Seleziona cartella principale output")
if not output_root:
    print("Nessuna cartella selezionata, esco.")
    sys.exit(0)

input_root = Path(input_root)
output_root = Path(output_root)

# === FUNZIONI HELPER ===
def add_watermarks(img_array, watermark_text="@WaifuLullabies"):
    """Aggiunge watermark centrale (immagine) e firma in basso a sinistra (testo)"""
    img = Image.fromarray(img_array)

    # Crea layer trasparente per watermark
    overlay = Image.new('RGBA', img.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(overlay)

    # Watermark centrale - immagine 250x250 con trasparenza 85%
    if WATERMARK_IMAGE.exists():
        watermark = Image.open(WATERMARK_IMAGE).convert('RGBA')
        # Ridimensiona a 250x250 se necessario
        watermark = watermark.resize((250, 250), Image.LANCZOS)

        # Applica trasparenza 85% (255 * 0.85 = 217)
        alpha = watermark.split()[3]
        alpha = alpha.point(lambda p: int(p * 0.85))
        watermark.putalpha(alpha)

        # Posiziona al centro
        x_center = (VIDEO_SIZE[0] - 250) // 2
        y_center = (VIDEO_SIZE[1] - 250) // 2
        overlay.paste(watermark, (x_center, y_center), watermark)

    # Firma in basso a sinistra - testo
    try:
        font_signature = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
    except:
        font_signature = ImageFont.load_default()

    draw.text((30, VIDEO_SIZE[1] - 70), watermark_text, font=font_signature, fill=(255, 255, 255, 200))

    # Combina con immagine originale
    img_rgba = img.convert('RGBA')
    img_final = Image.alpha_composite(img_rgba, overlay)
    return np.array(img_final.convert('RGB'))

def pad_image(img_path, target_size=VIDEO_SIZE):
    img = Image.open(img_path).convert("RGB")
    img_ratio = img.width / img.height
    target_ratio = target_size[0] / target_size[1]

    if img_ratio > target_ratio:
        new_width = target_size[0]
        new_height = int(target_size[0] / img_ratio)
    else:
        new_height = target_size[1]
        new_width = int(target_size[1] * target_ratio)

    img_resized = img.resize((new_width, new_height))
    background = img.resize(target_size).filter(ImageFilter.GaussianBlur(15))
    offset = ((target_size[0]-new_width)//2, (target_size[1]-new_height)//2)
    background.paste(img_resized, offset)

    # Aggiungi watermark
    return add_watermarks(np.array(background))

def slow_zoom(clip, zoom_factor=1.05):
    # Semplice resize statico invece di zoom animato per compatibilità
    return clip.with_effects([vfx.Resize(zoom_factor)])

def blur_clip(image_path, duration=2.5, text="Can you guess what happens next? 👀"):
    """Crea clip finale con sfocatura e CTA stilizzata"""
    img = Image.open(image_path).convert("RGB").resize(VIDEO_SIZE)
    img_blur = img.filter(ImageFilter.GaussianBlur(25))

    # Crea overlay semitrasparente per miglior leggibilità
    overlay = Image.new('RGBA', VIDEO_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Rettangolo semitrasparente dietro al testo
    margin = 100
    rect_coords = [margin, VIDEO_SIZE[1]//2 - 250, VIDEO_SIZE[0] - margin, VIDEO_SIZE[1]//2 + 250]
    draw.rounded_rectangle(rect_coords, radius=30, fill=(0, 0, 0, 180))

    # Font per il testo
    try:
        font_main = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 85)
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 50)
    except:
        font_main = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Suddividi il testo su più righe se necessario
    lines = []
    max_width = VIDEO_SIZE[0] - 2 * margin - 80
    words = text.split()
    current_line = []

    for word in words:
        test_line = ' '.join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font_main)
        if bbox[2] - bbox[0] <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
    if current_line:
        lines.append(' '.join(current_line))

    # Combina sfocatura con overlay
    img_rgba = img_blur.convert('RGBA')
    img_with_bg = Image.alpha_composite(img_rgba, overlay)
    draw = ImageDraw.Draw(img_with_bg)

    # Disegna il testo centrato
    y_offset = VIDEO_SIZE[1]//2 - (len(lines) * 100) // 2
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font_main)
        text_width = bbox[2] - bbox[0]
        x = (VIDEO_SIZE[0] - text_width) // 2

        # Outline dorato per effetto premium
        for adj_x in range(-4, 5):
            for adj_y in range(-4, 5):
                if adj_x != 0 or adj_y != 0:
                    draw.text((x+adj_x, y_offset+adj_y), line, font=font_main, fill=(255, 215, 0, 255))
        # Testo bianco sopra
        draw.text((x, y_offset), line, font=font_main, fill=(255, 255, 255, 255))
        y_offset += 100

    # Aggiungi watermark anche qui
    final_img = add_watermarks(np.array(img_with_bg.convert('RGB')))

    return ImageClip(final_img).with_duration(duration)

def create_blurred_image_for_ig(image_path, text, output_folder):
    img = Image.open(image_path).convert("RGB")
    img_blur = img.filter(ImageFilter.GaussianBlur(15))
    draw = ImageDraw.Draw(img_blur)
    try:
        font = ImageFont.truetype("Arial.ttf", 60)
    except:
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 60)
        except:
            font = ImageFont.load_default()

    # Usa textbbox invece di textsize (deprecato)
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    x = (img.width - w) // 2
    y = (img.height - h) // 2

    # Disegna outline nero
    for adj_x in range(-2, 3):
        for adj_y in range(-2, 3):
            draw.text((x+adj_x, y+adj_y), text, font=font, fill="black")
    # Testo bianco sopra
    draw.text((x, y), text, font=font, fill="white")

    filename = output_folder / f"{len(list(output_folder.iterdir()))+1}.jpg"
    img_blur.save(filename)
    return filename

def generate_caption():
    hook = random.choice(HOOKS)
    tension = random.choice(TENSIONS)
    cta = random.choice(CTAS)
    return f"{hook}\n{tension}\n{cta}"

def select_random_audio():
    if not AUDIO_FOLDER.exists() or not any(AUDIO_FOLDER.iterdir()):
        return None
    return random.choice(list(AUDIO_FOLDER.glob("*.mp3")) + list(AUDIO_FOLDER.glob("*.wav")))

# === MAIN BATCH PROCESSING ===
batches = [d for d in input_root.iterdir() if d.is_dir()]
if not batches:
    print("Nessuna sotto-cartella trovata in input, esco.")
    sys.exit(0)

for batch in batches:
    print(f"\n🎬 Elaborazione batch: {batch.name}")
    images = sorted([f for f in batch.iterdir() if f.suffix.lower() in ('.jpg','.jpeg','.png')])
    if len(images) < 5:
        print(f"⚠️ Batch {batch.name} ha meno di 5 immagini, skipping.")
        continue

    # cartelle output per batch
    batch_output_tiktok = output_root / batch.name / "output_tiktok"
    batch_output_ig = output_root / batch.name / "output_instagram"
    batch_output_tiktok.mkdir(parents=True, exist_ok=True)
    batch_output_ig.mkdir(parents=True, exist_ok=True)

    closing_text = random.choice(CLOSING_TEXTS)
    caption_text = generate_caption()

    # --- TikTok video con transizioni ---
    clips = []
    transitions = [vfx.SlideIn, vfx.SlideOut, vfx.CrossFadeIn, vfx.CrossFadeOut]

    for idx, img_path in enumerate(images):
        clip = ImageClip(pad_image(img_path)).with_duration(DURATION_PER_IMG)
        clip = slow_zoom(clip)

        # Aggiungi transizione in entrata (slide dal basso)
        if idx > 0:
            clip = clip.with_effects([vfx.SlideIn(duration=0.5, side='bottom')])

        clips.append(clip)

    # Clip finale con CTA
    clips.append(blur_clip(images[-1], duration=2.5, text=closing_text))

    # Concatena con crossfade tra clip
    final_clip = concatenate_videoclips(clips, method="compose")

    audio_file = select_random_audio()
    if audio_file:
        final_clip = final_clip.with_audio(AudioFileClip(str(audio_file)).subclipped(0, final_clip.duration))
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    tiktok_output = batch_output_tiktok / f"video_{ts}.mp4"
    final_clip.write_videofile(str(tiktok_output), fps=30, codec="libx264", audio=True, threads=4, preset="medium")
    print(f"✅ Video TikTok creato: {tiktok_output}")

    # salva caption
    caption_file = batch_output_tiktok / f"caption_{ts}.txt"
    with open(caption_file, "w", encoding="utf-8") as f:
        f.write(caption_text)
    print(f"📝 Caption generata: {caption_file}")

    # --- Instagram carosello ---
    for i, img_path in enumerate(images):
        ext = img_path.suffix
        dest = batch_output_ig / f"{i+1}{ext}"
        Image.open(img_path).save(dest)
    create_blurred_image_for_ig(images[-1], closing_text, batch_output_ig)
    print(f"✅ Carosello Instagram pronto in {batch_output_ig}")

print("\n🎉 Tutti i batch elaborati con video, caroselli e caption!")
