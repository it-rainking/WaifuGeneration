# =========================================================
# SCRIPT: generazione batch immagini SD + Dropbox (con Rich CLI)
# =========================================================

import sys
import subprocess
import os
import zipfile
import time
import webbrowser
import tkinter as tk
from tkinter import messagebox
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor, as_completed
import base64

# --------------------------
# STEP 1: Verifica/installa dipendenze
# --------------------------
def ensure_dependencies():
    packages = ["requests", "dropbox", "pandas", "rich"]
    for pkg in packages:
        try:
            __import__(pkg)
        except ImportError:
            print(f"⚠️ Pacchetto {pkg} non trovato. Installo...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])

ensure_dependencies()

# --------------------------
# STEP 2: Import librerie esterne
# --------------------------
import requests
import dropbox
import pandas as pd
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, MofNCompleteColumn
from rich.panel import Panel
from rich.columns import Columns
from rich.prompt import Prompt, IntPrompt, FloatPrompt, Confirm
from rich.align import Align
from rich.text import Text
from rich.layout import Layout

console = Console()

# =========================================================
# FUNZIONI RICH CLI
# =========================================================
def rich_print_success(msg):
    console.print(f"✅ [green]{msg}[/green]")

def rich_print_warning(msg):
    console.print(f"⚠️ [yellow]{msg}[/yellow]")

def rich_print_error(msg):
    console.print(f"❌ [red]{msg}[/red]")

def create_parameter_panel(title, content, style="blue"):
    """Crea un pannello stilizzato per i parametri"""
    return Panel(
        content,
        title=f"[bold {style}]{title}[/bold {style}]",
        border_style=style,
        padding=(1, 2)
    )

def show_styled_header():
    """Mostra header stilizzato dell'applicazione"""
    header_text = Text()
    header_text.append("🎨 ", style="bold red")
    header_text.append("SD Batch Generator ", style="bold cyan")
    header_text.append("v2.0", style="bold green")
    
    console.print(Panel(
        Align.center(header_text),
        title="[bold magenta]Stable Diffusion Batch Generator[/bold magenta]",
        subtitle="[italic]Generazione batch avanzata con Dropbox[/italic]",
        style="bright_blue"
    ))
    console.print()

def choose_from_list_rich(options, name, default_idx=0, style="cyan"):
    """Selezione stilizzata da lista con Rich"""
    table = Table(title=f"[bold {style}]🔧 {name} disponibili[/bold {style}]")
    table.add_column("#", justify="center", style="bold white", width=4)
    table.add_column("Opzione", justify="left", style="white")
    table.add_column("Stato", justify="center", width=10)
    
    for idx, val in enumerate(options):
        status = "[bold green]✓ DEFAULT[/bold green]" if idx == default_idx else ""
        table.add_row(str(idx+1), val, status)
    
    console.print(create_parameter_panel(f"Selezione {name}", table, style))
    
    choice = Prompt.ask(
        f"[bold {style}]Seleziona {name}[/bold {style}]",
        default=str(default_idx+1),
        show_default=True
    )
    
    try:
        idx = int(choice) - 1
        if idx < 0 or idx >= len(options):
            raise ValueError()
        selected = options[idx].split(" ")[0]
        console.print(f"[green]✓ Selezionato: {selected}[/green]\n")
        return selected
    except:
        selected = options[default_idx].split(' ')[0]
        rich_print_warning(f"Input non valido, uso default: {selected}")
        return selected

# =========================================================
# VARIABILI DI DEFAULT
# =========================================================

# Associazioni checkpoint -> presets con priorità
CHECKPOINT_PRESETS = {
    "anime": {
        "primary": ["anime_soft", "anime_detailed", "cute"],
        "secondary": ["sketch", "fantasy", "painterly"],
        "avoid": ["photorealistic", "cinematic"]
    },
    "realistic": {
        "primary": ["photorealistic", "cinematic"],
        "secondary": ["dark", "painterly"],
        "avoid": ["anime_soft", "anime_detailed", "cute"]
    },
    "artistic": {
        "primary": ["fantasy", "cyberpunk", "painterly"],
        "secondary": ["cinematic", "dark"],
        "avoid": ["anime_soft", "anime_detailed"]
    },
    "general": {
        "primary": ["photorealistic", "anime_soft", "fantasy", "cinematic"],
        "secondary": ["anime_detailed", "cyberpunk", "painterly", "dark"],
        "avoid": []
    }
}

# Le liste verranno caricate dinamicamente dalle API SD

# Variabili globali per tracciamento
GLOBAL_STATS = {
    "total_prompts": 0,
    "total_images": 0,
    "completed_prompts": 0,
    "completed_images": 0,
    "generated_files": [],
    "dropbox_links": [],
    "start_time": None,
    "errors": []
}
DROPBOX_TOKEN_FILE = "TOKEN_DROPBOX.txt"
DROPBOX_REFRESH_FILE = "dropbox_tokens.txt"
CLIENT_ID = "do7jidmz2zxyy7e"  # App Key Dropbox
CLIENT_SECRET = "3ug53hclqhf4cde"  # App Secret Dropbox
REDIRECT_URI = "https://localhost"  # URI di redirect (può essere fittizio)
CSV_FILE = "prompts.csv"
# OUTPUT_DIR non più necessario - salviamo direttamente su Dropbox
DROPBOX_FOLDER = "/RunPod_SD_Outputs"
SD_API_BASE = "https://5e4580i13jalfk-3000.proxy.runpod.net"

WIDTH = 512
HEIGHT = 512
STEPS = 20
CFG_SCALE = 7.0
UPSCALE = True
UPSCALE_FACTOR = 2
NUM_THREADS = 3  # prompt paralleli
MAX_THREADS_IMAGES = 5  # immagini parallele per prompt

# I schedulers verranno caricati dinamicamente dalle API SD

STYLE_PRESETS = [
    "anime_soft (Anime pastello, colori morbidi, lineart pulita)",
    "anime_detailed (Anime realistico/dettagliato, sfumature accurate)",
    "photorealistic (Realismo fotografico, luci naturali)",
    "cyberpunk (Neon, luci al neon, futuristico, atmosfere scure)",
    "fantasy (Fantasy epico, castelli, foreste, magico)",
    "cute (Stile kawaii, linee morbide, espressività alta)",
    "dark (Atmosfera dark/gotica, contrasto alto)",
    "cinematic (Effetto film, luci drammatiche, profondità)",
    "sketch (Bozzetto/lineart, non colorato)",
    "painterly (Stile pittorico digitale, brush strokes evidenti)"
]

# =========================================================
# FUNZIONI DI AUTORIZZAZIONE DROPBOX
# =========================================================
def first_time_authorization():
    """Esegue l'autorizzazione iniziale per ottenere i token"""
    rich_print_success("🔐 Prima autorizzazione Dropbox necessaria")
    
    # Costruisci URL di autorizzazione
    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "token_access_type": "offline",
        "redirect_uri": REDIRECT_URI
    }
    auth_url = f"https://www.dropbox.com/oauth2/authorize?{urlencode(params)}"
    
    rich_print_success("🔗 Apertura browser per autorizzazione...")
    print(f"URL: {auth_url}")
    webbrowser.open(auth_url)
    
    # Richiedi codice manualmente
    auth_code = input("📥 Inserisci il codice di autorizzazione (dopo il redirect): ").strip()
    
    # Scambia codice per token
    response = requests.post("https://api.dropbox.com/oauth2/token", data={
        "code": auth_code,
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uri": REDIRECT_URI
    })
    
    if response.status_code != 200:
        raise RuntimeError(f"❌ Errore autorizzazione: {response.text}")
    
    data = response.json()
    access_token = data["access_token"]
    refresh_token = data["refresh_token"]
    
    # Salva entrambi i token
    with open(DROPBOX_REFRESH_FILE, "w", encoding="utf-8") as f:
        f.write(f"access_token={access_token}\n")
        f.write(f"refresh_token={refresh_token}\n")
    
    with open(DROPBOX_TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(access_token)
    
    rich_print_success("✅ Autorizzazione completata e token salvati!")
    return access_token

def launch_token_manager():
    """Apre GUI per gestire i token esistenti"""
    def verifica_token():
        token = None
        if os.path.exists(DROPBOX_TOKEN_FILE):
            with open(DROPBOX_TOKEN_FILE, "r", encoding="utf-8") as f:
                token = f.read().strip()
        
        if token and test_token_validity(token):
            log.set("✅ Token valido.")
        else:
            log.set("⚠️ Token non valido o assente. Rigenerazione...")
            try:
                nuovo_token = refresh_dropbox_token()
                log.set("✅ Nuovo token generato.")
            except Exception as e:
                log.set(f"❌ Errore nel rinnovo: {str(e)}")
    
    # Finestra principale
    root = tk.Tk()
    root.title("Gestione Token Dropbox")
    root.geometry("400x200")
    
    # Etichetta di stato
    log = tk.StringVar()
    log.set("Premi il pulsante per verificare il token.")
    
    label = tk.Label(root, textvariable=log, wraplength=380, justify="left")
    label.pack(pady=20)
    
    # Pulsante di verifica
    btn = tk.Button(root, text="Verifica Token", command=verifica_token)
    btn.pack(pady=10)
    
    # Avvio GUI
    root.mainloop()

# =========================================================
# FUNZIONI OPERATIVE
# =========================================================
def test_token_validity(token):
    """Testa se il token Dropbox è ancora valido"""
    try:
        dbx = dropbox.Dropbox(token)
        dbx.users_get_current_account()
        return True
    except:
        return False

def refresh_dropbox_token():
    """Genera un nuovo access token usando il refresh token"""
    if not os.path.exists(DROPBOX_REFRESH_FILE):
        raise FileNotFoundError(f"❌ File {DROPBOX_REFRESH_FILE} non trovato. Esegui prima AutorizzazioneDB.py")
    
    # Leggi il refresh token
    with open(DROPBOX_REFRESH_FILE, "r") as f:
        lines = f.readlines()
        refresh_token = None
        for line in lines:
            if line.startswith("refresh_token="):
                refresh_token = line.split("=", 1)[1].strip()
                break
    
    if not refresh_token:
        raise ValueError("❌ Refresh token non trovato nel file")
    
    # Richiedi nuovo access token
    response = requests.post("https://api.dropbox.com/oauth2/token", data={
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET
    })
    
    if response.status_code != 200:
        raise RuntimeError(f"❌ Errore refresh token: {response.text}")
    
    new_token = response.json()["access_token"]
    
    # Salva il nuovo token in entrambi i file
    with open(DROPBOX_TOKEN_FILE, "w") as f:
        f.write(new_token)
    
    # Aggiorna anche il file dropbox_tokens.txt con il nuovo access token
    with open(DROPBOX_REFRESH_FILE, "w", encoding="utf-8") as f:
        f.write(f"access_token={new_token}\n")
        f.write(f"refresh_token={refresh_token}\n")
    
    rich_print_success("🔄 Token Dropbox rinnovato automaticamente")
    return new_token

def load_dropbox_token():
    """Carica il token Dropbox, rinnovandolo automaticamente se scaduto"""
    # Prima prova a leggere l'access token esistente
    if os.path.exists(DROPBOX_TOKEN_FILE):
        with open(DROPBOX_TOKEN_FILE, "r", encoding="utf-8") as f:
            token = f.read().strip()
        
        if token and test_token_validity(token):
            return token
        else:
            rich_print_warning("⚠️ Token scaduto, rinnovo automaticamente...")
    
    # Se non esiste o non è valido, prova il refresh token
    if os.path.exists(DROPBOX_REFRESH_FILE):
        return refresh_dropbox_token()
    else:
        # Prima volta: esegui autorizzazione completa
        rich_print_warning("⚠️ Nessun token trovato. Esegui autorizzazione iniziale.")
        return first_time_authorization()

def test_dropbox(token):
    dbx = dropbox.Dropbox(token)
    try:
        dbx.users_get_current_account()
        rich_print_success("Token Dropbox valido")
        try:
            dbx.files_get_metadata(DROPBOX_FOLDER)
        except dropbox.exceptions.ApiError:
            dbx.files_create_folder_v2(DROPBOX_FOLDER)
            rich_print_success(f"Cartella {DROPBOX_FOLDER} creata su Dropbox")
        return True
    except Exception as e:
        rich_print_error(f"Errore token Dropbox: {e}")
        return False

def test_sd_api(endpoint):
    """Test base dell'API SD"""
    payload = {"prompt": "test", "steps": 1}
    try:
        r = requests.post(endpoint, json=payload, timeout=10)
        if r.status_code == 200:
            rich_print_success("API SD raggiungibile")
            return True
        else:
            rich_print_error(f"API SD errore: {r.status_code}")
            return False
    except Exception as e:
        rich_print_error(f"Errore connessione SD: {e}")
        return False

def comprehensive_sd_check():
    """Controllo completo di tutti i componenti SD disponibili"""
    console.print("\n[yellow]🔍 Controllo configurazione completa SD...[/yellow]\n")
    
    checks = {
        "models": {"status": False, "count": 0, "data": []},
        "samplers": {"status": False, "count": 0, "data": []},
        "upscalers": {"status": False, "count": 0, "data": []},
        "vaes": {"status": False, "count": 0, "data": []},
        "loras": {"status": False, "count": 0, "data": []}
    }
    
    # Test modelli
    try:
        models = list_models()
        if models:
            checks["models"]["status"] = True
            checks["models"]["count"] = len(models)
            checks["models"]["data"] = models[:5]  # Prime 5 per display
            rich_print_success(f"✓ Modelli: {len(models)} disponibili")
        else:
            rich_print_error("✗ Nessun modello disponibile")
    except Exception as e:
        rich_print_error(f"✗ Errore nel caricamento modelli: {e}")
    
    # Test samplers
    try:
        samplers = list_samplers()
        if samplers:
            checks["samplers"]["status"] = True
            checks["samplers"]["count"] = len(samplers)
            checks["samplers"]["data"] = samplers[:5]
            rich_print_success(f"✓ Samplers: {len(samplers)} disponibili")
        else:
            rich_print_error("✗ Nessun sampler disponibile")
    except Exception as e:
        rich_print_error(f"✗ Errore nel caricamento samplers: {e}")
    
    # Test upscalers
    try:
        upscalers = list_upscalers()
        if upscalers:
            checks["upscalers"]["status"] = True
            checks["upscalers"]["count"] = len(upscalers)
            checks["upscalers"]["data"] = upscalers[:5]
            rich_print_success(f"✓ Upscalers: {len(upscalers)} disponibili")
        else:
            rich_print_error("✗ Nessun upscaler disponibile")
    except Exception as e:
        rich_print_error(f"✗ Errore nel caricamento upscalers: {e}")
    
    # Test VAE
    try:
        vaes = list_vaes()
        if vaes:
            checks["vaes"]["status"] = True
            checks["vaes"]["count"] = len(vaes)
            checks["vaes"]["data"] = vaes[:5]
            rich_print_success(f"✓ VAE: {len(vaes)} disponibili")
        else:
            rich_print_warning("⚠️ Nessun VAE personalizzato (utilizzerà auto)")
            checks["vaes"]["status"] = True  # Auto è sempre disponibile
    except Exception as e:
        rich_print_error(f"✗ Errore nel caricamento VAE: {e}")
    
    # Test LoRA
    try:
        loras = list_loras()
        if loras:
            checks["loras"]["status"] = True
            checks["loras"]["count"] = len(loras)
            checks["loras"]["data"] = loras[:5]
            rich_print_success(f"✓ LoRA: {len(loras)} disponibili")
        else:
            rich_print_warning("⚠️ Nessun LoRA disponibile (utilizzerà none)")
            checks["loras"]["status"] = True  # None è sempre disponibile
    except Exception as e:
        rich_print_error(f"✗ Errore nel caricamento LoRA: {e}")
    
    # Riepilogo
    successful_checks = sum(1 for check in checks.values() if check["status"])
    total_checks = len(checks)
    
    console.print()
    if successful_checks == total_checks:
        rich_print_success(f"🎉 Tutti i controlli passati ({successful_checks}/{total_checks})")
        return True, checks
    elif successful_checks >= 2:  # Almeno modelli e samplers
        rich_print_warning(f"⚠️ Controlli parziali ({successful_checks}/{total_checks}) - Continuo con le opzioni disponibili")
        return True, checks
    else:
        rich_print_error(f"❌ Troppi controlli falliti ({successful_checks}/{total_checks}) - Non posso continuare")
        return False, checks

def list_models():
    """Ottiene la lista dei modelli dal server SD"""
    endpoint = f"{SD_API_BASE}/sdapi/v1/sd-models"
    try:
        r = requests.get(endpoint, timeout=10)
        r.raise_for_status()
        models = r.json()
        return [m['model_name'] for m in models]
    except Exception as e:
        rich_print_error(f"Errore nel recupero modelli: {e}")
        return []

def list_samplers():
    """Ottiene la lista dei samplers dal server SD"""
    endpoint = f"{SD_API_BASE}/sdapi/v1/samplers"
    try:
        r = requests.get(endpoint, timeout=10)
        r.raise_for_status()
        samplers = r.json()
        return [s['name'] for s in samplers]
    except Exception as e:
        rich_print_error(f"Errore nel recupero samplers: {e}")
        return ["Euler", "Euler a", "DDIM", "DPM++ 2M"]  # Fallback

def list_upscalers():
    """Ottiene la lista degli upscalers dal server SD"""
    endpoint = f"{SD_API_BASE}/sdapi/v1/upscalers"
    try:
        r = requests.get(endpoint, timeout=10)
        r.raise_for_status()
        upscalers = r.json()
        return ["None"] + [u['name'] for u in upscalers if u['name'] != "None"]
    except Exception as e:
        rich_print_error(f"Errore nel recupero upscalers: {e}")
        return ["None", "R-ESRGAN 4x+", "R-ESRGAN 4x+ Anime6B", "LDSR"]  # Fallback

def list_vaes():
    """Ottiene la lista dei VAE dal server SD"""
    endpoint = f"{SD_API_BASE}/sdapi/v1/sd-vae"
    try:
        r = requests.get(endpoint, timeout=10)
        r.raise_for_status()
        vaes = r.json()
        return ["auto"] + [v['model_name'] for v in vaes if v['model_name'] != "auto"]
    except Exception as e:
        rich_print_error(f"Errore nel recupero VAE: {e}")
        return ["auto", "vae-ft-mse-840000-ema-pruned.ckpt", "animevae.pt"]  # Fallback

def list_loras():
    """Ottiene la lista dei LoRA dal server SD"""
    endpoint = f"{SD_API_BASE}/sdapi/v1/loras"
    try:
        r = requests.get(endpoint, timeout=10)
        r.raise_for_status()
        loras = r.json()
        return ["none"] + [l['name'] for l in loras]
    except Exception as e:
        rich_print_error(f"Errore nel recupero LoRA: {e}")
        return ["none", "add_detail", "perfecteyes", "epi_noiseoffset2"]  # Fallback

def load_model_config():
    """Carica la configurazione dei modelli dal file JSON"""
    import json
    try:
        with open("model_config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        rich_print_warning("File model_config.json non trovato, uso configurazione default")
        return {}
    except json.JSONDecodeError as e:
        rich_print_error(f"Errore nel parsing del file JSON: {e}")
        return {}

def get_param_from_config(config_data, param, default_value):
    """Ritorna parametro dal JSON o default se mancante"""
    if config_data and "params" in config_data:
        return config_data["params"].get(param, default_value)
    return default_value

def match_model_to_config(model_name, config):
    """Trova la configurazione corrispondente per il modello selezionato"""
    model_lower = model_name.lower()
    
    for config_name, config_data in config.items():
        # Controllo nome diretto
        if config_name.lower() in model_lower:
            return config_name, config_data
        
        # Controllo alias
        if "model_aliases" in config_data:
            for alias in config_data["model_aliases"]:
                if alias.lower() in model_lower:
                    return config_name, config_data
    
    # Se non trova corrispondenza, usa la configurazione generica se disponibile
    if "Generic" in config:
        return "Generic", config["Generic"]
    
    return None, {}

def create_preset_options_from_config(config_data):
    """Crea lista di opzioni preset basata sulla configurazione JSON"""
    if not config_data or "presets" not in config_data:
        return []
    
    preset_options = []
    for preset in config_data["presets"]:
        preset_id = preset["id"]
        preset_desc = preset.get("desc", "")
        preset_options.append(f"{preset_id} ({preset_desc})")
    
    return preset_options

def get_default_preset_index(config_data, preset_options):
    """Ottiene l'indice del preset di default dalla configurazione"""
    if not config_data or "default_preset" not in config_data:
        return 0
    
    default_preset = config_data["default_preset"]
    for idx, option in enumerate(preset_options):
        if option.startswith(default_preset):
            return idx
    
    return 0

def get_recommended_vae(config_data):
    """Ottiene il VAE raccomandato dalla configurazione"""
    if config_data and "vae" in config_data and config_data["vae"]:
        return config_data["vae"]
    return "auto"

def get_recommended_upscaler(config_data):
    """Ottiene l'upscaler raccomandato dalla configurazione"""
    if config_data and "default_upscaler" in config_data:
        return config_data["default_upscaler"]
    return "none"

def create_enhanced_vae_options(recommended_vae, vae_options):
    """Crea lista VAE con raccomandazione evidenziata"""
    enhanced_options = []
    for vae in vae_options:
        if recommended_vae != "auto" and recommended_vae in vae:
            enhanced_options.append(f"{vae} [RACCOMANDATO]")
        else:
            enhanced_options.append(vae)
    
    return enhanced_options

def create_enhanced_upscaler_options(recommended_upscaler, upscaler_options):
    """Crea lista upscaler con raccomandazione evidenziata"""
    enhanced_options = []
    for upscaler in upscaler_options:
        if recommended_upscaler != "none" and recommended_upscaler in upscaler:
            enhanced_options.append(f"{upscaler} [RACCOMANDATO]")
        else:
            enhanced_options.append(upscaler)
    
    return enhanced_options

def categorize_model(model_name):
    """Categorizza il modello per associarlo ai preset corretti con maggiore precisione"""
    model_lower = model_name.lower()
    
    # Keywords più specifici per anime
    anime_keywords = ['anime', 'waifu', 'nai', 'anything', 'aom', 'anythingv', 'counterfeit', 
                     'orangemix', 'pastel', 'meinamix', 'chilloutmix']
    
    # Keywords per modelli realistici
    realistic_keywords = ['realistic', 'photo', 'portrait', 'real', 'chillout', 'deliberate', 
                         'dreamshaper', 'revanimated', 'majicmix', 'epicrealism']
    
    # Keywords per modelli artistici
    artistic_keywords = ['artistic', 'paint', 'art', 'fantasy', 'dreamlike', 'midjourney',
                        'stable', 'openjourney', 'analog', 'vintedois']
    
    # Controllo con punteggio di confidenza
    anime_score = sum(1 for kw in anime_keywords if kw in model_lower)
    realistic_score = sum(1 for kw in realistic_keywords if kw in model_lower) 
    artistic_score = sum(1 for kw in artistic_keywords if kw in model_lower)
    
    # Determina categoria con maggiore punteggio
    if anime_score > realistic_score and anime_score > artistic_score:
        return 'anime'
    elif realistic_score > anime_score and realistic_score > artistic_score:
        return 'realistic'
    elif artistic_score > 0:
        return 'artistic'
    else:
        return 'general'

def get_filtered_presets(model_category):
    """Filtra e ordina i preset in base alla categoria del modello"""
    if model_category not in CHECKPOINT_PRESETS:
        return STYLE_PRESETS  # Fallback a tutti i preset
    
    category_data = CHECKPOINT_PRESETS[model_category]
    
    # Costruisci lista ordinata: prima i primary, poi i secondary
    filtered_presets = []
    all_preset_names = [preset.split(' ')[0] for preset in STYLE_PRESETS]
    
    # Aggiungi preset primary
    for preset_name in category_data["primary"]:
        matching_presets = [p for p in STYLE_PRESETS if p.startswith(preset_name)]
        filtered_presets.extend(matching_presets)
    
    # Aggiungi preset secondary
    for preset_name in category_data["secondary"]:
        matching_presets = [p for p in STYLE_PRESETS if p.startswith(preset_name)]
        # Evita duplicati
        for preset in matching_presets:
            if preset not in filtered_presets:
                filtered_presets.append(preset)
    
    # Aggiungi i rimanenti (non in avoid)
    avoid_names = category_data["avoid"]
    for preset in STYLE_PRESETS:
        preset_name = preset.split(' ')[0]
        if preset not in filtered_presets and preset_name not in avoid_names:
            filtered_presets.append(preset)
    
    return filtered_presets if filtered_presets else STYLE_PRESETS

def choose_model():
    """Selezione modello con configurazione JSON e categorizzazione automatica"""
    models = list_models()
    model_config = load_model_config()
    
    # Crea tabella con informazioni di configurazione
    table = Table(title="[bold cyan]🤖 Modelli AI disponibili[/bold cyan]")
    table.add_column("#", justify="center", style="bold white", width=4)
    table.add_column("Nome modello", justify="left", style="white")
    table.add_column("Config", justify="center", width=12)
    table.add_column("Preset disponibili", justify="left", width=30)
    
    model_configs = {}  # Salva le configurazioni per ogni modello
    
    for idx, model in enumerate(models):
        config_name, config_data = match_model_to_config(model, model_config)
        model_configs[model] = (config_name, config_data)
        
        # Informazioni sulla configurazione
        if config_name:
            config_display = f"[green]✓ {config_name}[/green]"
            # Ottieni preset dalla configurazione JSON
            preset_options = create_preset_options_from_config(config_data)
            if preset_options:
                suggested_display = ", ".join([p.split(" ")[0] for p in preset_options[:3]])  # Top 3
            else:
                # Fallback alla categorizzazione automatica
                category = categorize_model(model)
                if category in CHECKPOINT_PRESETS:
                    primary_presets = CHECKPOINT_PRESETS[category]["primary"][:3]
                    suggested_display = ", ".join(primary_presets)
                else:
                    suggested_display = "Preset generici"
        else:
            config_display = "[dim]Nessuna config[/dim]"
            # Usa categorizzazione automatica come fallback
            category = categorize_model(model)
            if category in CHECKPOINT_PRESETS:
                primary_presets = CHECKPOINT_PRESETS[category]["primary"][:3]
                suggested_display = ", ".join(primary_presets)
            else:
                suggested_display = "Tutti i preset disponibili"
            
        table.add_row(
            str(idx+1),
            model[:45] + ("..." if len(model) > 45 else ""),
            config_display,
            f"[dim green]{suggested_display}[/dim green]"
        )
    
    console.print(create_parameter_panel("Selezione Modello AI", table, "cyan"))
    
    # Info aggiuntiva sul sistema di configurazione
    console.print(Panel(
        "[bold cyan]ℹ️  Sistema di configurazione:[/bold cyan]\n"
        "• [green]✓ Con config[/green]: Raccomandazioni VAE/Upscaler personalizzate\n"  
        "• [dim]Nessuna config[/dim]: Usa categorizzazione automatica\n"
        "• [yellow]JSON[/yellow]: Carica model_config.json per raccomandazioni avanzate\n\n"
        "[dim]Le raccomandazioni vengono applicate automaticamente durante la selezione[/dim]",
        style="blue",
        title="[blue]Guida alla Configurazione[/blue]"
    ))
    
    choice = Prompt.ask(
        "[bold cyan]Seleziona modello[/bold cyan]",
        default="1",
        show_default=True
    )
    
    try:
        model_idx = int(choice) - 1
        if model_idx < 0 or model_idx >= len(models):
            raise ValueError()
        selected_model = models[model_idx]
        config_name, config_data = model_configs[selected_model]
        category = categorize_model(selected_model)
        
        # Mostra riepilogo selezione
        console.print()
        console.print(f"[green]✓ Modello selezionato:[/green] [white]{selected_model}[/white]")
        if config_name:
            console.print(f"[green]✓ Configurazione:[/green] [white]{config_name}[/white]")
            console.print(f"[green]✓ VAE raccomandato:[/green] [yellow]{get_recommended_vae(config_data)}[/yellow]")
            console.print(f"[green]✓ Upscaler raccomandato:[/green] [red]{get_recommended_upscaler(config_data)}[/red]")
        else:
            console.print(f"[green]✓ Categoria rilevata:[/green] [white]{category}[/white]")  
            console.print(f"[green]✓ Preset ottimizzati:[/green] [dim]{len(get_filtered_presets(category))} disponibili[/dim]")
        console.print()
        
        return selected_model, category, config_data
    except:
        rich_print_warning("Input non valido, uso il primo modello")
        first_model = models[0]
        _, first_config = match_model_to_config(first_model, model_config)
        return first_model, categorize_model(first_model), first_config

def get_advanced_parameters():
    """Interfaccia avanzata per la selezione dei parametri"""
    console.print()
    
    # Parametri immagine
    img_params = Table(title="🖼️ Parametri Immagine")
    img_params.add_column("Parametro", style="cyan")
    img_params.add_column("Valore Attuale", style="yellow")
    img_params.add_column("Descrizione", style="dim")
    
    img_params.add_row("Width", str(WIDTH), "Larghezza in pixel")
    img_params.add_row("Height", str(HEIGHT), "Altezza in pixel")
    img_params.add_row("Steps", str(STEPS), "Passi di diffusion")
    img_params.add_row("CFG Scale", str(CFG_SCALE), "Aderenza al prompt")
    
    console.print(create_parameter_panel("Impostazioni Immagine", img_params, "blue"))
    
    # Input parametri con validazione
    width = IntPrompt.ask("[blue]Larghezza[/blue]", default=WIDTH)
    height = IntPrompt.ask("[blue]Altezza[/blue]", default=HEIGHT) 
    steps = IntPrompt.ask("[blue]Steps (1-150)[/blue]", default=STEPS)
    cfg_scale = FloatPrompt.ask("[blue]CFG Scale (1.0-30.0)[/blue]", default=CFG_SCALE)
    
    # Parametri parallelismo
    console.print()
    parallel_params = Table(title="⚡ Parametri Parallelismo")
    parallel_params.add_column("Parametro", style="green")
    parallel_params.add_column("Valore Attuale", style="yellow") 
    parallel_params.add_column("Descrizione", style="dim")
    
    parallel_params.add_row("Prompt Paralleli", str(NUM_THREADS), "Prompt processati insieme")
    parallel_params.add_row("Immagini Parallele", str(MAX_THREADS_IMAGES), "Immagini per prompt")
    
    console.print(create_parameter_panel("Controllo Performance", parallel_params, "green"))
    
    num_threads = IntPrompt.ask("[green]Prompt paralleli (1-10)[/green]", default=NUM_THREADS)
    max_threads_images = IntPrompt.ask("[green]Immagini parallele (1-10)[/green]", default=MAX_THREADS_IMAGES)
    
    return {
        'width': width,
        'height': height, 
        'steps': steps,
        'cfg_scale': cfg_scale,
        'num_threads': num_threads,
        'max_threads_images': max_threads_images
    }

def choose_lora():
    """Selezione LoRA dalle API SD"""
    console.print("[yellow]📡 Caricamento LoRA disponibili...[/yellow]")
    loras = list_loras()
    
    if not loras:
        rich_print_warning("Nessun LoRA disponibile, uso 'none'")
        return "none"
    
    # Aggiungi descrizioni per LoRA conosciuti
    lora_descriptions = {
        "none": "none (Nessun LoRA)",
        "add_detail": "add_detail (Aggiunge dettagli fini)",
        "perfecteyes": "perfecteyes (Migliora occhi)",
        "epi_noiseoffset2": "epi_noiseoffset2 (Riduce noise)",
        "more_details": "more_details (Dettagli extra)"
    }
    
    lora_options = []
    for lora in loras:
        if lora in lora_descriptions:
            lora_options.append(lora_descriptions[lora])
        else:
            lora_options.append(f"{lora} (LoRA personalizzato)")
    
    selected = choose_from_list_rich(lora_options, "LoRA", default_idx=0, style="magenta")
    # Estrai solo il nome del LoRA (prima della descrizione)
    return selected.split(" ")[0]

def choose_vae():
    """Selezione VAE dalle API SD"""
    console.print("[yellow]📡 Caricamento VAE disponibili...[/yellow]")
    vaes = list_vaes()
    
    if not vaes:
        rich_print_warning("Nessun VAE disponibile, uso 'auto'")
        return "auto"
    
    # Aggiungi descrizioni per VAE conosciuti
    vae_descriptions = {
        "auto": "auto (Automatico)",
        "vae-ft-mse-840000-ema-pruned.ckpt": "vae-ft-mse-840000-ema-pruned.ckpt (Standard)",
        "animevae.pt": "animevae.pt (Ottimizzato anime)",
        "orangemix.vae.pt": "orangemix.vae.pt (OrangeMix)",
        "kl-f8-anime2.ckpt": "kl-f8-anime2.ckpt (Anime v2)"
    }
    
    vae_options = []
    for vae in vaes:
        if vae in vae_descriptions:
            vae_options.append(vae_descriptions[vae])
        else:
            vae_options.append(f"{vae} (VAE personalizzato)")
    
    selected = choose_from_list_rich(vae_options, "VAE", default_idx=0, style="yellow")
    # Estrai solo il nome del VAE (prima della descrizione)
    return selected.split(" ")[0]

def choose_vae_with_recommendation(config_data):
    """Selezione VAE con raccomandazione dalla configurazione JSON"""
    console.print("[yellow]📡 Caricamento VAE disponibili...[/yellow]")
    vae_options = list_vaes()
    
    if not vae_options:
        rich_print_warning("Nessun VAE disponibile, uso default")
        return "auto"
    
    recommended_vae = get_recommended_vae(config_data)
    enhanced_vae_options = create_enhanced_vae_options(recommended_vae, vae_options)
    
    # Trova l'indice del VAE raccomandato
    default_idx = 0
    if recommended_vae != "auto":
        for idx, option in enumerate(enhanced_vae_options):
            if "RACCOMANDATO" in option:
                default_idx = idx
                break
    
    console.print(Panel(
        f"[bold yellow]💡 VAE raccomandato per questo modello:[/bold yellow] [green]{recommended_vae}[/green]",
        style="yellow"
    ))
    
    selected = choose_from_list_rich(enhanced_vae_options, "VAE", default_idx=default_idx, style="yellow")
    # Rimuovi il tag [RACCOMANDATO] se presente e estrai il nome
    return selected.replace(" [RACCOMANDATO]", "").split(" ")[0]

def choose_upscaler():
    """Selezione Upscaler dalle API SD"""
    console.print("[yellow]📡 Caricamento upscaler disponibili...[/yellow]")
    upscalers = list_upscalers()
    
    if not upscalers:
        rich_print_warning("Nessun upscaler disponibile, uso 'None'")
        return "None", 1.0
    
    # Aggiungi descrizioni per upscaler conosciuti
    upscaler_descriptions = {
        "None": "None (Nessun upscaling)",
        "R-ESRGAN 4x+": "R-ESRGAN 4x+ (Generale)",
        "R-ESRGAN 4x+ Anime6B": "R-ESRGAN 4x+ Anime6B (Anime)",
        "LDSR": "LDSR (Slow ma alta qualità)",
        "ScuNET GAN": "ScuNET GAN (Foto realistiche)",
        "ESRGAN_4x": "ESRGAN_4x (Standard)",
        "SwinIR 4x": "SwinIR 4x (Transformer-based)"
    }
    
    upscaler_options = []
    for upscaler in upscalers:
        if upscaler in upscaler_descriptions:
            upscaler_options.append(upscaler_descriptions[upscaler])
        else:
            upscaler_options.append(f"{upscaler} (Upscaler personalizzato)")
    
    upscaler = choose_from_list_rich(upscaler_options, "Upscaler", default_idx=0, style="red")
    
    # Estrai il nome senza descrizione
    upscaler_name = upscaler.split(" ")[0]
    
    if upscaler_name.lower() != "none":
        upscale_factor = FloatPrompt.ask(
            "[red]Fattore di upscaling (1.5-4.0)[/red]", 
            default=2.0
        )
        return upscaler_name, upscale_factor
    return upscaler_name, 1.0

def choose_upscaler_with_recommendation(config_data):
    """Selezione Upscaler con raccomandazione dalla configurazione JSON"""
    console.print("[yellow]📡 Caricamento upscaler disponibili...[/yellow]")
    upscaler_options = list_upscalers()
    
    if not upscaler_options:
        rich_print_warning("Nessun upscaler disponibile, uso 'None'")
        return "None", 1.0
    
    recommended_upscaler = get_recommended_upscaler(config_data)
    enhanced_upscaler_options = create_enhanced_upscaler_options(recommended_upscaler, upscaler_options)
    
    # Trova l'indice dell'upscaler raccomandato
    default_idx = 0
    if recommended_upscaler != "none":
        for idx, option in enumerate(enhanced_upscaler_options):
            if "RACCOMANDATO" in option:
                default_idx = idx
                break
    
    console.print(Panel(
        f"[bold red]💡 Upscaler raccomandato per questo modello:[/bold red] [green]{recommended_upscaler}[/green]",
        style="red"
    ))
    
    upscaler = choose_from_list_rich(enhanced_upscaler_options, "Upscaler", default_idx=default_idx, style="red")
    
    # Rimuovi il tag [RACCOMANDATO] se presente
    upscaler = upscaler.replace(" [RACCOMANDATO]", "")
    upscaler_name = upscaler.split(" ")[0]
    
    if upscaler_name.lower() != "none":
        upscale_factor = FloatPrompt.ask(
            "[red]Fattore di upscaling (1.5-4.0)[/red]", 
            default=2.0
        )
        return upscaler_name, upscale_factor
    return upscaler_name, 1.0

def choose_scheduler():
    """Selezione scheduler dalle API SD"""
    console.print("[yellow]📡 Caricamento samplers disponibili...[/yellow]")
    samplers = list_samplers()
    
    if not samplers:
        rich_print_warning("Nessun sampler disponibile, uso 'Euler'")
        return "Euler"
    
    # Aggiungi descrizioni per samplers conosciuti
    sampler_descriptions = {
        "Euler": "Euler (Standard, bilanciato, dettagli moderati)",
        "Euler a": "Euler a (Variante ancestral di Euler, più cinematica)",
        "DDIM": "DDIM (Rapido, controllabile, leggermente morbido)",
        "LMS": "LMS (Dettaglio più morbido, meno artefatti)",
        "Heun": "Heun (Variante numerica simile a Euler, contrasto medio)",
        "DPM2": "DPM2 (Alta fedeltà, buono per dettagli fini)",
        "DPM2 a": "DPM2 a (Variante ancestral di DPM2, colori più saturi)",
        "DPM++ 2S a": "DPM++ 2S a (Versione avanzata, step stabili)",
        "DPM++ 2M": "DPM++ 2M (Variante multistep, dettagli equilibrati)",
        "DPM++ SDE": "DPM++ SDE (Stile cinematografico, sfumature morbide)",
        "UniPC": "UniPC (Nuovo sampler, resa stabile e rapida)"
    }
    
    sampler_options = []
    for sampler in samplers:
        if sampler in sampler_descriptions:
            sampler_options.append(sampler_descriptions[sampler])
        else:
            sampler_options.append(f"{sampler} (Sampler personalizzato)")
    
    selected = choose_from_list_rich(sampler_options, "Scheduler", default_idx=0, style="cyan")
    # Estrai solo il nome del sampler (prima della descrizione)
    return selected.split(" ")[0]

def generate_image(prompt, sd_endpoint, scheduler, lora=None, vae=None, upscaler=None, **params):
    """Generazione immagine con parametri avanzati"""
    payload = {
        "prompt": prompt,
        "steps": params.get('steps', STEPS),
        "cfg_scale": params.get('cfg_scale', CFG_SCALE),
        "width": params.get('width', WIDTH),
        "height": params.get('height', HEIGHT),
        "sampler_name": scheduler
    }
    
    # Aggiungi parametri avanzati se specificati
    if vae and vae != "auto":
        payload["sd_vae"] = vae
    if upscaler and upscaler.lower() != "none":
        payload["hr_upscaler"] = upscaler
        payload["enable_hr"] = True
        payload["hr_scale"] = params.get('upscale_factor', 2.0)
    
    # Note: LoRA handling would need to be done differently in SD WebUI
    # Usually LoRA is added to the prompt like: "<lora:name:weight>"
    if lora and lora != "none":
        # Add LoRA to prompt instead of separate parameter
        payload["prompt"] = f"{prompt} <lora:{lora}:1.0>"
    
    try:
        # Debug: stampa il payload che viene inviato
        console.print(f"[yellow]🔍 DEBUG - Payload inviato:[/yellow]")
        console.print(payload)
        
        r = requests.post(sd_endpoint, json=payload, timeout=60)
        
        # Debug: stampa status code e risposta
        console.print(f"[yellow]🔍 DEBUG - Status code: {r.status_code}[/yellow]")
        if r.status_code != 200:
            console.print(f"[red]🔍 DEBUG - Errore risposta: {r.text}[/red]")
        
        r.raise_for_status()
        data = r.json()
        if "images" not in data:
            raise RuntimeError("Nessuna immagine generata")
        return base64.b64decode(data["images"][0])
    except Exception as e:
        error_msg = f"Errore generazione: {str(e)}"
        if hasattr(e, 'response') and e.response:
            error_msg += f" - Response: {e.response.text}"
        GLOBAL_STATS["errors"].append(error_msg)
        console.print(f"[red]❌ {error_msg}[/red]")
        raise

def save_directly_to_dropbox(images, prompt, seed, token):
    """Salva immagini direttamente su Dropbox come ZIP"""
    import io
    
    # Nome sicuro per file e cartelle
    safe_prompt = "".join(c for c in prompt if c.isalnum() or c in " -_").rstrip()[:50]
    safe_prompt = safe_prompt.replace(" ", "_")
    
    if not images or all(img is None for img in images):
        raise RuntimeError("Nessuna immagine da salvare")
    
    # Crea ZIP in memoria
    zip_buffer = io.BytesIO()
    timestamp = int(time.time())
    
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
        for i, img_bytes in enumerate(images):
            if img_bytes:  # Controlla che l'immagine non sia None
                filename = f"{safe_prompt}_{i+1:02d}.png"
                zipf.writestr(filename, img_bytes)
    
    zip_buffer.seek(0)
    zip_data = zip_buffer.getvalue()
    
    # Upload direttamente su Dropbox
    dbx = dropbox.Dropbox(token)
    zip_filename = f"{safe_prompt}_[SEED_{seed}]_[{timestamp}].zip"
    dropbox_path = f"{DROPBOX_FOLDER}/{zip_filename}"
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[blue]☁️ Caricamento Dropbox"),
            BarColumn(),
            "[progress.percentage]{task.percentage:>3.1f}%",
            console=console,
            transient=True
        ) as upload_progress:
            task = upload_progress.add_task("Upload...", total=len(zip_data))
            
            # Upload del ZIP
            dbx.files_upload(zip_data, dropbox_path, autorename=True)
            upload_progress.update(task, advance=len(zip_data))
            
        console.print(f"[green]✅ File caricato: {dropbox_path}[/green]")
        return dropbox_path
        
    except Exception as e:
        console.print(f"[red]❌ Errore upload Dropbox: {e}[/red]")
        raise

def upload_dropbox(zip_path, token):
    """Upload file su Dropbox con progress e gestione errori"""
    dbx = dropbox.Dropbox(token)
    
    try:
        with open(zip_path, "rb") as f:
            target = f"{DROPBOX_FOLDER}/{os.path.basename(zip_path)}"
            file_size = os.path.getsize(zip_path)
            
            if file_size > 150 * 1024 * 1024:  # File > 150MB
                # Upload in chunk per file grandi
                chunk_size = 4 * 1024 * 1024  # 4MB chunks
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[blue]☁️ Upload Dropbox"),
                    BarColumn(),
                    "[progress.percentage]{task.percentage:>3.1f}%",
                    console=console,
                    transient=True
                ) as upload_progress:
                    task = upload_progress.add_task("Upload...", total=file_size)
                    
                    # Inizio sessione upload
                    session_start = dbx.files_upload_session_start(f.read(chunk_size))
                    cursor = dropbox.files.UploadSessionCursor(
                        session_start.session_id, chunk_size
                    )
                    upload_progress.update(task, advance=chunk_size)
                    
                    # Upload chunks rimanenti
                    while f.tell() < file_size:
                        remaining = file_size - f.tell()
                        chunk_size_actual = min(chunk_size, remaining)
                        
                        if remaining <= chunk_size:
                            # Ultimo chunk
                            commit = dropbox.files.CommitInfo(target)
                            dbx.files_upload_session_finish(
                                f.read(chunk_size_actual), cursor, commit
                            )
                        else:
                            dbx.files_upload_session_append_v2(
                                f.read(chunk_size_actual), cursor
                            )
                            cursor.offset += chunk_size_actual
                        
                        upload_progress.update(task, advance=chunk_size_actual)
            else:
                # Upload semplice per file piccoli
                dbx.files_upload(
                    f.read(), target, 
                    mode=dropbox.files.WriteMode("overwrite")
                )
                
        console.print(f"[green]☁️ Caricato su Dropbox: {target}[/green]")
        return target
        
    except Exception as e:
        error_msg = f"Errore upload Dropbox: {str(e)}"
        GLOBAL_STATS["errors"].append(error_msg)
        raise RuntimeError(error_msg)

