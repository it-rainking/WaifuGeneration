#!/usr/bin/env python3
"""
Test modelli tramite API REST - Molto più veloce della CLI
"""
import os
import requests
import base64
import json
import time

# Configurazione API
SD_API_BASE = "https://5e4580i13jalfk-3000.proxy.runpod.net"  # Cambia con il tuo URL
API_ENDPOINT = f"{SD_API_BASE}/sdapi/v1/txt2img"

# Prompt
positive_prompt = "A young and busty very explicit teen, with long flowing hot red hair and piercing green eyes, dressed in a skimpy outfit that leaves little to the imagination. She stands in a very explicit pose, one hand playing coyly with the ties of her bikini, which barely contains her ample cleavage. The scene is illuminated by a soft, erotic glow, hinting at the steamy encounters about to unfold. The colors are vibrant and the details are meticulously drawn, with a focus on the anatomies and the sheen of their skin, adding to the allure and sensuality of the scene. NSFW and explicit pose, , no text, no logo"
negative_prompt = "low quality, blurry, bad anatomy, deformed, missing limbs, extra limbs, mutated hands, poorly drawn, cropped head, text artifacts, watermark, signature, oversaturated, monochrome, grayscale, cartoonish, unrealistic proportions, censoring, jpeg artifacts, overexposed"

# Parametri generazione
params = {
    "cfg_scale": 7.5,
    "steps": 30,
    "width": 512,
    "height": 768,
    "seed": 12345,  # fisso per comparazione
    "sampler_name": "Euler a",
    "batch_size": 1,
    "n_iter": 1,
}

output_dir = "/workspace/outputs/"
os.makedirs(output_dir, exist_ok=True)

def test_api_connection():
    """Testa se l'API è raggiungibile"""
    try:
        response = requests.get(f"{SD_API_BASE}/sdapi/v1/sd-models", timeout=10)
        if response.status_code == 200:
            print("✅ API raggiungibile")
            return True
        else:
            print(f"❌ API errore: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Errore connessione API: {e}")
        return False

def get_available_models():
    """Ottiene lista modelli disponibili"""
    try:
        response = requests.get(f"{SD_API_BASE}/sdapi/v1/sd-models", timeout=10)
        if response.status_code == 200:
            models = response.json()
            return [(m['title'], m['model_name']) for m in models]
        else:
            print(f"❌ Errore caricamento modelli: {response.status_code}")
            return []
    except Exception as e:
        print(f"❌ Errore API modelli: {e}")
        return []

def verify_model_loaded(expected_model):
    """Verifica se il modello è stato effettivamente caricato"""
    try:
        response = requests.get(f"{SD_API_BASE}/sdapi/v1/options", timeout=10)
        if response.status_code == 200:
            current_model = response.json().get("sd_model_checkpoint", "")
            return expected_model in current_model
        return False
    except:
        return False

def change_model(model_name):
    """Cambia il modello attivo con timeout esteso e verifica"""
    payload = {"sd_model_checkpoint": model_name}
    try:
        print(f"🔄 Caricamento modello in corso... (può richiedere fino a 2 minuti)")
        response = requests.post(f"{SD_API_BASE}/sdapi/v1/options", json=payload, timeout=120)  # Aumentato a 2 minuti
        if response.status_code == 200:
            print(f"⏳ Attendo stabilizzazione modello...")
            time.sleep(5)  # Tempo per stabilizzazione

            # Verifica che il modello sia effettivamente caricato
            if verify_model_loaded(model_name):
                print(f"✅ Modello verificato e pronto: {model_name}")
                return True
            else:
                print(f"⚠️ Modello cambiato ma verifica fallita per: {model_name}")
                return False
        else:
            print(f"❌ Errore cambio modello: {response.status_code}")
            return False
    except requests.exceptions.Timeout:
        print(f"❌ Timeout caricamento modello (>2min): {model_name}")
        print(f"💡 Questo modello potrebbe essere troppo grande per la GPU disponibile")
        return False
    except Exception as e:
        print(f"❌ Errore cambio modello: {e}")
        return False

def generate_image(model_title):
    """Genera immagine con il modello corrente"""
    payload = {
        "prompt": positive_prompt,
        "negative_prompt": negative_prompt,
        **params
    }

    try:
        response = requests.post(API_ENDPOINT, json=payload, timeout=120)
        if response.status_code == 200:
            data = response.json()
            if "images" in data and len(data["images"]) > 0:
                # Decodifica immagine
                img_data = base64.b64decode(data["images"][0])

                # Salva immagine
                safe_name = "".join(c for c in model_title if c.isalnum() or c in "-_")[:50]
                filename = f"{safe_name}-{params['seed']}.png"
                filepath = os.path.join(output_dir, filename)

                with open(filepath, "wb") as f:
                    f.write(img_data)

                print(f"✅ Salvata: {filename}")
                return True
            else:
                print("❌ Nessuna immagine generata")
                return False
        else:
            print(f"❌ Errore generazione: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Errore: {e}")
        return False

def main():
    print("🤖 Test modelli tramite API REST")
    print("=" * 50)

    # Test connessione
    if not test_api_connection():
        print("❌ API non raggiungibile. Assicurati che WebUI sia avviato con --api")
        return

    # Ottieni modelli
    models = get_available_models()
    if not models:
        print("❌ Nessun modello disponibile")
        return

    print(f"📋 Trovati {len(models)} modelli")
    print()

    success_count = 0
    failed_models = []

    # Testa ogni modello
    for i, (title, model_name) in enumerate(models, 1):
        print(f"\n🔹 [{i}/{len(models)}] Testando: {title}")

        # Cambia modello
        if change_model(model_name):
            # Genera immagine
            if generate_image(title):
                success_count += 1
                print(f"✅ Modello {title} completato con successo")
            else:
                print(f"⚠️ Generazione fallita per: {title}")
                failed_models.append((title, "Generazione fallita"))
        else:
            print(f"⚠️ Cambio modello fallito per: {title}")
            failed_models.append((title, "Cambio modello fallito"))
            print(f"🔄 Continuo con il prossimo modello...")

    # Riepilogo finale
    print(f"\n" + "="*60)
    print(f"✅ Test completato: {success_count}/{len(models)} modelli funzionanti")
    print(f"📁 Immagini salvate in: {output_dir}")

    if failed_models:
        print(f"\n⚠️ Modelli con problemi ({len(failed_models)}):")
        for model, reason in failed_models:
            print(f"  • {model}: {reason}")

        print(f"\n💡 Suggerimenti per i modelli falliti:")
        print(f"  • Alcuni modelli richiedono più VRAM")
        print(f"  • Prova a ridurre batch_size o risoluzione")
        print(f"  • Verifica che i file .safetensors non siano corrotti")

if __name__ == "__main__":
    main()