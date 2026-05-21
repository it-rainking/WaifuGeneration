import os
import json

# Cartella base (puoi cambiarla se vuoi puntare altrove)
BASE_DIR = "workspace/stable-diffusion-webui/models/Stable-diffusion"
OUTPUT_TXT = "workspace_scan.txt"
OUTPUT_JSON = "workspace_scan.json"

# Estensioni e regole per classificare i file
CHECKPOINT_EXT = [".ckpt", ".safetensors"]
LORA_KEYWORDS = ["lora", "LoRA"]
VAE_EXT = [".vae.pt", ".ckpt", ".pt"]
UPSCALE_KEYWORDS = ["esrgan", "ldsr", "scunet", "upscale"]

def scan_workspace(base_dir):
    checkpoints, loras, vaes, upscalers = [], [], [], []

    for root, dirs, files in os.walk(base_dir):
        for f in files:
            fpath = os.path.join(root, f)

            # Checkpoint
            if any(f.endswith(ext) for ext in CHECKPOINT_EXT):
                checkpoints.append(f)

            # LoRA
            if any(k.lower() in f.lower() for k in LORA_KEYWORDS):
                loras.append(f)

            # VAE
            if any(f.endswith(ext) for ext in VAE_EXT) or "vae" in f.lower():
                vaes.append(f)

            # Upscaler
            if any(k.lower() in f.lower() for k in UPSCALE_KEYWORDS):
                upscalers.append(f)

    return checkpoints, loras, vaes, upscalers

def save_txt(checkpoints, loras, vaes, upscalers, output_file):
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("===== SCAN WORKSPACE REPORT =====\n\n")

        f.write("=== Checkpoints ===\n")
        for c in checkpoints:
            f.write(f"- {c}\n")
        f.write("\n")

        f.write("=== LoRA ===\n")
        for l in loras:
            f.write(f"- {l}\n")
        f.write("\n")

        f.write("=== VAE ===\n")
        for v in vaes:
            f.write(f"- {v}\n")
        f.write("\n")

        f.write("=== Upscaler ===\n")
        for u in upscalers:
            f.write(f"- {u}\n")
        f.write("\n")

    print(f"✅ Report TXT generato in: {output_file}")

def save_json(checkpoints, loras, vaes, upscalers, output_file):
    data = {
        "checkpoints": checkpoints,
        "loras": loras,
        "vaes": vaes,
        "upscalers": upscalers
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"✅ Report JSON generato in: {output_file}")

if __name__ == "__main__":
    checkpoints, loras, vaes, upscalers = scan_workspace(BASE_DIR)
    save_txt(checkpoints, loras, vaes, upscalers, OUTPUT_TXT)
    save_json(checkpoints, loras, vaes, upscalers, OUTPUT_JSON)