def generate_final_summary():
    """Genera riepilogo finale completo delle operazioni"""
    console.print("\n" + "="*80)
    
    # Header del riepilogo
    summary_header = Text()
    summary_header.append("📊 ", style="bold blue")
    summary_header.append("RIEPILOGO FINALE", style="bold cyan")
    summary_header.append(" 🏆", style="bold yellow")
    
    console.print(Panel(
        Align.center(summary_header),
        style="bright_blue",
        padding=(1, 2)
    ))
    
    # Statistiche principali
    stats_table = Table(title="📊 Statistiche Generazione")
    stats_table.add_column("Metrica", style="cyan", width=25)
    stats_table.add_column("Valore", style="yellow", width=15)
    stats_table.add_column("Stato", style="green", width=15)
    
    # Calcola tempo totale
    if GLOBAL_STATS["start_time"]:
        total_time = time.time() - GLOBAL_STATS["start_time"]
        time_str = f"{total_time:.1f}s"
        if total_time > 60:
            time_str = f"{total_time/60:.1f}m"
    else:
        time_str = "N/A"
    
    stats_table.add_row("Prompt processati", str(GLOBAL_STATS["completed_prompts"]), "✓ Completato")
    stats_table.add_row("Immagini generate", str(GLOBAL_STATS["completed_images"]), "✓ Completato")
    stats_table.add_row("File ZIP creati", str(len(GLOBAL_STATS["generated_files"])), "✓ Completato")
    stats_table.add_row("Upload Dropbox", str(len(GLOBAL_STATS["dropbox_links"])), "✓ Completato")
    stats_table.add_row("Tempo totale", time_str, "✓ Completato")
    stats_table.add_row("Errori", str(len(GLOBAL_STATS["errors"])), "⚠️" if GLOBAL_STATS["errors"] else "✓")
    
    console.print(create_parameter_panel("Statistiche", stats_table, "blue"))
    
    # File generati
    if GLOBAL_STATS["generated_files"]:
        files_table = Table(title="🗄️ File Generati")
        files_table.add_column("#", width=4, style="dim")
        files_table.add_column("Nome File", style="white")
        files_table.add_column("Dimensione", width=12, style="yellow")
        
        for i, file_path in enumerate(GLOBAL_STATS["generated_files"], 1):
            if os.path.exists(file_path):
                size = os.path.getsize(file_path)
                size_str = f"{size/1024/1024:.1f} MB" if size > 1024*1024 else f"{size/1024:.1f} KB"
                files_table.add_row(str(i), os.path.basename(file_path), size_str)
        
        console.print(create_parameter_panel("File Locali", files_table, "green"))
    
    # Link Dropbox
    if GLOBAL_STATS["dropbox_links"]:
        dropbox_table = Table(title="☁️ Link Dropbox")
        dropbox_table.add_column("#", width=4, style="dim")
        dropbox_table.add_column("Path Dropbox", style="blue")
        
        for i, link in enumerate(GLOBAL_STATS["dropbox_links"], 1):
            dropbox_table.add_row(str(i), link)
        
        console.print(create_parameter_panel("File su Dropbox", dropbox_table, "cyan"))
        
        # Suggerimenti per accesso
        console.print(Panel(
            "[bold cyan]💡 Suggerimenti:[/bold cyan]\n"
            "• Accedi ai file tramite dropbox.com o app mobile\n"
            "• I file sono nella cartella: /RunPod_SD_Outputs/\n"
            "• Puoi condividere i link direttamente da Dropbox",
            title="[blue]Accesso ai File[/blue]",
            style="blue"
        ))
    
    # Errori (se presenti)
    if GLOBAL_STATS["errors"]:
        error_table = Table(title="⚠️ Errori Riscontrati")
        error_table.add_column("#", width=4, style="dim")
        error_table.add_column("Descrizione Errore", style="red")
        
        for i, error in enumerate(GLOBAL_STATS["errors"][:10], 1):  # Max 10 errori
            error_table.add_row(str(i), error[:80] + "..." if len(error) > 80 else error)
        
        if len(GLOBAL_STATS["errors"]) > 10:
            error_table.add_row("...", f"e altri {len(GLOBAL_STATS['errors']) - 10} errori")
        
        console.print(create_parameter_panel("Log Errori", error_table, "red"))
    
    # Footer
    console.print()
    console.print(Panel(
        "[bold green]✓ Generazione batch completata![/bold green]\n"
        "[dim]Tutti i file sono stati salvati localmente e caricati su Dropbox.[/dim]",
        style="green"
    ))
    console.print("="*80 + "\n")

