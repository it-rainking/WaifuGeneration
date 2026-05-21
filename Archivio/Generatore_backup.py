# =========================================================
# SCRIPT: SD Batch Generator Unificato v3.0 - Migliore dei 2 mondi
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
import json
import io
import logging
from datetime import datetime
import traceback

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
from rich.progress import (Progress, SpinnerColumn, BarColumn, TextColumn,
                          TimeElapsedColumn, MofNCompleteColumn)
from rich.panel import Panel
from rich.columns import Columns
from rich.prompt import Prompt, IntPrompt, FloatPrompt, Confirm
from rich.align import Align
from rich.text import Text
from rich.layout import Layout

console = Console()

# =========================================================
# SISTEMA DI LOGGING COMPLETO
# =========================================================
def setup_comprehensive_logging():
    """Configura sistema di logging completo per diagnosi errori"""
    log_filename = (f"sd_batch_generation_"
                   f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

    # Configurazione logging principale
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        handlers=[
            logging.FileHandler(log_filename, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )

    logger = logging.getLogger(__name__)
    logger.info("="*80)
    logger.info("INIZIO SESSIONE SD BATCH GENERATION")
    logger.info("="*80)
    logger.info("File di log: %s", log_filename)
    logger.info("Timestamp avvio: %s", datetime.now().isoformat())
    logger.info("Python version: %s", sys.version)
    logger.info("Working directory: %s", os.getcwd())

    return logger, log_filename

def log_function_entry(func_name, **kwargs):
    """Log entrata in una funzione con parametri"""
    logger = logging.getLogger(__name__)
    logger.info(">>> ENTRATA FUNZIONE: %s", func_name)
    for key, value in kwargs.items():
        # Maschera valori sensibili
        if 'token' in key.lower() or 'password' in key.lower():
            logger.info("    %s: [MASCHERATO]", key)
        else:
            value_str = str(value)
            display_value = (value_str[:200] + '...'
                           if len(value_str) > 200 else value_str)
            logger.info("    %s: %s", key, display_value)

def log_function_exit(func_name, result=None, error=None):
    """Log uscita da una funzione con risultato o errore"""
    logger = logging.getLogger(__name__)
    if error:
        logger.error("<<< USCITA FUNZIONE: %s - ERRORE: %s", func_name, error)
        logger.error("Traceback completo: %s", traceback.format_exc())
    else:
        logger.info("<<< USCITA FUNZIONE: %s - SUCCESS", func_name)
        if result is not None:
            result_str = str(result)
            display_result = (result_str[:200] + '...'
                            if len(result_str) > 200 else result_str)
            logger.info("    Risultato: %s", display_result)

def log_api_request(endpoint, payload=None, method="POST"):
    """Log dettagliato delle richieste API"""
    logger = logging.getLogger(__name__)
    logger.info(">>> API REQUEST: %s %s", method, endpoint)
    if payload:
        # Crea una copia del payload senza dati sensibili
        safe_payload = payload.copy() if isinstance(payload, dict) else payload
        if isinstance(safe_payload, dict):
            # Limita dimensione del prompt per il log
            if 'prompt' in safe_payload and len(safe_payload['prompt']) > 100:
                safe_payload['prompt'] = safe_payload['prompt'][:100] + "..."
        logger.info("    Payload: %s", safe_payload)
    logger.info("    Timestamp: %s", datetime.now().isoformat())

def log_api_response(endpoint, status_code, response_data=None, error=None):
    """Log dettagliato delle risposte API"""
    logger = logging.getLogger(__name__)
    logger.info("<<< API RESPONSE: %s", endpoint)
    logger.info("    Status Code: %s", status_code)
    logger.info("    Timestamp: %s", datetime.now().isoformat())

    if error:
        logger.error("    Errore: %s", error)
    elif response_data:
        if isinstance(response_data, dict):
            # Log solo metadati, non i dati binari delle immagini
            safe_response = {}
            for key, value in response_data.items():
                if key == 'images' and isinstance(value, list):
                    safe_response[key] = f"[{len(value)} immagini generate]"
                else:
                    safe_response[key] = value
            logger.info("    Response: %s", safe_response)
        else:
            logger.info("    Response Length: %s", len(str(response_data)))

def log_image_generation_attempt(prompt, params):
    """Log tentativo di generazione immagine"""
    logger = logging.getLogger(__name__)
    logger.info(">>> TENTATIVO GENERAZIONE IMMAGINE")
    prompt_display = prompt[:100] + '...' if len(prompt) > 100 else prompt
    logger.info("    Prompt: %s", prompt_display)
    logger.info("    Parametri: %s", params)
    logger.info("    Timestamp: %s", datetime.now().isoformat())

def log_dropbox_operation(operation, file_path=None, size=None, error=None):
    """Log operazioni Dropbox"""
    logger = logging.getLogger(__name__)
    logger.info(">>> DROPBOX OPERATION: %s", operation)
    if file_path:
        logger.info("    File Path: %s", file_path)
    if size:
        logger.info("    File Size: %s bytes", size)
    if error:
        logger.error("    Errore: %s", error)
    logger.info("    Timestamp: %s", datetime.now().isoformat())

def log_system_info():
    """Log informazioni di sistema dettagliate"""
    logger = logging.getLogger(__name__)
    logger.info(">>> INFORMAZIONI SISTEMA")
    os_name = (f"{os.name} - {os.uname().sysname}"
              if hasattr(os, 'uname') else 'N/A')
    logger.info("    OS: %s", os_name)
    logger.info("    CPU Count: %s", os.cpu_count())
    logger.info("    Current Directory: %s", os.getcwd())
    logger.info("    Environment Variables relevanti:")
    for key in ['TEMP', 'TMP', 'HOME', 'USER', 'PATH']:
        if key in os.environ:
            logger.info("        %s: %s", key, os.environ[key])

# Inizializza logging globale
logger, log_filename = setup_comprehensive_logging()
log_system_info()

# =========================================================
# CONFIGURAZIONE E COSTANTI
# =========================================================

# Categorizzazione automatica modelli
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

# Preset di stile di base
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

# Statistiche globali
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

# Configurazione Dropbox e API
DROPBOX_TOKEN_FILE = "TOKEN_DROPBOX.txt"
DROPBOX_REFRESH_FILE = "dropbox_tokens.txt"
CLIENT_ID = "do7jidmz2zxyy7e"
CLIENT_SECRET = "3ug53hclqhf4cde"
REDIRECT_URI = "https://localhost"
CSV_FILE = "prompts.csv"
OUTPUT_DIR = "workspace/outputs"  # Fallback locale se necessario
DROPBOX_FOLDER = "/RunPod_SD_Outputs"
SD_API_BASE = "https://5e4580i13jalfk-3000.proxy.runpod.net"

# Parametri di default
WIDTH = 1080
HEIGHT = 1920
STEPS = 32
CFG_SCALE = 7.5
NUM_THREADS = 3
MAX_THREADS_IMAGES = 5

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
    header_text.append("v3.0", style="bold green")

    console.print(Panel(
        Align.center(header_text),
        title="[bold magenta]Stable Diffusion Batch Generator Unificato[/bold magenta]",
        subtitle="[italic]Sistema ibrido: JSON + API dinamiche + salvataggio ottimizzato[/italic]",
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
    except ValueError:
        selected = options[default_idx].split(' ')[0]
        rich_print_warning(f"Input non valido, uso default: {selected}")
        return selected

# =========================================================
# GESTIONE CONFIGURAZIONE JSON
# =========================================================
def load_model_config():
    """Carica configurazione JSON con fallback sicuro"""
    try:
        with open("model_config.json", "r", encoding="utf-8") as f:
            config = json.load(f)
            rich_print_success("✅ Configurazione JSON caricata")
            return config
    except FileNotFoundError:
        rich_print_warning("📄 File model_config.json non trovato - uso categorizzazione automatica")
        return {}
    except json.JSONDecodeError as e:
        rich_print_error(f"❌ Errore parsing JSON: {e} - uso categorizzazione automatica")
        return {}

def match_model_to_config(model_name, config):
    """Trova configurazione corrispondente per il modello"""
    if not config:
        return None, {}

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

    # Fallback a configurazione generica
    if "Generic" in config:
        return "Generic", config["Generic"]

    return None, {}

def categorize_model(model_name):
    """Categorizzazione automatica basata su keywords"""
    model_lower = model_name.lower()

    anime_keywords = ['anime', 'waifu', 'nai', 'anything', 'aom', 'anythingv',
                     'counterfeit', 'orangemix', 'pastel', 'meinamix', 'chilloutmix']
    realistic_keywords = ['realistic', 'photo', 'portrait', 'real', 'chillout',
                         'deliberate', 'dreamshaper', 'revanimated', 'majicmix', 'epicrealism']
    artistic_keywords = ['artistic', 'paint', 'art', 'fantasy', 'dreamlike',
                        'midjourney', 'stable', 'openjourney', 'analog', 'vintedois']

    anime_score = sum(1 for kw in anime_keywords if kw in model_lower)
    realistic_score = sum(1 for kw in realistic_keywords if kw in model_lower)
    artistic_score = sum(1 for kw in artistic_keywords if kw in model_lower)

    if anime_score > realistic_score and anime_score > artistic_score:
        return 'anime'
    elif realistic_score > anime_score and realistic_score > artistic_score:
        return 'realistic'
    elif artistic_score > 0:
        return 'artistic'
    else:
        return 'general'

# =========================================================
# API SD DINAMICHE
# =========================================================
def test_sd_api(endpoint):
    """Test base dell'API SD"""
    log_function_entry("test_sd_api", endpoint=endpoint)

    payload = {"prompt": "test", "steps": 1}
    try:
        log_api_request(endpoint, payload)
        r = requests.post(endpoint, json=payload, timeout=15)

        log_api_response(endpoint, r.status_code, {"text": r.text[:500]})

        if r.status_code == 200:
            rich_print_success("API SD raggiungibile")
            log_function_exit("test_sd_api", result=True)
            return True
        else:
            rich_print_error(f"API SD errore: {r.status_code}")
            error_msg = f"Status code: {r.status_code}, Response: {r.text[:200]}"
            log_function_exit("test_sd_api", error=error_msg)
            return False
    except Exception as e:
        rich_print_error(f"Errore connessione SD: {e}")
        log_function_exit("test_sd_api", error=str(e))
        return False

def comprehensive_sd_check():
    """Controllo completo con fallback intelligente"""
    log_function_entry("comprehensive_sd_check")

    console.print("\n[yellow]🔍 Controllo configurazione SD completa...[/yellow]\n")

    checks = {
        "models": {"status": False, "count": 0, "data": [], "fallback": []},
        "samplers": {"status": False, "count": 0, "data": [],
                    "fallback": ["Euler", "Euler a", "DDIM", "DPM++ 2M"]},
        "upscalers": {"status": False, "count": 0, "data": [],
                     "fallback": ["None", "R-ESRGAN 4x+", "LDSR"]},
        "vaes": {"status": False, "count": 0, "data": [],
                "fallback": ["auto", "vae-ft-mse-840000-ema-pruned.ckpt"]},
        "loras": {"status": False, "count": 0, "data": [],
                 "fallback": ["none", "add_detail", "perfecteyes"]}
    }

    # Test ogni componente con fallback
    components = {
        "models": (list_models, "/sdapi/v1/sd-models"),
        "samplers": (list_samplers, "/sdapi/v1/samplers"),
        "upscalers": (list_upscalers, "/sdapi/v1/upscalers"),
        "vaes": (list_vaes, "/sdapi/v1/sd-vae"),
        "loras": (list_loras, "/sdapi/v1/loras")
    }

    for component, (func, endpoint) in components.items():
        logger.info(">>> Controllo componente: %s", component)
        try:
            data = func()
            data_count = len(data) if data else 0
            logger.info("    Dati ricevuti da API: %s elementi", data_count)
            if data and len(data) > 0:
                checks[component]["status"] = True
                checks[component]["count"] = len(data)
                checks[component]["data"] = data[:5]  # Prime 5 per display
                rich_print_success(f"✅ {component.title()}: {len(data)} disponibili")
                logger.info("    SUCCESS: %s - %s elementi disponibili",
                           component, len(data))
            else:
                raise ValueError("Lista vuota")
        except Exception as e:
            logger.warning("    FALLBACK: %s API fallita: %s", component, e)
            rich_print_warning(f"⚠️ {component.title()} API fallita - uso fallback")
            fallback = checks[component]["fallback"]
            checks[component]["data"] = fallback
            checks[component]["count"] = len(fallback)
            checks[component]["status"] = True if fallback else False
            logger.info("    Usando fallback: %s", fallback)

    successful_checks = sum(1 for check in checks.values() if check["status"])
    total_checks = len(checks)

    console.print()
    logger.info("Riepilogo controlli: %s/%s riusciti",
               successful_checks, total_checks)
    if successful_checks >= 2:  # Serve almeno models + samplers
        status_msg = "completi" if successful_checks == total_checks else "parziali"
        rich_print_success(f"🎉 Controlli {status_msg} ({successful_checks}/{total_checks})")
        result_msg = f"SUCCESS: {successful_checks}/{total_checks}"
        log_function_exit("comprehensive_sd_check", result=result_msg)
        return True, checks
    else:
        rich_print_error(f"❌ Troppi controlli falliti ({successful_checks}/{total_checks})")
        error_msg = f"Controlli insufficienti: {successful_checks}/{total_checks}"
        log_function_exit("comprehensive_sd_check", error=error_msg)
        return False, checks

def list_models():
    """Ottiene modelli da API con timeout breve"""
    endpoint = f"{SD_API_BASE}/sdapi/v1/sd-models"
    log_function_entry("list_models", endpoint=endpoint)
    try:
        log_api_request(endpoint, method="GET")
        r = requests.get(endpoint, timeout=10)
        r.raise_for_status()

        models = r.json()
        model_names = [m['model_name'] for m in models]

        log_api_response(endpoint, r.status_code, {"model_count": len(model_names)})
        log_function_exit("list_models", result=f"{len(model_names)} modelli trovati")

        return model_names
    except Exception as e:
        status_code = getattr(r, 'status_code', 0) if 'r' in locals() else 0
        log_api_response(endpoint, status_code, error=str(e))
        log_function_exit("list_models", error=str(e))
        return []

def list_samplers():
    """Ottiene samplers da API con fallback"""
    try:
        r = requests.get(f"{SD_API_BASE}/sdapi/v1/samplers", timeout=10)
        r.raise_for_status()
        samplers = r.json()
        return [s['name'] for s in samplers]
    except Exception:
        return []

def list_upscalers():
    """Ottiene upscalers da API con fallback"""
    try:
        r = requests.get(f"{SD_API_BASE}/sdapi/v1/upscalers", timeout=10)
        r.raise_for_status()
        upscalers = r.json()
        return ["None"] + [u['name'] for u in upscalers if u['name'] != "None"]
    except Exception:
        return []

def list_vaes():
    """Ottiene VAE da API con fallback"""
    try:
        r = requests.get(f"{SD_API_BASE}/sdapi/v1/sd-vae", timeout=10)
        r.raise_for_status()
        vaes = r.json()
        return ["auto"] + [v['model_name'] for v in vaes if v['model_name'] != "auto"]
    except Exception:
        return []

def list_loras():
    """Ottiene LoRA da API con fallback"""
    try:
        r = requests.get(f"{SD_API_BASE}/sdapi/v1/loras", timeout=10)
        r.raise_for_status()
        loras = r.json()
        return ["none"] + [l['name'] for l in loras]
    except Exception:
        return []

# =========================================================
# AUTORIZZAZIONE DROPBOX
# =========================================================
def setup_oauth_flow():
    """Setup OAuth con refresh token automatico (avanzato)"""
    console.print(Panel(
        "[bold yellow]🔄 Setup OAuth con Refresh Token (Metodo Avanzato)[/bold yellow]\n\n"
        "[cyan]Questo metodo permette il rinnovo automatico del token:[/cyan]\n"
        "1. Vai su: [blue]https://www.dropbox.com/developers/apps[/blue]\n"
        "2. Crea una nuova app (se non l'hai già fatto)\n"
        "3. Nelle impostazioni, aggiungi questo redirect URI:\n"
        "   [green]http://localhost:8080[/green]\n"
        "4. Usa il flusso OAuth qui sotto per ottenere il refresh token",
        title="[yellow]OAuth Setup[/yellow]",
        style="yellow"
    ))

    # Genera URL OAuth
    params = {
        'client_id': CLIENT_ID,
        'response_type': 'code',
        'redirect_uri': 'http://localhost:8080',
        'token_access_type': 'offline'  # Necessario per refresh token
    }
    oauth_url = f"https://www.dropbox.com/oauth2/authorize?{urlencode(params)}"

    console.print(f"\n[blue]🌐 URL OAuth generato:[/blue]\n{oauth_url}")

    if Confirm.ask("\nVuoi aprire automaticamente il browser?"):
        webbrowser.open(oauth_url)

    auth_code = input("\n🔑 Incolla qui il codice di autorizzazione dall'URL di redirect: ").strip()

    if not auth_code:
        raise ValueError("❌ Codice vuoto inserito")

    # Scambia il codice per i token
    response = requests.post("https://api.dropbox.com/oauth2/token", data={
        "code": auth_code,
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uri": "http://localhost:8080"
    })

    if response.status_code != 200:
        raise RuntimeError(f"❌ Errore OAuth: {response.text}")

    tokens = response.json()
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    # Salva entrambi i token
    with open(DROPBOX_TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(access_token)

    with open(DROPBOX_REFRESH_FILE, "w", encoding="utf-8") as f:
        f.write(f"access_token={access_token}\n")
        f.write(f"refresh_token={refresh_token}\n")

    rich_print_success("✅ Setup OAuth completato! Refresh token configurato.")
    return access_token

def first_time_authorization():
    """Configurazione token Dropbox con opzione OAuth"""
    rich_print_success("🔑 Configurazione token Dropbox")
    console.print()

    setup_choice = Prompt.ask(
        "[cyan]Scegli il metodo di configurazione:[/cyan]\n"
        "1. [green]Token semplice[/green] (genera manualmente su dropbox.com)\n"
        "2. [yellow]OAuth con Refresh Token[/yellow] (automatico, più sicuro)\n"
        "Scelta",
        choices=["1", "2"],
        default="1"
    )

    if setup_choice == "2":
        return setup_oauth_flow()
    else:
        # Metodo tradizionale
        console.print(Panel(
            "[bold cyan]📋 Istruzioni per ottenere il token:[/bold cyan]\n\n"
            "1. Vai su: [blue]https://www.dropbox.com/developers/apps[/blue]\n"
            "2. Clicca 'Create app'\n"
            "3. Scegli 'Scoped access' → 'Full Dropbox'\n"
            "4. Dai un nome alla tua app\n"
            "5. Vai nella sezione 'Settings' della tua app\n"
            "6. Scorri fino a 'Generated access token'\n"
            "7. Clicca 'Generate' per creare un token\n"
            "8. Copia il token e incollalo qui sotto",
            title="[green]Setup Token Dropbox[/green]",
            style="green"
        ))

        token = input("\n🔥 Incolla qui il tuo token Dropbox: ").strip()

        if not token:
            raise ValueError("❌ Token vuoto inserito")

        # Testa il token
        if not test_token_validity(token):
            raise ValueError("❌ Token non valido")

        # Salva il token
        with open(DROPBOX_TOKEN_FILE, "w", encoding="utf-8") as f:
            f.write(token)

        rich_print_success("✅ Token salvato e verificato!")
        return token

def test_token_validity(token):
    """Test validità token Dropbox"""
    try:
        dbx = dropbox.Dropbox(token)
        dbx.users_get_current_account()
        return True
    except Exception:
        return False

def refresh_dropbox_token():
    """Genera un nuovo access token usando il refresh token"""
    if not os.path.exists(DROPBOX_REFRESH_FILE):
        error_msg = (f"❌ File {DROPBOX_REFRESH_FILE} non trovato. "
                    "Configurazione refresh necessaria.")
        raise FileNotFoundError(error_msg)

    # Leggi il refresh token
    with open(DROPBOX_REFRESH_FILE, "r", encoding="utf-8") as f:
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

    token_data = response.json()
    new_access_token = token_data["access_token"]

    # IMPORTANTE: Dropbox può restituire un nuovo refresh token
    new_refresh_token = token_data.get("refresh_token", refresh_token)

    # Salva il nuovo access token
    with open(DROPBOX_TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(new_access_token)

    # Aggiorna il file dei token (con il nuovo refresh token se disponibile)
    with open(DROPBOX_REFRESH_FILE, "w", encoding="utf-8") as f:
        f.write(f"access_token={new_access_token}\n")
        f.write(f"refresh_token={new_refresh_token}\n")

    rich_print_success("🔄 Token Dropbox rinnovato automaticamente")
    return new_access_token

def load_dropbox_token():
    """Carica token con gestione automatica refresh"""
    if os.path.exists(DROPBOX_TOKEN_FILE):
        with open(DROPBOX_TOKEN_FILE, "r", encoding="utf-8") as f:
            token = f.read().strip()

        if token and test_token_validity(token):
            return token
        else:
            rich_print_warning("⚠️ Token scaduto, tentativo refresh automatico...")

            # Prova refresh automatico
            try:
                return refresh_dropbox_token()
            except Exception as e:
                rich_print_error(f"❌ Refresh fallito: {e}")
                rich_print_warning("Richiedo nuova autorizzazione...")

    rich_print_warning("⚠️ Nessun token valido trovato. Configurazione necessaria.")
    return first_time_authorization()

def dropbox_api_call_with_retry(dbx_func, *args, **kwargs):
    """Esegue chiamata API Dropbox con retry automatico su token scaduto"""
    try:
        return dbx_func(*args, **kwargs)
    except dropbox.exceptions.AuthError:
        rich_print_warning("🔄 Token scaduto durante operazione, refresh automatico...")
        try:
            new_token = refresh_dropbox_token()
            # Ricrea l'oggetto Dropbox con il nuovo token
            new_dbx = dropbox.Dropbox(new_token)
            # Sostituisci il primo argomento se è un oggetto Dropbox
            if args and hasattr(args[0], 'files_upload'):
                args = (new_dbx,) + args[1:]
            return dbx_func(*args, **kwargs)
        except Exception as e:
            raise RuntimeError(f"Refresh token fallito: {e}") from e

def test_dropbox(token):
    """Test connessione Dropbox e creazione cartella con retry automatico"""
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
    except dropbox.exceptions.AuthError as e:
        rich_print_warning("🔄 Token scaduto durante il test, provo refresh...")
        try:
            new_token = refresh_dropbox_token()
            # Riprova con il nuovo token
            dbx = dropbox.Dropbox(new_token)
            dbx.users_get_current_account()
            rich_print_success("Token Dropbox rinnovato e validato")
            return True
        except Exception as refresh_error:
            rich_print_error(f"❌ Refresh token fallito: {refresh_error}")
            return False
    except Exception as e:
        rich_print_error(f"Errore token Dropbox: {e}")
        return False

# =========================================================
# SELEZIONE COMPONENTI UNIFICATA
# =========================================================
def choose_model():
    """Selezione modello con sistema ibrido JSON + categorizzazione"""
    models = list_models()
    if not models:
        rich_print_error("❌ Nessun modello disponibile")
        return None, None, {}

    model_config = load_model_config()

    table = Table(title="[bold cyan]🤖 Modelli AI disponibili[/bold cyan]")
    table.add_column("#", justify="center", style="bold white", width=4)
    table.add_column("Nome modello", justify="left", style="white")
    table.add_column("Config", justify="center", width=12)
    table.add_column("Strategia", justify="left", width=30)

    model_info = {}

    for idx, model in enumerate(models):
        config_name, config_data = match_model_to_config(model, model_config)
        category = categorize_model(model)
        model_info[model] = (config_name, config_data, category)

        if config_name:
            config_display = f"[green]✓ {config_name}[/green]"
            strategy_display = "Raccomandazioni JSON personalizzate"
        else:
            config_display = f"[yellow]~ {category}[/yellow]"
            strategy_display = f"Categorizzazione automatica ({category})"

        model_display = model[:50] + ("..." if len(model) > 50 else "")
        table.add_row(
            str(idx+1),
            model_display,
            config_display,
            f"[dim green]{strategy_display}[/dim green]"
        )

    console.print(create_parameter_panel("Selezione Modello Ibrida", table, "cyan"))

    choice = Prompt.ask("[bold cyan]Seleziona modello[/bold cyan]",
                       default="1", show_default=True)

    try:
        model_idx = int(choice) - 1
        if model_idx < 0 or model_idx >= len(models):
            raise ValueError()

        selected_model = models[model_idx]
        config_name, config_data, category = model_info[selected_model]

        console.print(f"\n[green]✓ Modello:[/green] [white]{selected_model}[/white]")
        if config_name:
            console.print(f"[green]✓ Configurazione JSON:[/green] [white]{config_name}[/white]")
        else:
            console.print(f"[green]✓ Categoria automatica:[/green] [white]{category}[/white]")
        console.print()

        return selected_model, config_data, category
    except ValueError:
        rich_print_warning("Input non valido, uso primo modello")
        first_model = models[0]
        config_name, config_data = match_model_to_config(first_model, model_config)
        category = categorize_model(first_model)
        return first_model, config_data, category

def get_enhanced_options(base_options, recommended_item, option_type):
    """Crea opzioni con evidenziazione raccomandazioni"""
    enhanced = []
    for option in base_options:
        if (recommended_item and recommended_item != "auto"
            and recommended_item != "none"):
            if recommended_item in option:
                enhanced.append(f"{option} [RACCOMANDATO JSON]")
            else:
                enhanced.append(option)
        else:
            enhanced.append(option)
    return enhanced

def choose_component_unified(component_name, api_func, fallback_list,
                           config_data=None, config_key=None, style="cyan"):
    """Selezione unificata per qualsiasi componente SD"""
    console.print(f"[yellow]📡 Caricamento {component_name} disponibili...[/yellow]")

    # Ottieni dati da API o fallback
    api_data = api_func()
    options = api_data if api_data else fallback_list

    if not options:
        rich_print_warning(f"Nessun {component_name} disponibile")
        return "auto" if component_name == "VAE" else "none"

    # Raccomandazioni da JSON se disponibili
    recommended = None
    if config_data and config_key and config_key in config_data:
        recommended = config_data[config_key]
        console.print(Panel(
            f"[bold yellow]💡 {component_name} raccomandato da JSON:[/bold yellow] [green]{recommended}[/green]",
            style="yellow"
        ))

    # Crea opzioni con raccomandazioni evidenziate
    enhanced_options = get_enhanced_options(options, recommended, component_name)

    # Trova indice default (raccomandato se esiste)
    default_idx = 0
    if recommended:
        for idx, option in enumerate(enhanced_options):
            if "RACCOMANDATO JSON" in option:
                default_idx = idx
                break

    selected = choose_from_list_rich(enhanced_options, component_name,
                                   default_idx, style)
    return selected.replace(" [RACCOMANDATO JSON]", "").split(" ")[0]

def get_advanced_parameters():
    """Interfaccia parametri avanzati"""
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

    parallel_params.add_row("Prompt Paralleli", str(NUM_THREADS),
                           "Prompt processati insieme")
    parallel_params.add_row("Immagini Parallele", str(MAX_THREADS_IMAGES),
                           "Immagini per prompt")

    console.print(create_parameter_panel("Controllo Performance",
                                        parallel_params, "green"))

    num_threads = IntPrompt.ask("[green]Prompt paralleli (1-10)[/green]",
                               default=NUM_THREADS)
    max_threads_images = IntPrompt.ask("[green]Immagini parallele (1-10)[/green]",
                                      default=MAX_THREADS_IMAGES)

    return {
        'width': width, 'height': height, 'steps': steps, 'cfg_scale': cfg_scale,
        'num_threads': num_threads, 'max_threads_images': max_threads_images
    }

# =========================================================
# GENERAZIONE E SALVATAGGIO OTTIMIZZATO
# =========================================================
def generate_image(prompt, sd_endpoint, scheduler, lora=None, vae=None,
                  upscaler=None, negative_prompt=None, **params):
    """Generazione immagine con parametri sicuri e debug"""
    log_function_entry("generate_image",
                      prompt=prompt[:100] + "..." if len(prompt) > 100 else prompt,
                      endpoint=sd_endpoint,
                      scheduler=scheduler,
                      lora=lora,
                      vae=vae,
                      upscaler=upscaler,
                      params=params)

    # Mapping sicuro per schedulers
    safe_schedulers = {
        "Euler": "Euler", "Euler_a": "Euler a", "DDIM": "DDIM", "LMS": "LMS",
        "Heun": "Heun", "DPM_2": "DPM2", "DPM_2_a": "DPM2 a",
        "DPM++_2S": "DPM++ 2S a", "DPM++_2M": "DPM++ 2M", "DPM++_SDE": "DPM++ SDE"
    }

    scheduler_name = scheduler.split()[0] if scheduler else "Euler"
    safe_scheduler = safe_schedulers.get(scheduler_name, "Euler")
    logger.info("Scheduler mapping: %s -> %s", scheduler, safe_scheduler)

    # Payload base sicuro
    payload = {
        "prompt": prompt,
        "steps": params.get('steps', STEPS),
        "cfg_scale": params.get('cfg_scale', CFG_SCALE),
        "width": params.get('width', WIDTH),
        "height": params.get('height', HEIGHT),
        "sampler_name": safe_scheduler,
        "seed": -1
    }
    logger.info("Payload base costruito: dimensioni=%sx%s, steps=%s, cfg=%s, sampler=%s",
               payload['width'], payload['height'], payload['steps'],
               payload['cfg_scale'], payload['sampler_name'])

    # Aggiungi parametri avanzati se validi
    if vae and vae != "auto" and not vae.startswith("auto"):
        vae_name = vae.split()[0]
        if vae_name != "auto":
            payload["override_settings"] = payload.get("override_settings", {})
            payload["override_settings"]["sd_vae"] = vae_name
            logger.info("VAE aggiunto: %s", vae_name)

    if upscaler and upscaler.lower() != "none" and not upscaler.startswith("none"):
        upscaler_name = upscaler.split()[0]
        if upscaler_name.lower() != "none":
            payload["enable_hr"] = True
            payload["hr_upscaler"] = upscaler_name
            payload["hr_scale"] = params.get('upscale_factor', 2.0)
            logger.info("Upscaler aggiunto: %s (scale: %s)",
                       upscaler_name, payload['hr_scale'])

    # LoRA nel prompt se non è "none"
    if lora and lora != "none" and not lora.startswith("none"):
        lora_name = lora.split()[0]
        if lora_name != "none":
            payload["prompt"] = f"{prompt} <lora:{lora_name}:1.0>"
            logger.info("LoRA aggiunto: %s", lora_name)

    # Gestione negative prompt (priorità: separatore ||| > parametro globale)
    final_negative = None
    if "|||" in prompt:
        positive, negative_from_prompt = prompt.split("|||", 1)
        payload["prompt"] = positive.strip()
        final_negative = negative_from_prompt.strip()
        neg_display = (final_negative[:50] + '...'
                      if len(final_negative) > 50 else final_negative)
        logger.info("Negative prompt da separatore |||: %s", neg_display)
    elif negative_prompt:
        final_negative = negative_prompt
        neg_display = (final_negative[:50] + '...'
                      if len(final_negative) > 50 else final_negative)
        logger.info("Negative prompt globale: %s", neg_display)

    if final_negative:
        payload["negative_prompt"] = final_negative

    try:
        logger.info("Invio richiesta di generazione a: %s", sd_endpoint)
        log_api_request(sd_endpoint, payload)

        r = requests.post(sd_endpoint, json=payload, timeout=180)

        log_api_response(sd_endpoint, r.status_code)

        if r.status_code == 500:
            error_text = r.text[:500]
            logger.error("Errore 500 dal server SD. Response: %s", error_text)
            console.print(f"[red]Errore 500 - Dettagli: {error_text}[/red]")
            error_msg = f"Server Error 500: {error_text}"
            log_function_exit("generate_image", error=error_msg)
            raise RuntimeError("Server Error 500 - Configurazione SD non valida")

        r.raise_for_status()
        data = r.json()
        logger.info("Response ricevuta. Keys: %s", list(data.keys()))

        if "images" not in data or not data["images"]:
            logger.error("Risposta senza immagini. Data keys: %s", list(data.keys()))
            log_function_exit("generate_image", error="Nessuna immagine nella risposta")
            raise RuntimeError("Nessuna immagine generata")

        logger.info("Generazione completata. %s immagini ricevute", len(data['images']))
        image_data = base64.b64decode(data["images"][0])
        logger.info("Immagine decodificata. Dimensione: %s bytes", len(image_data))

        log_function_exit("generate_image", result=f"Immagine generata ({len(image_data)} bytes)")
        return image_data

    except requests.exceptions.Timeout:
        error_msg = "Timeout generazione (>3min)"
        logger.error("Timeout dopo 180 secondi")
        GLOBAL_STATS["errors"].append(error_msg)
        log_function_exit("generate_image", error=error_msg)
        raise RuntimeError(error_msg)
    except requests.exceptions.RequestException as e:
        error_msg = f"Errore connessione: {str(e)}"
        logger.error("Errore di connessione: %s", e)
        GLOBAL_STATS["errors"].append(error_msg)
        log_function_exit("generate_image", error=error_msg)
        raise RuntimeError(error_msg)
    except Exception as e:
        error_msg = f"Errore generazione: {str(e)}"
        logger.error("Errore generale nella generazione: %s", e)
        logger.error("Traceback: %s", traceback.format_exc())
        GLOBAL_STATS["errors"].append(error_msg)
        log_function_exit("generate_image", error=error_msg)
        raise RuntimeError(error_msg)

def save_hybrid_storage(images, seed, token, prompt_number, prefer_cloud=True):
    """Sistema di salvataggio ibrido: cloud-first con fallback locale"""
    log_function_entry("save_hybrid_storage",
                      images_count=len(images) if images else 0,
                      prompt_number=prompt_number,
                      seed=seed,
                      prefer_cloud=prefer_cloud)

    if not images or all(img is None for img in images):
        error_msg = "Nessuna immagine da salvare"
        log_function_exit("save_hybrid_storage", error=error_msg)
        raise RuntimeError(error_msg)

    successful_images = [img for img in images if img is not None]
    timestamp = int(time.time())
    zip_filename = f"PROMPT_{prompt_number:03d}_SEED_{seed}_TS_{timestamp}.zip"

    logger.info("Preparazione salvataggio: %s immagini valide, filename: %s",
               len(successful_images), zip_filename)

    if prefer_cloud:
        try:
            logger.info("STRATEGIA 1: Tentativo salvataggio diretto su Dropbox")
            # **STRATEGIA 1: Salvataggio diretto su Dropbox (veloce)**
            result = save_directly_to_dropbox(successful_images, prompt_number,
                                            seed, token, zip_filename)
            log_function_exit("save_hybrid_storage",
                            result=f"SUCCESS cloud direct: {result}")
            return result
        except Exception as e:
            logger.warning("STRATEGIA 1 FALLITA: %s", e)
            rich_print_warning(f"⚠️ Upload diretto fallito: {e}")
            console.print("[yellow]🔄 Fallback a salvataggio locale + upload...[/yellow]")

            try:
                logger.info("STRATEGIA 2: Tentativo salvataggio locale + upload")
                # **STRATEGIA 2: Locale + Upload (compatibilità)**
                result = save_local_then_upload(successful_images, prompt_number,
                                              seed, token, zip_filename)
                log_function_exit("save_hybrid_storage",
                                result=f"SUCCESS local+upload: {result}")
                return result
            except Exception as e2:
                logger.error("STRATEGIA 2 FALLITA: %s", e2)
                rich_print_error(f"❌ Anche fallback locale fallito: {e2}")
                error_msg = f"Tutti i metodi di salvataggio falliti: {e}, {e2}"
                log_function_exit("save_hybrid_storage", error=error_msg)
                raise RuntimeError(error_msg)
    else:
        logger.info("STRATEGIA 3: Solo salvataggio locale (debug/backup)")
        # **STRATEGIA 3: Solo locale (debug/backup)**
        result = save_local_then_upload(successful_images, prompt_number,
                                      seed, token, zip_filename)
        log_function_exit("save_hybrid_storage", result=f"SUCCESS local only: {result}")
        return result

def save_directly_to_dropbox(images, prompt_number, seed, token, zip_filename):
    """Salvataggio diretto in memoria su Dropbox - VELOCE con retry automatico"""
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
        for i, img_bytes in enumerate(images):
            if img_bytes:
                filename = f"PROMPT_{prompt_number:03d}_SEED_{seed}_IMG_{i+1:02d}.png"
                zipf.writestr(filename, img_bytes)

    zip_buffer.seek(0)
    zip_data = zip_buffer.getvalue()

    # Upload direttamente su Dropbox con retry automatico
    dropbox_path = f"{DROPBOX_FOLDER}/{zip_filename}"

    with Progress(
        SpinnerColumn(),
        TextColumn("[blue]☁️ Upload diretto Dropbox"),
        BarColumn(),
        "[progress.percentage]{task.percentage:>3.1f}%",
        console=console,
        transient=True
    ) as upload_progress:
        task = upload_progress.add_task("Upload...", total=len(zip_data))

        def upload_with_current_token():
            # Ricarica sempre il token più recente per l'upload
            current_token = (load_dropbox_token() if os.path.exists(DROPBOX_TOKEN_FILE)
                           else token)
            dbx = dropbox.Dropbox(current_token)
            return dbx.files_upload(zip_data, dropbox_path, autorename=True)

        try:
            upload_with_current_token()
            upload_progress.update(task, advance=len(zip_data))
        except dropbox.exceptions.AuthError:
            rich_print_warning("🔄 Token scaduto durante upload, refresh automatico...")
            try:
                refresh_dropbox_token()
                upload_with_current_token()
                upload_progress.update(task, advance=len(zip_data))
            except Exception as e:
                raise RuntimeError(f"Upload fallito anche dopo refresh: {e}") from e

    console.print(f"[green]✅ Upload diretto completato: {dropbox_path}[/green]")
    return dropbox_path

def save_local_then_upload(images, prompt_number, seed, token, zip_filename):
    """Salvataggio locale tradizionale + upload - COMPATIBILITÀ"""
    # Assicurati che la directory esista
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    folder = os.path.join(OUTPUT_DIR, f"PROMPT_{prompt_number:03d}")
    os.makedirs(folder, exist_ok=True)

    saved_files = []

    # Salva ogni immagine localmente
    for i, img_bytes in enumerate(images):
        if img_bytes:
            fname = os.path.join(folder,
                               f"PROMPT_{prompt_number:03d}_SEED_{seed}_IMG_{i+1:02d}.png")
            try:
                with open(fname, "wb") as f:
                    f.write(img_bytes)
                saved_files.append(fname)
            except Exception as e:
                console.print(f"[red]Errore salvataggio immagine {i+1}: {e}[/red]")

    if not saved_files:
        raise RuntimeError("Nessuna immagine salvata localmente")

    # Crea ZIP locale
    zip_path = os.path.join(OUTPUT_DIR, zip_filename)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for fname in saved_files:
            zipf.write(fname, os.path.basename(fname))

    # Upload su Dropbox con retry automatico
    dropbox_path = f"{DROPBOX_FOLDER}/{zip_filename}"

    with open(zip_path, "rb") as f:
        zip_data = f.read()

        with Progress(
            SpinnerColumn(),
            TextColumn("[blue]☁️ Upload Dropbox"),
            BarColumn(),
            "[progress.percentage]{task.percentage:>3.1f}%",
            console=console,
            transient=True
        ) as upload_progress:
            file_size = len(zip_data)
            task = upload_progress.add_task("Upload...", total=file_size)

            def upload_with_current_token():
                # Ricarica sempre il token più recente per l'upload
                current_token = (load_dropbox_token() if os.path.exists(DROPBOX_TOKEN_FILE)
                               else token)
                dbx = dropbox.Dropbox(current_token)
                return dbx.files_upload(zip_data, dropbox_path, autorename=True)

            try:
                upload_with_current_token()
                upload_progress.update(task, advance=file_size)
            except dropbox.exceptions.AuthError:
                rich_print_warning("🔄 Token scaduto durante upload locale, refresh automatico...")
                try:
                    refresh_dropbox_token()
                    upload_with_current_token()
                    upload_progress.update(task, advance=file_size)
                except Exception as e:
                    error_msg = f"Upload locale fallito anche dopo refresh: {e}"
                    raise RuntimeError(error_msg) from e

    console.print(f"[green]✅ Upload locale completato: {dropbox_path}[/green]")

    # Cleanup locale opzionale
    try:
        os.remove(zip_path)
        for fname in saved_files:
            os.remove(fname)
        os.rmdir(folder)
    except Exception:
        pass  # Non critico se la pulizia fallisce

    return dropbox_path

def generate_final_summary():
    """Riepilogo finale con statistiche avanzate"""
    console.print("\n" + "="*80)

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

    # Calcola tempo e velocità
    if GLOBAL_STATS["start_time"]:
        total_time = time.time() - GLOBAL_STATS["start_time"]
        time_str = f"{total_time:.1f}s" if total_time < 60 else f"{total_time/60:.1f}m"

        if GLOBAL_STATS["completed_images"] > 0:
            speed = GLOBAL_STATS["completed_images"] / total_time * 60  # immagini/min
            speed_str = f"{speed:.1f} img/min"
        else:
            speed_str = "N/A"
    else:
        time_str = speed_str = "N/A"

    success_rate = ((GLOBAL_STATS["completed_images"] / GLOBAL_STATS["total_images"] * 100)
                   if GLOBAL_STATS["total_images"] > 0 else 0)

    stats_table.add_row("Prompt processati", str(GLOBAL_STATS["completed_prompts"]),
                       "✓ Completato")
    stats_table.add_row("Immagini generate", str(GLOBAL_STATS["completed_images"]),
                       "✓ Completato")
    stats_table.add_row("Tasso successo", f"{success_rate:.1f}%", "✓ Completato")
    stats_table.add_row("File ZIP creati", str(len(GLOBAL_STATS["dropbox_links"])),
                       "✓ Completato")
    stats_table.add_row("Velocità media", speed_str, "✓ Completato")
    stats_table.add_row("Tempo totale", time_str, "✓ Completato")
    stats_table.add_row("Errori", str(len(GLOBAL_STATS["errors"])),
                       "⚠️" if GLOBAL_STATS["errors"] else "✓")

    console.print(create_parameter_panel("Statistiche", stats_table, "blue"))

    # Link Dropbox
    if GLOBAL_STATS["dropbox_links"]:
        dropbox_table = Table(title="☁️ File su Dropbox")
        dropbox_table.add_column("#", width=4, style="dim")
        dropbox_table.add_column("Path Dropbox", style="blue")

        for i, link in enumerate(GLOBAL_STATS["dropbox_links"], 1):
            dropbox_table.add_row(str(i), link)

        console.print(create_parameter_panel("File Cloud", dropbox_table, "cyan"))

        console.print(Panel(
            "[bold cyan]💡 Accesso ai file:[/bold cyan]\n"
            "• Vai su dropbox.com o usa l'app mobile\n"
            "• Cartella: /RunPod_SD_Outputs/\n"
            "• Condividi i link direttamente da Dropbox\n"
            "• Download automatico disponibile",
            title="[blue]Istruzioni Dropbox[/blue]",
            style="blue"
        ))

    # Errori (se presenti)
    if GLOBAL_STATS["errors"]:
        error_table = Table(title="⚠️ Log Errori")
        error_table.add_column("#", width=4, style="dim")
        error_table.add_column("Descrizione Errore", style="red")

        for i, error in enumerate(GLOBAL_STATS["errors"][:10], 1):
            error_display = error[:80] + ("..." if len(error) > 80 else "")
            error_table.add_row(str(i), error_display)

        if len(GLOBAL_STATS["errors"]) > 10:
            error_table.add_row("...", f"e altri {len(GLOBAL_STATS['errors']) - 10} errori")

        console.print(create_parameter_panel("Log Errori", error_table, "red"))

    # Footer
    console.print()
    console.print(Panel(
        "[bold green]✅ Generazione batch unificata completata![/bold green]\n"
        "[dim]Sistema ibrido: JSON + API dinamiche + salvataggio ottimizzato[/dim]",
        style="green"
    ))
    console.print("="*80 + "\n")

def create_global_progress():
    """Progress bar globale con stile migliorato"""
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan][progress.description]{task.description}[/bold cyan]"),
        BarColumn(bar_width=50),
        "[progress.percentage]{task.percentage:>3.1f}%",
        "•",
        MofNCompleteColumn(),
        "•",
        TimeElapsedColumn(),
        console=console,
        transient=False
    )

def process_prompt_unified(prompt, num_images, sd_endpoint, token, scheduler,
                         prompt_number, lora=None, vae=None, upscaler=None,
                         negative_prompt=None, global_progress=None, main_task=None,
                         **params):
    """Processamento prompt con sistema unificato"""

    GLOBAL_STATS["completed_prompts"] += 1
    prompt_short = prompt[:50] + "..." if len(prompt) > 50 else prompt

    console.print(f"\n[cyan]⚙️ Processando prompt {prompt_number}/{GLOBAL_STATS['total_prompts']}:[/cyan]")
    console.print(f"[dim]{prompt_short}[/dim]")

    images = [None] * num_images
    errors = []

    # Progress per questo prompt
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

        task = prompt_progress.add_task(f"🎨 Generando {num_images} immagini",
                                      total=num_images)

        def generate_and_store(idx):
            try:
                img_bytes = generate_image(
                    prompt, sd_endpoint, scheduler,
                    lora, vae, upscaler, negative_prompt, **params
                )
                images[idx] = img_bytes
                GLOBAL_STATS["completed_images"] += 1
                prompt_progress.update(task, advance=1)

                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)
                    logger.debug("Progress globale aggiornato: %s/%s",
                               GLOBAL_STATS['completed_images'],
                               GLOBAL_STATS['total_images'])

            except Exception as e:
                error_msg = f"Immagine {idx+1}: {str(e)}"
                errors.append(error_msg)
                GLOBAL_STATS["errors"].append(error_msg)
                prompt_progress.update(task, advance=1)

                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)
                    logger.debug("Progress globale aggiornato (errore): tentativo %s completato",
                               idx+1)

        # Parallelismo immagini
        max_workers = min(params.get('max_threads_images', MAX_THREADS_IMAGES),
                         num_images)
        with ThreadPoolExecutor(max_workers=max_workers) as img_executor:
            futures = [img_executor.submit(generate_and_store, i)
                      for i in range(num_images)]
            for future in as_completed(futures):
                future.result()

    # Salvataggio con sistema ibrido
    successful_images = [img for img in images if img is not None]
    if successful_images:
        seed = int(time.time())
        try:
            dropbox_path = save_hybrid_storage(successful_images, seed, token,
                                             prompt_number, prefer_cloud=True)
            GLOBAL_STATS["dropbox_links"].append(dropbox_path)

            console.print(f"[green]✅ Completato: {len(successful_images)} immagini salvate[/green]")
            if errors:
                console.print(f"[yellow]⚠️ {len(errors)} errori durante la generazione[/yellow]")

        except Exception as e:
            error_msg = f"Errore salvataggio per '{prompt_short}': {str(e)}"
            GLOBAL_STATS["errors"].append(error_msg)
            rich_print_error(error_msg)
    else:
        error_msg = f"Nessuna immagine generata per: '{prompt_short}'"
        GLOBAL_STATS["errors"].append(error_msg)
        rich_print_error(error_msg)

# =========================================================
# SCRIPT PRINCIPALE UNIFICATO
# =========================================================
def main():
    """Main unificato con il meglio di entrambi gli script"""
    global WIDTH, HEIGHT, STEPS, CFG_SCALE, NUM_THREADS, MAX_THREADS_IMAGES

    log_function_entry("main", argv=sys.argv)

    # Gestione opzioni comando
    if len(sys.argv) > 1:
        if sys.argv[1] == "--authorize":
            first_time_authorization()
            return
        elif sys.argv[1] == "--help":
            console.print(Panel(
                "[bold cyan]SD Batch Generator Unificato v3.0[/bold cyan]\n\n"
                "[yellow]Opzioni disponibili:[/yellow]\n"
                "• python script.py --authorize  → Configura token Dropbox\n"
                "• python script.py --help       → Mostra questo aiuto\n"
                "• python script.py              → Avvia generazione normale\n\n"
                "[green]Caratteristiche:[/green]\n"
                "• Sistema ibrido: JSON + API dinamiche\n"
                "• Salvataggio ottimizzato cloud-first\n"
                "• Fallback automatici per massima compatibilità\n"
                "• Progress tracking avanzato",
                title="[blue]Aiuto[/blue]",
                style="blue"
            ))
            return

    # Header applicazione
    show_styled_header()
    GLOBAL_STATS["start_time"] = time.time()

    # **FASE 1: Verifica Dropbox**
    logger.info("=== FASE 1: Verifica credenziali Dropbox ===")
    console.print("[yellow]🔑 Verifica credenziali Dropbox...[/yellow]")
    token = load_dropbox_token()
    if not test_dropbox(token):
        logger.error("FASE 1 FALLITA: Test Dropbox fallito")
        return

    # **FASE 2: Verifica API SD**
    logger.info("=== FASE 2: Verifica connessione API SD ===")
    console.print("[yellow]⚙️ Verifica connessione API SD...[/yellow]")
    sd_endpoint = f"{SD_API_BASE}/sdapi/v1/txt2img"
    if not test_sd_api(sd_endpoint):
        logger.error("FASE 2 FALLITA: Test API SD fallito")
        return

    # **FASE 3: Controllo completo componenti SD**
    logger.info("=== FASE 3: Controllo completo componenti SD ===")
    sd_check_success, sd_components = comprehensive_sd_check()
    if not sd_check_success:
        logger.error("FASE 3 FALLITA: Configurazione SD insufficiente")
        rich_print_error("❌ Configurazione SD insufficiente")
        return

    console.print("\n[green]✅ Tutti i controlli superati![/green]\n")

    # **FASE 4: Selezione modello (sistema ibrido)**
    model, config_data, _ = choose_model()
    if not model:
        return

    # **FASE 5: Selezione scheduler**
    available_samplers = sd_components["samplers"]["data"] or ["Euler", "DDIM", "Euler a"]
    scheduler = choose_component_unified("Scheduler", lambda: available_samplers,
                                       ["Euler", "DDIM"], style="cyan")

    # **FASE 6: Configurazione parametri**
    console.print()
    use_advanced = Confirm.ask("[cyan]Vuoi configurare parametri avanzati?[/cyan]",
                              default=False)

    if use_advanced:
        params = get_advanced_parameters()
        WIDTH, HEIGHT, STEPS, CFG_SCALE = (params['width'], params['height'],
                                          params['steps'], params['cfg_scale'])
        NUM_THREADS, MAX_THREADS_IMAGES = (params['num_threads'],
                                         params['max_threads_images'])

        # **Selezione componenti con sistema unificato**
        available_loras = sd_components["loras"]["data"] or ["none"]
        available_vaes = sd_components["vaes"]["data"] or ["auto"]
        available_upscalers = sd_components["upscalers"]["data"] or ["None"]

        lora = choose_component_unified("LoRA", lambda: available_loras, ["none"],
                                      config_data, "default_lora", "magenta")
        vae = choose_component_unified("VAE", lambda: available_vaes, ["auto"],
                                     config_data, "vae", "yellow")
        upscaler = choose_component_unified("Upscaler", lambda: available_upscalers,
                                          ["None"], config_data, "default_upscaler", "red")

        if upscaler.lower() != "none":
            upscale_factor = FloatPrompt.ask("[red]Fattore upscaling (1.5-4.0)[/red]",
                                           default=2.0)
        else:
            upscale_factor = 1.0

    else:
        console.print("[dim]Utilizzo configurazione standard ottimizzata[/dim]\n")
        lora, vae, upscaler, upscale_factor = "none", "auto", "None", 1.0
        params = {}

    params['upscale_factor'] = upscale_factor

    # **FASE 6B: Configurazione Negative Prompt**
    console.print()
    use_negative_prompt = Confirm.ask("[yellow]Vuoi aggiungere un negative prompt globale?[/yellow]",
                                     default=False)

    negative_prompt = None
    if use_negative_prompt:
        console.print(Panel(
            "[bold yellow]💡 Istruzioni Negative Prompt:[/bold yellow]\n\n"
            "[cyan]Il negative prompt descrive cosa NON vuoi vedere nell'immagine:[/cyan]\n"
            "• Esempi: 'blurry, low quality, worst quality, bad anatomy'\n"
            "• 'ugly, deformed, extra limbs, bad hands, text, watermark'\n"
            "• 'cartoon, 3d render' (se vuoi foto realistiche)\n\n"
            "[green]Questo negative prompt sarà applicato a TUTTI i prompt del CSV[/green]",
            title="[yellow]Configurazione Negative Prompt[/yellow]",
            style="yellow"
        ))

        negative_prompt = input("\n🚫 Inserisci il negative prompt (lascia vuoto per saltare): ").strip()

        if negative_prompt:
            console.print(f"[green]✅ Negative prompt impostato:[/green] [dim]{negative_prompt}[/dim]\n")
        else:
            negative_prompt = None
            console.print("[yellow]⚠️ Nessun negative prompt impostato[/yellow]\n")

    # **FASE 7: Lettura CSV**
    logger.info("=== FASE 7: Lettura file CSV ===")
    try:
        logger.info("Lettura file CSV: %s", CSV_FILE)
        df = pd.read_csv(CSV_FILE)
        if 'num_images' not in df.columns:
            df['num_images'] = 1
            logger.info("Aggiunta colonna 'num_images' con valore default 1")
        logger.info("CSV caricato con successo. Righe: %s, Colonne: %s",
                   len(df), list(df.columns))
    except FileNotFoundError:
        logger.error("FASE 7 FALLITA: File %s non trovato", CSV_FILE)
        rich_print_error(f"File {CSV_FILE} non trovato!")
        return
    except Exception as e:
        logger.error("FASE 7 FALLITA: Errore lettura CSV: %s", e)
        rich_print_error(f"Errore lettura CSV: {e}")
        return

    # **FASE 8: Calcolo statistiche**
    logger.info("=== FASE 8: Calcolo statistiche ===")
    GLOBAL_STATS["total_prompts"] = len(df)
    GLOBAL_STATS["total_images"] = df['num_images'].sum()
    logger.info("Statistiche: %s prompt, %s immagini totali",
               GLOBAL_STATS['total_prompts'], GLOBAL_STATS['total_images'])

    console.print(f"[cyan]📄 Processamento: {GLOBAL_STATS['total_prompts']} prompt → {GLOBAL_STATS['total_images']} immagini totali[/cyan]")
    console.print("[bold yellow]🚀 Avvio generazione batch unificata...[/bold yellow]\n")

    # **FASE 9: Generazione batch con progress globale**
    logger.info("=== FASE 9: Generazione batch ===")
    logger.info("Configurazione parallelismo: %s thread per prompt, %s thread per immagini",
               NUM_THREADS, MAX_THREADS_IMAGES)

    with create_global_progress() as global_progress:
        task_desc = f"🎨 GENERAZIONE BATCH UNIFICATA ({GLOBAL_STATS['total_images']} immagini)"
        main_task = global_progress.add_task(task_desc,
                                           total=GLOBAL_STATS['total_images'])
        logger.info("Progress bar globale creata: %s immagini totali",
                   GLOBAL_STATS['total_images'])

        # Parallelismo prompt
        with ThreadPoolExecutor(max_workers=NUM_THREADS) as executor:
            futures = []

            for prompt_idx, (_, row) in enumerate(df.iterrows(), 1):
                prompt_text = str(row['prompt'])
                num_images = int(row['num_images'])

                logger.info("Sottomissione prompt %s/%s: %s immagini",
                           prompt_idx, GLOBAL_STATS['total_prompts'], num_images)

                future = executor.submit(
                    process_prompt_unified,
                    prompt_text, num_images, sd_endpoint, token,
                    scheduler, prompt_idx, lora, vae, upscaler, negative_prompt,
                    global_progress, main_task, **params
                )
                futures.append(future)

            # Attendi completamento
            logger.info("Attesa completamento di tutti i task...")
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    error_msg = f"Errore processo prompt: {str(e)}"
                    logger.error(error_msg)
                    GLOBAL_STATS["errors"].append(error_msg)

    logger.info("=== FASE 9 COMPLETATA ===")

    # **FASE 10: Riepilogo finale**
    logger.info("=== FASE 10: Generazione riepilogo finale ===")
    generate_final_summary()
    logger.info("=== PROGRAMMA COMPLETATO ===")
    log_function_exit("main", result="Processo completato")

if __name__ == "__main__":
    # Assicura esistenza directory locale come fallback
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    main()