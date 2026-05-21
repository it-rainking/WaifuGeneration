import os
import subprocess
import sys

# Installa dipendenze mancanti
def install_dependencies():
    try:
        import pytorch_lightning
    except ImportError:
        print("🔧 Installando pytorch_lightning...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pytorch_lightning"])
        print("✅ pytorch_lightning installato")

install_dependencies()

# Cartella modelli
models_dir = "/workspace/stable-diffusion-webui/models/Stable-diffusion"

# Prompt
positive_prompt = "A young and busty very explicit teen, with long flowing hot red hair and piercing green eyes, dressed in a skimpy outfit that leaves little to the imagination. She stands in a very explicit pose, one hand playing coyly with the ties of her bikini, which barely contains her ample cleavage. The scene is illuminated by a soft, erotic glow, hinting at the steamy encounters about to unfold. The colors are vibrant and the details are meticulously drawn, with a focus on the anatomies and the sheen of their skin, adding to the allure and sensuality of the scene. NSFW and explicit pose, , no text, no logo"
negative_prompt = "low quality, blurry, bad anatomy, deformed, missing limbs, extra limbs, mutated hands, poorly drawn, cropped head, text artifacts, watermark, signature, oversaturated, monochrome, grayscale, cartoonish, unrealistic proportions, censoring, jpeg artifacts, overexposed"

# Parametri generazione
cfg_scale = 7.5
steps = 30
width = 512
height = 768
seed = 12345  # fisso per comparazione
output_dir = "outputs/"
os.makedirs(output_dir, exist_ok=True)

# Loop su modelli
for model in os.listdir(models_dir):
    if model.endswith(".safetensors") or model.endswith(".ckpt"):
        model_name = os.path.splitext(model)[0]
        model_path = os.path.join(models_dir, model)

        print(f"\n🔹 Genero immagine con: {model_name}")

        # Nome output [modello]-[seed].png
        out_name = f"{model_name}-{seed}.png"
        out_path = os.path.join(output_dir, out_name)

        cmd = [
            "python3", "/workspace/stable-diffusion-webui/webui.py",
            "--prompt", positive_prompt,
            "--negative_prompt", negative_prompt,
            "--ckpt", model_path,
            "--outdir", output_dir,
            "--steps", str(steps),
            "--cfg_scale", str(cfg_scale),
            "--W", str(width),
            "--H", str(height),
            "--seed", str(seed),
            "--n_samples", "1"
        ]

        try:
            subprocess.run(cmd, check=True)
            # Rinomino file generato (alcuni frontend non rispettano il nome)
            latest = max(
                [os.path.join(output_dir, f) for f in os.listdir(output_dir)],
                key=os.path.getctime
            )
            os.rename(latest, out_path)
        except Exception as e:
            print(f"⚠️ Errore con {model_name}: {e}")

print("\n✅ Tutte le immagini sono pronte in:", output_dir)