def create_global_progress():
    """Crea la barra di progresso globale"""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        "[progress.percentage]{task.percentage:>3.1f}%",
        "•",
        MofNCompleteColumn(),
        "•", 
        TimeElapsedColumn(),
        console=console,
        transient=False
    )

def process_prompt(prompt, num_images, sd_endpoint, token, scheduler, 
                  lora=None, vae=None, upscaler=None, global_progress=None, main_task=None, **params):
    """Processa un singolo prompt con progress tracking avanzato"""
    
    GLOBAL_STATS["completed_prompts"] += 1
    prompt_short = prompt[:50] + "..." if len(prompt) > 50 else prompt
    
    console.print(f"\n[cyan]⚙️ Processando prompt {GLOBAL_STATS['completed_prompts']}/{GLOBAL_STATS['total_prompts']}:[/cyan]")
    console.print(f"[dim]{prompt_short}[/dim]")
    
    images = [None] * num_images
    errors = []
    
    # Progress per questo specifico prompt
    with Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(bar_width=30),
        "[progress.percentage]{task.percentage:>3.1f}%",
        "•",
        MofNCompleteColumn(),
        console=console,
        transient=True
    ) as prompt_progress:
        
        task = prompt_progress.add_task(
            f"🎨 Generando {num_images} immagini", 
            total=num_images
        )
        
        def generate_and_store(idx):
            try:
                img_bytes = generate_image(
                    prompt, sd_endpoint, scheduler, 
                    lora, vae, upscaler, **params
                )
                images[idx] = img_bytes
                GLOBAL_STATS["completed_images"] += 1
                prompt_progress.update(task, advance=1)
                
                # Aggiorna anche il progress globale
                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)
                    
            except Exception as e:
                error_msg = f"Immagine {idx+1}: {str(e)}"
                errors.append(error_msg)
                GLOBAL_STATS["errors"].append(error_msg)
                prompt_progress.update(task, advance=1)  # Avanza comunque
                
                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)
        
        # Esecuzione parallela delle immagini
        max_workers = min(params.get('max_threads_images', MAX_THREADS_IMAGES), num_images)
        with ThreadPoolExecutor(max_workers=max_workers) as img_executor:
            futures = [img_executor.submit(generate_and_store, i) for i in range(num_images)]
            for future in as_completed(futures):
                future.result()  # Attendi il completamento
    
    # Post-processing
    successful_images = [img for img in images if img is not None]
    if successful_images:
        seed = int(time.time())
        try:
            # Salva direttamente su Dropbox
            dropbox_path = save_directly_to_dropbox(successful_images, prompt, seed, token)
            
            # Aggiorna statistiche
            GLOBAL_STATS["generated_files"].append(dropbox_path)
            GLOBAL_STATS["dropbox_links"].append(dropbox_path)
            
            console.print(f"[green]✓ Completato: {len(successful_images)} immagini salvate[/green]")
            if errors:
                console.print(f"[yellow]⚠️ {len(errors)} errori durante la generazione[/yellow]")
                
        except Exception as e:
            error_msg = f"Errore salvataggio/upload per '{prompt_short}': {str(e)}"
            GLOBAL_STATS["errors"].append(error_msg)
            rich_print_error(error_msg)
    else:
        error_msg = f"Nessuna immagine generata con successo per: '{prompt_short}'"
        GLOBAL_STATS["errors"].append(error_msg)
        rich_print_error(error_msg)

# =========================================================
# SCRIPT PRINCIPALE
# =========================================================
def main():
    global WIDTH, HEIGHT, STEPS, CFG_SCALE, UPSCALE, UPSCALE_FACTOR, NUM_THREADS, MAX_THREADS_IMAGES
    
    # Opzione per lanciare solo gestione token
    if len(sys.argv) > 1 and sys.argv[1] == "--token-manager":
        launch_token_manager()
        return
    
    if len(sys.argv) > 1 and sys.argv[1] == "--authorize":
        first_time_authorization()
        return
    
    # Header applicazione
    show_styled_header()
    GLOBAL_STATS["start_time"] = time.time()
    
    # Flusso normale: carica token e procedi
    console.print("[yellow]🔑 Verifica credenziali Dropbox...[/yellow]")
    token = load_dropbox_token()
    if not test_dropbox(token):
        return
    
    console.print("[yellow]⚙️ Verifica connessione API SD...[/yellow]")
    sd_endpoint = f"{SD_API_BASE}/sdapi/v1/txt2img"
    if not test_sd_api(sd_endpoint):
        return
    
    # Controllo completo dei componenti SD
    sd_check_success, sd_components = comprehensive_sd_check()
    if not sd_check_success:
        rich_print_error("❌ Configurazione SD non completa, impossibile continuare")
        return
    
    console.print("\n[green]✓ Tutti i controlli completati![/green]\n")
    
    # Selezione modello e categoria
    model, model_category, model_config_data = choose_model()
    
    # Selezione scheduler
    scheduler = choose_scheduler()
    
    # Parametri avanzati
    console.print()
    use_advanced = Confirm.ask("[cyan]Vuoi configurare parametri avanzati?[/cyan]", default=False)
    
    if use_advanced:
        params = get_advanced_parameters()
        WIDTH = params['width']
        HEIGHT = params['height']
        STEPS = params['steps']
        CFG_SCALE = params['cfg_scale']
        NUM_THREADS = params['num_threads']
        MAX_THREADS_IMAGES = params['max_threads_images']
        
        # Selezione componenti aggiuntivi con raccomandazioni
        lora = choose_lora()
        
        # Usa raccomandazioni se disponibili, altrimenti fallback alle funzioni standard
        if model_config_data:
            vae = choose_vae_with_recommendation(model_config_data)
            upscaler, upscale_factor = choose_upscaler_with_recommendation(model_config_data)
        else:
            vae = choose_vae()
            upscaler, upscale_factor = choose_upscaler()
    else:
        console.print("[dim]Utilizzo parametri di default[/dim]\n")
        lora = "none"
        vae = "auto"
        upscaler = "none"
        upscale_factor = 1.0
        params = {}
    
    # Aggiungi fattore upscale ai parametri
    params['upscale_factor'] = upscale_factor
    
    # Leggi CSV e prepara statistiche
    try:
        df = pd.read_csv(CSV_FILE)
        if 'num_images' not in df.columns:
            df['num_images'] = 1
    except FileNotFoundError:
        rich_print_error(f"File {CSV_FILE} non trovato!")
        return
    except Exception as e:
        rich_print_error(f"Errore lettura CSV: {e}")
        return
    
    # Calcola statistiche totali
    GLOBAL_STATS["total_prompts"] = len(df)
    GLOBAL_STATS["total_images"] = df['num_images'].sum()
    
    console.print(f"[cyan]📄 Processamento di {GLOBAL_STATS['total_prompts']} prompt per {GLOBAL_STATS['total_images']} immagini totali[/cyan]\n")
    
    # Progress globale
    with create_global_progress() as global_progress:
        main_task = global_progress.add_task(
            "🎨 Generazione batch in corso",
            total=GLOBAL_STATS['total_images']
        )
        
        # Parallelismo per prompt
        with ThreadPoolExecutor(max_workers=NUM_THREADS) as executor:
            futures = []
            
            for _, row in df.iterrows():
                prompt_text = str(row['prompt'])
                num_images = int(row['num_images'])
                
                future = executor.submit(
                    process_prompt, 
                    prompt_text, num_images, sd_endpoint, token, 
                    scheduler, lora, vae, upscaler,
                    global_progress, main_task, **params
                )
                futures.append(future)
            
            # Attendi completamento di tutti i prompt
            for future in as_completed(futures):
                try:
                    future.result()  # Gestisce eventuali eccezioni
                except Exception as e:
                    GLOBAL_STATS["errors"].append(f"Errore processo prompt: {str(e)}")
    
    # Riepilogo finale
    generate_final_summary()

if __name__ == "__main__":
    # Non serve più creare directory locali - salviamo direttamente su Dropbox
    main()
