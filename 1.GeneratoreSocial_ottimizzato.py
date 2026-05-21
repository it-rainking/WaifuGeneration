# =========================================================
# SCRIPT: NuovoGeneratoreSocial v4.1 - VERSIONE OTTIMIZZATA
# =========================================================
# OTTIMIZZAZIONI:
# ✅ Eliminata duplicazione codice upload_with_current_token
# ✅ Cache token Dropbox per evitare riletture
# ✅ Cache configurazione modelli
# ✅ Keywords categorizzazione come costanti globali
# ✅ Logging ridotto per operazioni ripetitive
# ✅ Timer di esecuzione completo per benchmark
# =========================================================
# Combina il meglio di tutti gli script precedenti:
# ✅ Sistema di Configurazione Iniziale Interattivo
# ✅ Health Check RunPod con Attesa Intelligente
# ✅ Sistema di Retry Automatico con Backoff Exponenziale
# ✅ Parallelismo Ottimizzato per RunPod
# ✅ Progress Tracking Migliorato con Contatori Dettagliati
# ✅ Interfaccia Rich Avanzata con Tabelle Stilizzate
# ✅ Sistema di Salvataggio Cloud-First + Warning File Server

import sys
import subprocess
import os
import zipfile
import time
import webbrowser
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor, as_completed
import base64
import json
import io
import logging
from datetime import datetime
import traceback
import tkinter as tk
from tkinter import filedialog
import threading
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# --------------------------
# STEP 1: Verifica/installa dipendenze
# --------------------------
def ensure_dependencies():
    packages = ["requests", "dropbox", "pandas", "rich", "Pillow", "python-telegram-bot==13.15"]
    for pkg in packages:
        try:
            # python-telegram-bot si importa come telegram
            import_name = "telegram" if pkg.startswith("python-telegram-bot") else pkg
            __import__(import_name)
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
from PIL import Image
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, MofNCompleteColumn
from rich.panel import Panel
from rich.columns import Columns
from rich.prompt import Prompt, IntPrompt, FloatPrompt, Confirm
from rich.align import Align
from rich.text import Text
from rich.layout import Layout

# Telegram Bot
try:
    from telegram import Bot
    from telegram.error import TelegramError
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    Bot = None
    TelegramError = Exception

console = Console()

# =========================================================
# CONFIGURAZIONE GLOBALE LOGGING E NEGATIVE PROMPT
# =========================================================

# Variabili globali per configurazione logging e negative prompt
VERBOSE_LOGGING = False  # Default: log solo su file (output pulito)
DEFAULT_NEGATIVE_PROMPT = "(worst quality, low quality, normal quality:1.4), (bad anatomy, bad proportions, bad hands, extra limbs, fused fingers, missing fingers, mutated hands, deformed, disfigured), (cropped, out of frame, blurry, grainy, pixelated, jpeg artifacts, overexposed, underexposed, poorly lit, bad shading), (ugly eyes, wrong colors, unnatural skin tone, plastic skin, rough texture, skin blemishes, acne, wrinkles), (duplicate, distorted face, malformed limbs, unnatural body, poorly drawn), (watermark, text, logo, signature, frame, border), (photorealistic, cgi, semi-realistic, 3d render), (morbid, mutilated, disgusting, gore, nsfw explicit, loli, old woman, masculine face, creepy smile, scary eyes), (unrealistic hair clumps, bad lighting, flat colors, over-saturated tones)"
USE_NEGATIVE_PROMPT = True
CUSTOM_NEGATIVE_PROMPT = None

def configure_logging_and_negative_prompt():
    """Configurazione iniziale per logging e negative prompt"""
    global VERBOSE_LOGGING, USE_NEGATIVE_PROMPT, CUSTOM_NEGATIVE_PROMPT

    console.print(Panel(
        "[bold yellow]⚙️ Configurazione Iniziale[/bold yellow]\n\n"
        "[cyan]Benvenuto nel NuovoGeneratoreSocial v4.0![/cyan]\n"
        "Prima di iniziare, configuriamo alcune opzioni...",
        title="[blue]Setup Iniziale[/blue]",
        style="blue"
    ))

    # Configurazione logging
    console.print("\n[bold cyan]📝 Configurazione Logging:[/bold cyan]")
    verbose_choice = Prompt.ask(
        "[cyan]Vuoi i log verbosi a video? (altrimenti solo nel file)[/cyan]",
        choices=["si", "no", "s", "n"],
        default="si"
    )
    VERBOSE_LOGGING = verbose_choice.lower() in ["si", "s"]

    if VERBOSE_LOGGING:
        console.print("[green]✅ Log verbosi abilitati (video + file)[/green]")
    else:
        console.print("[yellow]📄 Log solo su file (output pulito)[/yellow]")

    # Configurazione negative prompt
    console.print("\n[bold yellow]🚫 Configurazione Negative Prompt:[/bold yellow]")
    use_negative = Prompt.ask(
        "[yellow]Vuoi usare un negative prompt globale?[/yellow]",
        choices=["si", "no", "s", "n"],
        default="no"
    )
    use_negative = use_negative.lower() in ["si", "s"]

    if use_negative:
        USE_NEGATIVE_PROMPT = True

        console.print(Panel(
            "[bold yellow]💡 Opzioni Negative Prompt:[/bold yellow]\n\n"
            "[cyan]1. Incolla il tuo negative prompt personalizzato[/cyan]\n"
            "[cyan]2. Usa il negative prompt hardcoded (raccomandato)[/cyan]\n\n"
            "[dim]Il negative prompt hardcoded include: qualità bassa, sfocatura,\n"
            "anatomia sbagliata, mani deformi, watermark, ecc.[/dim]",
            style="yellow"
        ))

        custom_choice = Prompt.ask(
            "[yellow]Vuoi incollare un negative prompt personalizzato?[/yellow]",
            choices=["si", "no", "s", "n"],
            default="no"
        )
        custom_choice = custom_choice.lower() in ["si", "s"]

        if custom_choice:
            CUSTOM_NEGATIVE_PROMPT = input("\n🚫 Incolla qui il tuo negative prompt: ").strip()
            if CUSTOM_NEGATIVE_PROMPT:
                console.print(f"[green]✅ Negative prompt personalizzato impostato[/green]")
                console.print(f"[dim]{CUSTOM_NEGATIVE_PROMPT[:100]}{'...' if len(CUSTOM_NEGATIVE_PROMPT) > 100 else ''}[/dim]")
            else:
                console.print("[yellow]⚠️ Negative prompt vuoto, uso quello hardcoded[/yellow]")
                CUSTOM_NEGATIVE_PROMPT = None
        else:
            console.print("[green]✅ Uso negative prompt hardcoded[/green]")
            console.print(f"[dim]{DEFAULT_NEGATIVE_PROMPT[:100]}...[/dim]")
    else:
        console.print("[yellow]⚠️ Nessun negative prompt globale[/yellow]")

    console.print("\n[green]🚀 Configurazione completata![/green]\n")

# =========================================================
# SELEZIONE FILE TXT CON GUI (con fallback CLI)
# =========================================================
def select_prompt_file():
    """Apre dialog GUI per selezionare il file TXT con i prompt (con fallback CLI)"""

    # Prova prima con GUI
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)

        console.print("\n[cyan]📂 Apertura dialog per selezione file...[/cyan]")

        file_path = filedialog.askopenfilename(
            title="Seleziona file TXT con i prompt",
            filetypes=[("File di testo", "*.txt"), ("Tutti i file", "*.*")]
        )

        root.destroy()

        if not file_path:
            console.print("[red]❌ Nessun file selezionato[/red]")
            return None

        console.print(f"[green]✅ File selezionato: {file_path}[/green]")
        return file_path

    except Exception as e:
        # Fallback a input testuale se GUI non disponibile
        console.print(f"[yellow]⚠️ GUI non disponibile ({str(e)[:50]}...)[/yellow]")
        console.print("[cyan]📂 Inserisci il percorso del file TXT:[/cyan]")

        file_path = Prompt.ask("[cyan]Percorso file[/cyan]", default="prompts.txt")

        if not file_path:
            console.print("[red]❌ Nessun file specificato[/red]")
            return None

        # Verifica che il file esista
        if not os.path.exists(file_path):
            console.print(f"[red]❌ File non trovato: {file_path}[/red]")
            return None

        console.print(f"[green]✅ File selezionato: {file_path}[/green]")
        return file_path


def get_prompts_manual():
    """Permette all'utente di incollare i prompt manualmente invece di usare un file"""

    console.print("\n[cyan]✍️  Inserimento manuale prompt[/cyan]")

    # Chiedi quanti prompt vuole inserire
    num_prompts = IntPrompt.ask(
        "[yellow]Quanti prompt vuoi inserire?[/yellow]",
        default=1
    )

    if num_prompts < 1:
        console.print("[red]❌ Numero di prompt non valido[/red]")
        return None

    prompts = []
    console.print(f"\n[green]📝 Inserisci {num_prompts} prompt (uno alla volta):[/green]\n")

    # Raccogli i prompt uno alla volta
    for i in range(num_prompts):
        while True:
            prompt = Prompt.ask(f"[cyan]Prompt {i+1}/{num_prompts}[/cyan]").strip()

            if prompt:
                prompts.append(prompt)
                # Mostra preview del prompt inserito
                preview = prompt[:70] + "..." if len(prompt) > 70 else prompt
                console.print(f"[green]✅ Aggiunto: {preview}[/green]\n")
                break
            else:
                console.print("[red]⚠️ Il prompt non può essere vuoto, riprova[/red]")

    console.print(f"[green]✅ Inseriti {len(prompts)} prompt con successo![/green]\n")
    return prompts


def get_prompts_source():
    """Chiede all'utente se vuole usare un file o incollare i prompt manualmente"""

    console.print("\n[yellow]📋 Selezione modalità input prompt:[/yellow]")
    console.print("[cyan]1.[/cyan] Usa file TXT")
    console.print("[cyan]2.[/cyan] Incolla prompt manualmente")

    choice = Prompt.ask(
        "\n[yellow]Scegli modalità[/yellow]",
        choices=["1", "2"],
        default="1"
    )

    if choice == "1":
        # Usa il file
        prompt_file = select_prompt_file()
        if not prompt_file:
            return None, "file"
        return prompt_file, "file"
    else:
        # Incolla manualmente
        prompts = get_prompts_manual()
        if not prompts:
            return None, "manual"
        return prompts, "manual"

# =========================================================
# SISTEMA DI LOGGING COMPLETO
# =========================================================
def setup_comprehensive_logging():
    """Configura sistema di logging completo per diagnosi errori"""
    global VERBOSE_LOGGING
    log_filename = f"sd_batch_generation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    # Configurazione logging principale con gestione verbose
    handlers = [logging.FileHandler(log_filename, encoding='utf-8')]

    # Aggiungi handler console solo se verbose è abilitato
    if VERBOSE_LOGGING:
        handlers.append(logging.StreamHandler(sys.stdout))

    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        handlers=handlers
    )

    logger = logging.getLogger(__name__)
    logger.info("="*80)
    logger.info("INIZIO SESSIONE SD BATCH GENERATION")
    logger.info("="*80)
    logger.info(f"File di log: {log_filename}")
    logger.info(f"Timestamp avvio: {datetime.now().isoformat()}")
    logger.info(f"Python version: {sys.version}")
    logger.info(f"Working directory: {os.getcwd()}")

    return logger, log_filename

def log_function_entry(func_name, verbose=True, **kwargs):
    """Log entrata in una funzione con parametri - OTTIMIZZATO con controllo verbosità"""
    logger = logging.getLogger(__name__)
    if not verbose:
        # Log minimale per funzioni ripetitive
        logger.debug(f">>> {func_name}")
        return

    logger.info(f">>> ENTRATA FUNZIONE: {func_name}")
    for key, value in kwargs.items():
        # Maschera valori sensibili
        if 'token' in key.lower() or 'password' in key.lower():
            logger.info(f"    {key}: [MASCHERATO]")
        else:
            logger.info(f"    {key}: {str(value)[:200]}{'...' if len(str(value)) > 200 else ''}")

def log_function_exit(func_name, result=None, error=None, verbose=True):
    """Log uscita da una funzione con risultato o errore - OTTIMIZZATO con controllo verbosità"""
    logger = logging.getLogger(__name__)
    if error:
        logger.error(f"<<< USCITA FUNZIONE: {func_name} - ERRORE: {error}")
        logger.error(f"Traceback completo: {traceback.format_exc()}")
    else:
        if not verbose:
            # Log minimale per funzioni ripetitive
            logger.debug(f"<<< {func_name}")
            return

        logger.info(f"<<< USCITA FUNZIONE: {func_name} - SUCCESS")
        if result is not None:
            logger.info(f"    Risultato: {str(result)[:200]}{'...' if len(str(result)) > 200 else ''}")

def log_api_request(endpoint, payload=None, method="POST"):
    """Log dettagliato delle richieste API"""
    logger = logging.getLogger(__name__)
    logger.info(f">>> API REQUEST: {method} {endpoint}")
    if payload:
        # Crea una copia del payload senza dati sensibili
        safe_payload = payload.copy() if isinstance(payload, dict) else payload
        if isinstance(safe_payload, dict):
            # Limita dimensione del prompt per il log
            if 'prompt' in safe_payload and len(safe_payload['prompt']) > 100:
                safe_payload['prompt'] = safe_payload['prompt'][:100] + "..."
        logger.info(f"    Payload: {safe_payload}")
    logger.info(f"    Timestamp: {datetime.now().isoformat()}")

def log_api_response(endpoint, status_code, response_data=None, error=None):
    """Log dettagliato delle risposte API"""
    logger = logging.getLogger(__name__)
    logger.info(f"<<< API RESPONSE: {endpoint}")
    logger.info(f"    Status Code: {status_code}")
    logger.info(f"    Timestamp: {datetime.now().isoformat()}")

    if error:
        logger.error(f"    Errore: {error}")
    elif response_data:
        if isinstance(response_data, dict):
            # Log solo metadati, non i dati binari delle immagini
            safe_response = {}
            for key, value in response_data.items():
                if key == 'images' and isinstance(value, list):
                    safe_response[key] = f"[{len(value)} immagini generate]"
                else:
                    safe_response[key] = value
            logger.info(f"    Response: {safe_response}")
        else:
            logger.info(f"    Response Length: {len(str(response_data))}")

def log_system_info():
    """Log informazioni di sistema dettagliate"""
    logger = logging.getLogger(__name__)
    logger.info(">>> INFORMAZIONI SISTEMA")
    logger.info(f"    OS: {os.name} - {os.uname().sysname if hasattr(os, 'uname') else 'N/A'}")
    logger.info(f"    CPU Count: {os.cpu_count()}")
    logger.info(f"    Current Directory: {os.getcwd()}")
    logger.info(f"    Environment Variables relevanti:")
    for key in ['TEMP', 'TMP', 'HOME', 'USER', 'PATH']:
        if key in os.environ:
            logger.info(f"        {key}: {os.environ[key]}")

# Inizializza configurazione e logging globale
configure_logging_and_negative_prompt()
logger, log_filename = setup_comprehensive_logging()
log_system_info()

# =========================================================
# CONFIGURAZIONE E COSTANTI - OTTIMIZZATE PER SOCIAL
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

# Statistiche globali con tracking file temporanei
GLOBAL_STATS = {
    "total_prompts": 0,
    "total_images": 0,
    "completed_prompts": 0,
    "completed_images": 0,
    "generated_files": [],
    "dropbox_links": [],
    "start_time": None,
    "errors": [],
    "temp_files_created": [],  # NUOVO: traccia file temporanei sul server
    "last_gpu_stats": None,  # NUOVO: ultime statistiche GPU per display
    "last_gpu_update": 0,  # NUOVO: timestamp ultimo aggiornamento GPU
    "generation_start_time": None,  # NUOVO: timestamp inizio generazione effettiva
    "generation_end_time": None,  # NUOVO: timestamp fine generazione
    "speed_samples": [],  # NUOVO: campioni velocità per calcolo media mobile
    "last_speed_update": 0,  # NUOVO: timestamp ultimo calcolo velocità
    "timeout_count": 0,  # NUOVO: contatore timeout rilevati
    "timeout_alert_sent": False,  # NUOVO: flag per evitare spam email timeout
    "last_telegram_progress_percent": 0,  # NUOVO: ultimo % notificato via Telegram (immagini - non usato)
    "last_telegram_prompt_percent": 0  # NUOVO: ultimo % notificato via Telegram (prompt)
}

# =========================================================
# CACHE GLOBALI PER OTTIMIZZAZIONE
# =========================================================
_DROPBOX_TOKEN_CACHE = {"token": None, "last_update": 0}
_MODEL_CONFIG_CACHE = {"config": None, "loaded": False}
_API_LISTS_CACHE = {
    "models": None,
    "samplers": None,
    "upscalers": None,
    "vaes": None,
    "loras": None
}

# =========================================================
# KEYWORDS CATEGORIZZAZIONE MODELLI (ottimizzazione)
# =========================================================
MODEL_KEYWORDS = {
    "anime": ['anime', 'waifu', 'nai', 'anything', 'aom', 'anythingv',
              'counterfeit', 'orangemix', 'pastel', 'meinamix', 'chilloutmix'],
    "realistic": ['realistic', 'photo', 'portrait', 'real', 'chillout',
                  'deliberate', 'dreamshaper', 'revanimated', 'majicmix', 'epicrealism'],
    "artistic": ['artistic', 'paint', 'art', 'fantasy', 'dreamlike',
                 'midjourney', 'stable', 'openjourney', 'analog', 'vintedois']
}

# Configurazione Dropbox e API
DROPBOX_TOKEN_FILE = "TOKEN_DROPBOX.txt"
DROPBOX_REFRESH_FILE = "dropbox_tokens.txt"
CLIENT_ID = "do7jidmz2zxyy7e"
CLIENT_SECRET = "3ug53hclqhf4cde"
REDIRECT_URI = "https://localhost"
PROMPT_FILE = None  # Verrà selezionato tramite GUI
OUTPUT_DIR = "workspace/outputs"  # Directory temporanea per fallback
DROPBOX_FOLDER = "/RunPod_SD_Outputs"
SD_API_BASE = "https://5e4580i13jalfk-3000.proxy.runpod.net"

# Parametri di default OTTIMIZZATI per SOCIAL + RunPod stabilità
WIDTH = 1080              # Social format verticale
HEIGHT = 1350             # Perfetto per Instagram feed (4:5)
STEPS = 35
CFG_SCALE = 7.5
NUM_THREADS = 1          # OTTIMIZZATO: 1 prompt alla volta per stabilità RunPod
MAX_THREADS_IMAGES = 2   # OTTIMIZZATO: max 2 immagini parallele per prompt

# =========================================================
# CONFIGURAZIONE MONITORAGGIO GPU E COSTI
# =========================================================
GPU_MONITORING_ENABLED = False  # Monitoraggio GPU disabilitato
GMAIL_USER = "kaizen98@gmail.com"
GMAIL_APP_PASSWORD = "ybon djde gzmd trfq"
DESTINATION_EMAIL = "cavernicolococcoloso@gmail.com"
GPU_THRESHOLD = 5        # Considera GPU idle se < 5%
IDLE_DURATION = 60       # Secondi di idle prima di notificare
CHECK_INTERVAL = 10      # Controlla GPU ogni 10 secondi

# Configurazione costi RunPod
RUNPOD_COST_PER_HOUR = 0.59  # €/ora - Personalizza con il costo del tuo pod
COST_UPDATE_INTERVAL = 30    # Aggiorna costo nella dashboard ogni 30s

# Stima tempo generazione (personalizza in base al tuo pod)
ESTIMATED_SECONDS_PER_IMAGE = 10  # Tempo medio stimato per generare 1 immagine

# Timeout e Retry
SINGLE_IMAGE_TIMEOUT = 300  # 5 minuti - timeout per singola immagine
PROMPT_TIMEOUT = 900        # 15 minuti - timeout per intero prompt
MAX_RETRY_ATTEMPTS = 3      # Numero massimo di tentativi
RETRY_BACKOFF = [5, 15, 30] # Secondi di attesa tra retry (esponenziale)
TIMEOUT_ALERT_THRESHOLD = 5 # Numero timeout prima di inviare alert

# =========================================================
# CONFIGURAZIONE TELEGRAM BOT
# =========================================================
TELEGRAM_BOT_ENABLED = True  # Usa Telegram invece di email
TELEGRAM_BOT_TOKEN = None
TELEGRAM_CHAT_ID = None
TELEGRAM_BOT_TOKEN_FILE = "TELEGRAM_BOT_TOKEN.txt"
TELEGRAM_CHAT_ID_FILE = "TELEGRAM_CHAT_ID.txt"
TELEGRAM_PROGRESS_INTERVAL = 33  # Notifica ogni 33% progresso (basato su prompt)
TELEGRAM_BOT_INSTANCE = None  # Istanza bot globale

# =========================================================
# CONFIGURAZIONE RUNPOD
# =========================================================
RUNPOD_POD_ID = "5e4580i13jalfk"  # ID del tuo pod RunPod
RUNPOD_CONSOLE_URL = f"https://console.runpod.io/pods?id={RUNPOD_POD_ID}"

# =========================================================
# FUNZIONI MONITORAGGIO GPU
# =========================================================
def get_gpu_usage():
    """Ottiene l'uso GPU corrente"""
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits'],
            capture_output=True,
            text=True,
            timeout=5
        )
        return float(result.stdout.strip())
    except Exception as e:
        logger.debug(f"⚠️ Errore lettura GPU: {e}")
        return None

def get_gpu_stats():
    """Ottiene statistiche complete GPU (utilizzo, memoria, temperatura)"""
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu',
             '--format=csv,noheader,nounits'],
            capture_output=True,
            text=True,
            timeout=5
        )
        values = result.stdout.strip().split(', ')
        return {
            'usage': float(values[0]),
            'memory_used': int(values[1]),
            'memory_total': int(values[2]),
            'temperature': int(values[3])
        }
    except Exception as e:
        logger.debug(f"⚠️ Errore lettura stats GPU: {e}")
        return None

def format_gpu_stats(stats):
    """Formatta le statistiche GPU per il display"""
    if not stats:
        return ""

    memory_percent = (stats['memory_used'] / stats['memory_total'] * 100) if stats['memory_total'] > 0 else 0
    return (f"🖥️ GPU: {stats['usage']:.0f}% | "
            f"VRAM: {stats['memory_used']}MB/{stats['memory_total']}MB ({memory_percent:.0f}%) | "
            f"🌡️ {stats['temperature']}°C")

def calculate_current_cost():
    """
    Calcola costo corrente in base al tempo trascorso

    Returns:
        dict con {cost_eur, time_minutes, time_seconds, cost_per_image}
    """
    if not GLOBAL_STATS["start_time"]:
        return {
            'cost_eur': 0.0,
            'time_minutes': 0.0,
            'time_seconds': 0,
            'cost_per_image': 0.0,
            'cost_per_hour': RUNPOD_COST_PER_HOUR
        }

    # Calcola tempo trascorso
    elapsed_seconds = time.time() - GLOBAL_STATS["start_time"]
    elapsed_minutes = elapsed_seconds / 60
    elapsed_hours = elapsed_minutes / 60

    # Calcola costo
    cost_eur = elapsed_hours * RUNPOD_COST_PER_HOUR

    # Calcola costo per immagine
    if GLOBAL_STATS["completed_images"] > 0:
        cost_per_image = cost_eur / GLOBAL_STATS["completed_images"]
    else:
        cost_per_image = 0.0

    return {
        'cost_eur': cost_eur,
        'time_minutes': elapsed_minutes,
        'time_seconds': elapsed_seconds,
        'cost_per_image': cost_per_image,
        'cost_per_hour': RUNPOD_COST_PER_HOUR
    }

def format_cost_display(cost_data):
    """Formatta costi per display compatto"""
    return (f"💰 €{cost_data['cost_eur']:.3f} "
            f"({int(cost_data['time_minutes'])}m @ €{cost_data['cost_per_hour']:.2f}/h) | "
            f"€{cost_data['cost_per_image']:.4f}/img")

def estimate_session_stats(total_prompts, total_images):
    """
    Stima statistiche della sessione PRIMA di iniziare

    Args:
        total_prompts: Numero totale di prompt da processare
        total_images: Numero totale di immagini da generare

    Returns:
        dict con stime tempo e costi
    """
    # Stima tempo totale
    estimated_seconds = total_images * ESTIMATED_SECONDS_PER_IMAGE
    estimated_minutes = estimated_seconds / 60
    estimated_hours = estimated_minutes / 60

    # Formatta tempo stimato
    if estimated_hours >= 1:
        hours = int(estimated_hours)
        mins = int((estimated_hours - hours) * 60)
        time_formatted = f"{hours}h {mins}m"
    else:
        time_formatted = f"{int(estimated_minutes)}m"

    # Stima costi
    estimated_cost = estimated_hours * RUNPOD_COST_PER_HOUR
    estimated_cost_per_image = estimated_cost / total_images if total_images > 0 else 0

    return {
        'total_prompts': total_prompts,
        'total_images': total_images,
        'estimated_seconds': estimated_seconds,
        'estimated_minutes': estimated_minutes,
        'estimated_hours': estimated_hours,
        'time_formatted': time_formatted,
        'estimated_cost': estimated_cost,
        'cost_per_image': estimated_cost_per_image,
        'cost_per_hour': RUNPOD_COST_PER_HOUR
    }

def show_preflight_check_and_confirm(df):
    """
    Mostra pre-flight check e chiede conferma prima di iniziare

    Args:
        df: DataFrame con i prompt da processare

    Returns:
        bool: True se l'utente conferma, False altrimenti
    """
    console.print("\n" + "="*80)
    console.print(Panel(
        "[bold cyan]🚀 PRE-FLIGHT CHECK[/bold cyan]\n\n"
        "[yellow]Verifica configurazione prima di iniziare la generazione[/yellow]",
        title="[blue]Controllo Pre-Avvio[/blue]",
        style="blue"
    ))

    # Calcola statistiche dal CSV
    total_prompts = len(df)
    total_images = df['num_images'].sum()

    # Valida CSV
    validation_table = Table(title="📋 Validazione CSV", show_header=True, header_style="bold cyan")
    validation_table.add_column("Check", style="cyan", width=30)
    validation_table.add_column("Risultato", style="green", width=40)

    validation_table.add_row("✅ File CSV", f"{total_prompts} prompt trovati")
    validation_table.add_row("✅ Immagini totali", f"{total_images} immagini da generare")

    # Verifica colonne obbligatorie
    required_cols = ['prompt', 'num_images', 'seed']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        validation_table.add_row("❌ Colonne mancanti", f"{', '.join(missing_cols)}", style="red")
        console.print(validation_table)
        console.print("[red]Errore: CSV non valido![/red]\n")
        return False
    else:
        validation_table.add_row("✅ Colonne CSV", "Tutte presenti")

    # Verifica prompt vuoti
    empty_prompts = df['prompt'].isna().sum() + (df['prompt'] == '').sum()
    if empty_prompts > 0:
        validation_table.add_row("⚠️ Prompt vuoti", f"{empty_prompts} prompt da correggere", style="yellow")
    else:
        validation_table.add_row("✅ Prompt", "Tutti validi")

    console.print(validation_table)

    # Stima sessione
    stats = estimate_session_stats(total_prompts, total_images)

    estimate_table = Table(title="📊 Stima Sessione", show_header=True, header_style="bold yellow")
    estimate_table.add_column("Metrica", style="cyan", width=30)
    estimate_table.add_column("Valore Stimato", style="yellow", width=40)

    estimate_table.add_row("⏱️ Tempo stimato", stats['time_formatted'])
    estimate_table.add_row("💰 Costo stimato", f"€{stats['estimated_cost']:.3f}")
    estimate_table.add_row("📈 Costo/immagine", f"€{stats['cost_per_image']:.4f}")
    estimate_table.add_row("🔧 Tariffa pod", f"€{stats['cost_per_hour']:.2f}/ora")
    estimate_table.add_row("📊 Velocità stimata", f"{ESTIMATED_SECONDS_PER_IMAGE}s/immagine")

    console.print(estimate_table)

    # Warning se sessione lunga/costosa
    if stats['estimated_hours'] > 2:
        console.print(Panel(
            f"[yellow]⚠️ ATTENZIONE: Sessione lunga stimata ({stats['time_formatted']})[/yellow]\n"
            f"[dim]Assicurati che il pod RunPod sia stabile per questo periodo[/dim]",
            style="yellow"
        ))

    if stats['estimated_cost'] > 1.0:
        console.print(Panel(
            f"[yellow]⚠️ ATTENZIONE: Costo stimato elevato (€{stats['estimated_cost']:.2f})[/yellow]\n"
            f"[dim]Verifica che la stima sia corretta prima di procedere[/dim]",
            style="yellow"
        ))

    # Chiedi conferma
    console.print("\n" + "-"*80)
    confirm = Confirm.ask(
        "\n[bold cyan]Vuoi procedere con la generazione?[/bold cyan]",
        default=True
    )

    if confirm:
        console.print("[green]✅ Confermato! Avvio generazione...[/green]\n")
        return True
    else:
        console.print("[yellow]❌ Operazione annullata dall'utente[/yellow]\n")
        return False

def calculate_speed_and_eta():
    """
    Calcola velocità corrente e ETA basato su media mobile

    Returns:
        dict con {speed_current, speed_avg, eta_minutes, eta_seconds}
    """
    if not GLOBAL_STATS["start_time"] or GLOBAL_STATS["completed_images"] == 0:
        return {
            'speed_current': 0.0,
            'speed_avg': 0.0,
            'eta_minutes': 0,
            'eta_seconds': 0,
            'eta_formatted': "Calcolando..."
        }

    current_time = time.time()
    elapsed_seconds = current_time - GLOBAL_STATS["start_time"]

    # Velocità media totale (img/min)
    speed_avg = (GLOBAL_STATS["completed_images"] / elapsed_seconds) * 60 if elapsed_seconds > 0 else 0

    # Velocità corrente (media mobile ultimi 10 campioni)
    # Aggiungi campione corrente ogni 30s
    if current_time - GLOBAL_STATS["last_speed_update"] >= 30:
        GLOBAL_STATS["speed_samples"].append({
            'time': current_time,
            'images': GLOBAL_STATS["completed_images"]
        })
        GLOBAL_STATS["last_speed_update"] = current_time

        # Mantieni solo ultimi 10 campioni (5 minuti di storia con update ogni 30s)
        if len(GLOBAL_STATS["speed_samples"]) > 10:
            GLOBAL_STATS["speed_samples"].pop(0)

    # Calcola velocità corrente da campioni
    if len(GLOBAL_STATS["speed_samples"]) >= 2:
        first_sample = GLOBAL_STATS["speed_samples"][0]
        last_sample = GLOBAL_STATS["speed_samples"][-1]

        time_diff = last_sample['time'] - first_sample['time']
        images_diff = last_sample['images'] - first_sample['images']

        speed_current = (images_diff / time_diff) * 60 if time_diff > 0 else speed_avg
    else:
        speed_current = speed_avg

    # Calcola ETA basato su velocità corrente (più accurato)
    remaining_images = GLOBAL_STATS["total_images"] - GLOBAL_STATS["completed_images"]

    if speed_current > 0:
        eta_minutes_float = remaining_images / speed_current
        eta_seconds = int(eta_minutes_float * 60)
        eta_minutes = int(eta_minutes_float)

        # Formatta ETA
        if eta_minutes >= 60:
            hours = eta_minutes // 60
            mins = eta_minutes % 60
            eta_formatted = f"{hours}h {mins}m"
        else:
            eta_formatted = f"{eta_minutes}m"
    else:
        eta_seconds = 0
        eta_minutes = 0
        eta_formatted = "Calcolando..."

    return {
        'speed_current': speed_current,
        'speed_avg': speed_avg,
        'eta_minutes': eta_minutes,
        'eta_seconds': eta_seconds,
        'eta_formatted': eta_formatted
    }

def check_timeout_alert():
    """
    Controlla se troppi timeout e invia alert via Telegram/Email
    Invia solo una volta per evitare spam
    """
    if GLOBAL_STATS["timeout_count"] >= TIMEOUT_ALERT_THRESHOLD and not GLOBAL_STATS["timeout_alert_sent"]:
        GLOBAL_STATS["timeout_alert_sent"] = True

        details = f"""Rilevati *{GLOBAL_STATS['timeout_count']} timeout* durante la generazione.

*Possibili cause:*
• RunPod sovraccarico o lento
• Problemi di connessione
• Prompt troppo complessi
• GPU insufficiente

*Azioni consigliate:*
1. Controlla stato pod RunPod
2. Verifica connessione di rete
3. Riduci complessità prompts
4. Considera riavvio pod

*Statistiche:*
• Timeout: {GLOBAL_STATS['timeout_count']}
• Errori: {len(GLOBAL_STATS['errors'])}
• Completate: {GLOBAL_STATS['completed_images']}/{GLOBAL_STATS['total_images']}

_{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}_"""

        # Usa Telegram con fallback a email
        if TELEGRAM_BOT_ENABLED and TELEGRAM_BOT_INSTANCE:
            send_telegram_alert('timeout', details)
        else:
            # Fallback a email (versione senza markdown)
            email_message = details.replace('*', '').replace('_', '').replace('•', '-')
            send_email("RunPod - ALERT Timeout Multipli", email_message)
        console.print(f"[red]⚠️  ALERT: {GLOBAL_STATS['timeout_count']} timeout rilevati - email inviata[/red]")
        logger.warning(f"Timeout alert triggered: {GLOBAL_STATS['timeout_count']} timeout")

# =========================================================
# FUNZIONI TELEGRAM BOT
# =========================================================

def load_telegram_config():
    """Carica configurazione Telegram Bot"""
    global TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, TELEGRAM_BOT_INSTANCE

    if not TELEGRAM_BOT_ENABLED or not TELEGRAM_AVAILABLE:
        return False

    # Carica token
    if os.path.exists(TELEGRAM_BOT_TOKEN_FILE):
        try:
            with open(TELEGRAM_BOT_TOKEN_FILE, 'r', encoding='utf-8') as f:
                TELEGRAM_BOT_TOKEN = f.read().strip()
        except Exception as e:
            logger.error(f"Errore lettura token Telegram: {e}")
            return False
    else:
        console.print(Panel(
            "[bold yellow]Telegram Bot Non Configurato[/bold yellow]\n\n"
            "[cyan]Per abilitare notifiche Telegram:[/cyan]\n\n"
            "1. Apri Telegram, cerca @BotFather\n"
            "2. Invia /newbot e segui le istruzioni\n"
            "3. Copia il token che ti viene dato\n"
            f"4. Salvalo in un file: [green]{TELEGRAM_BOT_TOKEN_FILE}[/green]\n"
            "5. Avvia il bot e invia /start\n\n"
            "[dim]Lo script rileverà automaticamente il tuo Chat ID[/dim]",
            title="[yellow]Setup Telegram Bot[/yellow]",
            style="yellow"
        ))
        return False

    # Carica Chat ID (opzionale, viene rilevato automaticamente)
    if os.path.exists(TELEGRAM_CHAT_ID_FILE):
        try:
            with open(TELEGRAM_CHAT_ID_FILE, 'r', encoding='utf-8') as f:
                TELEGRAM_CHAT_ID = f.read().strip()
        except:
            pass

    # Inizializza bot
    try:
        TELEGRAM_BOT_INSTANCE = Bot(token=TELEGRAM_BOT_TOKEN)
        # Test connessione
        bot_info = TELEGRAM_BOT_INSTANCE.get_me()
        logger.info(f"Telegram Bot connesso: @{bot_info.username}")
        console.print(f"[green]✅ Telegram Bot connesso: @{bot_info.username}[/green]")
        return True
    except Exception as e:
        logger.error(f"Errore connessione Telegram Bot: {e}")
        console.print(f"[red]❌ Errore Telegram Bot: {e}[/red]")
        return False

def send_telegram(message, parse_mode='Markdown'):
    """
    Invia messaggio via Telegram Bot

    Args:
        message: Testo del messaggio (supporta Markdown)
        parse_mode: 'Markdown' o 'HTML'

    Returns:
        bool: True se successo
    """
    global TELEGRAM_CHAT_ID

    if not TELEGRAM_BOT_ENABLED or not TELEGRAM_BOT_INSTANCE:
        return False

    try:
        # Se non abbiamo Chat ID, prova a recuperarlo dagli updates
        if not TELEGRAM_CHAT_ID:
            updates = TELEGRAM_BOT_INSTANCE.get_updates(limit=1)
            if updates:
                TELEGRAM_CHAT_ID = str(updates[0].effective_chat.id)
                # Salva per il futuro
                try:
                    with open(TELEGRAM_CHAT_ID_FILE, 'w', encoding='utf-8') as f:
                        f.write(TELEGRAM_CHAT_ID)
                    logger.info(f"Chat ID rilevato e salvato: {TELEGRAM_CHAT_ID}")
                except:
                    pass

        if not TELEGRAM_CHAT_ID:
            logger.warning("Nessun Chat ID disponibile. Avvia il bot e invia /start")
            return False

        # Invia messaggio
        TELEGRAM_BOT_INSTANCE.send_message(
            chat_id=TELEGRAM_CHAT_ID,
            text=message,
            parse_mode=parse_mode
        )

        logger.debug(f"Telegram messaggio inviato: {message[:50]}...")
        return True

    except TelegramError as e:
        logger.error(f"Errore Telegram: {e}")
        return False
    except Exception as e:
        logger.error(f"Errore invio Telegram: {e}")
        return False

def send_telegram_progress(percent, completed_prompts, total_prompts, completed_images, total_images, eta_str, cost):
    """Invia notifica progresso formattata basata su prompt completati"""
    message = f"""🎨 *Progresso: {percent:.0f}%*

📝 {completed_prompts}/{total_prompts} prompt completati
📊 {completed_images}/{total_images} immagini generate
⏱️ ETA: {eta_str}
💰 €{cost:.3f} spesi

_Generazione in corso..._"""

    send_telegram(message)

def send_telegram_alert(alert_type, details):
    """Invia alert formattato"""
    icons = {
        'timeout': '⚠️',
        'cost': '💰',
        'error': '❌',
        'complete': '✅'
    }

    icon = icons.get(alert_type, '📢')
    message = f"""{icon} *ALERT: {alert_type.upper()}*

{details}"""

    send_telegram(message)

def send_telegram_preflight(estimate_data):
    """
    Invia messaggio Telegram con stima iniziale tempi e costi

    Args:
        estimate_data: dict con stime da estimate_session_stats()
    """
    if not TELEGRAM_BOT_ENABLED or not TELEGRAM_BOT_INSTANCE:
        return False

    message = f"""🚀 *Generazione Avviata*

📋 *Configurazione*
• {estimate_data['total_prompts']} prompt
• {estimate_data['total_images']} immagini totali

⏱️ *Stima Tempo*
• Durata: ~{estimate_data['time_formatted']}
• Velocità: {ESTIMATED_SECONDS_PER_IMAGE}s/img

💰 *Stima Costi*
• Totale: €{estimate_data['estimated_cost']:.3f}
• Per immagine: €{estimate_data['cost_per_image']:.4f}
• Tariffa: €{estimate_data['cost_per_hour']:.2f}/ora

_Inizializzazione in corso..._"""

    return send_telegram(message)

def send_telegram_prompt_complete(prompt_number, total_prompts, num_images, successful_images, errors, time_taken):
    """
    Invia messaggio Telegram quando un prompt completa tutte le sue ripetizioni

    Args:
        prompt_number: Numero del prompt completato
        total_prompts: Totale prompt nella sessione
        num_images: Numero immagini richieste per questo prompt
        successful_images: Numero immagini generate con successo
        errors: Lista errori (se presenti)
        time_taken: Tempo impiegato in secondi
    """
    if not TELEGRAM_BOT_ENABLED or not TELEGRAM_BOT_INSTANCE:
        return False

    # Formatta tempo
    if time_taken >= 60:
        mins = int(time_taken / 60)
        secs = int(time_taken % 60)
        time_str = f"{mins}m {secs}s"
    else:
        time_str = f"{int(time_taken)}s"

    # Calcola success rate
    success_rate = (successful_images / num_images * 100) if num_images > 0 else 0

    # Emoji status
    if success_rate == 100:
        status_emoji = "✅"
    elif success_rate >= 50:
        status_emoji = "⚠️"
    else:
        status_emoji = "❌"

    message = f"""{status_emoji} *Prompt {prompt_number}/{total_prompts} Completato*

📊 *Risultati*
• {successful_images}/{num_images} immagini generate
• Success rate: {success_rate:.0f}%
• Tempo: {time_str}"""

    if errors:
        message += f"\n• ⚠️ {len(errors)} errori"

    # Aggiungi stats globali
    message += f"""

📈 *Progresso Totale*
• {GLOBAL_STATS['completed_prompts']}/{GLOBAL_STATS['total_prompts']} prompt
• {GLOBAL_STATS['completed_images']}/{GLOBAL_STATS['total_images']} immagini"""

    return send_telegram(message)

def send_telegram_final_summary(stats_summary):
    """
    Invia riepilogo finale completo con link RunPod

    Args:
        stats_summary: dict con tutte le statistiche finali
    """
    if not TELEGRAM_BOT_ENABLED or not TELEGRAM_BOT_INSTANCE:
        return False

    # Calcola success rate
    success_rate = (stats_summary['completed_images'] / stats_summary['total_images'] * 100) if stats_summary['total_images'] > 0 else 0

    message = f"""✅ *GENERAZIONE COMPLETATA*

📊 *Risultati Finali*
• {stats_summary['completed_prompts']}/{stats_summary['total_prompts']} prompt processati
• {stats_summary['completed_images']}/{stats_summary['total_images']} immagini generate
• Success rate: {success_rate:.1f}%"""

    if stats_summary['errors'] > 0:
        message += f"\n• ⚠️ {stats_summary['errors']} errori"

    message += f"""

⏱️ *Performance*
• Tempo totale: {stats_summary['time_total']}
• Media per immagine: {stats_summary['time_per_image']}
• Velocità: {stats_summary['speed_avg']:.1f} img/min"""

    if 'timeout_count' in stats_summary and stats_summary['timeout_count'] > 0:
        message += f"\n• ⚠️ {stats_summary['timeout_count']} timeout rilevati"

    message += f"""

💰 *Costi Finali*
• Totale: €{stats_summary['cost_total']:.3f}
• Per immagine: €{stats_summary['cost_per_image']:.4f}

📦 *Output*
• {stats_summary['zip_files']} file ZIP su Dropbox"""

    # Aggiungi link RunPod per chiusura rapida
    message += f"""

🔴 *IMPORTANTE: Ferma il Pod!*
[Clicca qui per chiudere il pod RunPod]({RUNPOD_CONSOLE_URL})"""

    return send_telegram(message)

# =========================================================
# FUNZIONI EMAIL (COMMENTATE - USA TELEGRAM)
# =========================================================

def send_email(subject, message):
    """
    Invia email via Gmail
    COMMENTATO: Ora usiamo Telegram Bot
    """
    # Se Telegram non è disponibile, usa email come fallback
    if not TELEGRAM_BOT_ENABLED or not TELEGRAM_BOT_INSTANCE:
        try:
            msg = MIMEMultipart()
            msg['From'] = GMAIL_USER
            msg['To'] = DESTINATION_EMAIL
            msg['Subject'] = subject

            body = MIMEText(message, 'plain')
            msg.attach(body)

            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
                server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
                server.send_message(msg)

            logger.info(f"✅ Email inviata (fallback): {subject}")
            return True
        except Exception as e:
            logger.error(f"❌ Errore invio email: {e}")
            return False
    else:
        # Usa Telegram invece di email
        telegram_message = f"*{subject}*\n\n{message}"
        return send_telegram(telegram_message)

def monitor_gpu_background():
    """Monitora GPU in background e invia notifica Telegram/Email quando idle"""
    logger.info("🔍 Thread monitoraggio GPU avviato in background")
    idle_start_time = None

    while True:
        gpu_usage = get_gpu_usage()

        if gpu_usage is None:
            time.sleep(CHECK_INTERVAL)
            continue

        logger.info(f"📊 GPU Usage: {gpu_usage}%")

        if gpu_usage < GPU_THRESHOLD:
            if idle_start_time is None:
                idle_start_time = time.time()
                logger.info(f"⏳ GPU idle rilevata (< {GPU_THRESHOLD}%)")
            else:
                idle_duration = time.time() - idle_start_time
                remaining = IDLE_DURATION - idle_duration

                if remaining > 0:
                    logger.debug(f"⏳ GPU idle da {int(idle_duration)}s (ancora {int(remaining)}s...)")
                else:
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    logger.info(f"🎉 GPU idle per {int(idle_duration)}s - invio notifica!")
                    send_email(
                        subject="✅ RunPod - Generazione Completata",
                        message=f"""🔥 GENERAZIONE COMPLETATA!

⏰ Orario: {timestamp}
📊 GPU idle da: {int(idle_duration)} secondi
🖼️ Pod: Immagini Social

Il tuo processo è terminato. Puoi disconnettere il pod."""
                    )
                    break
        else:
            if idle_start_time is not None:
                logger.debug(f"🔥 GPU attiva di nuovo ({gpu_usage}%)")
            idle_start_time = None

        time.sleep(CHECK_INTERVAL)

    logger.info("🎉 Monitoraggio GPU completato!")

# =========================================================
# FUNZIONI RICH CLI AVANZATE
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
    header_text.append("NuovoGeneratoreSocial ", style="bold cyan")
    header_text.append("v4.0", style="bold green")

    console.print(Panel(
        Align.center(header_text),
        title="[bold magenta]Generatore Batch SD Unificato per Social Media[/bold magenta]",
        subtitle="[italic]Sistema completo: Retry automatici + Cloud-first + Tracking avanzato[/italic]",
        style="bright_blue"
    ))
    console.print()

def choose_from_list_rich(options, name, default_idx=0, style="cyan"):
    """Selezione stilizzata da lista con Rich - VERSIONE AVANZATA"""
    table = Table(title=f"[bold {style}]🔧 {name} disponibili[/bold {style}]", show_header=True, header_style="bold white")
    table.add_column("#", justify="center", style="bold white", width=4)
    table.add_column("Opzione", justify="left", style="white", min_width=30)
    table.add_column("Stato", justify="center", width=15)
    table.add_column("Info", justify="left", style="dim", width=20)

    for idx, val in enumerate(options):
        status = "[bold green]✓ DEFAULT[/bold green]" if idx == default_idx else ""

        # Aggiungi info extra per alcune opzioni
        info = ""
        if "RACCOMANDATO" in val:
            info = "[yellow]JSON Config[/yellow]"
        elif name == "Scheduler" and any(s in val.lower() for s in ["euler", "ddim"]):
            info = "[green]Stabile[/green]"
        elif name == "Modelli" and len(val) > 40:
            info = "[blue]Lungo[/blue]"

        table.add_row(str(idx+1), val[:60] + ("..." if len(val) > 60 else ""), status, info)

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
# GESTIONE CONFIGURAZIONE JSON (dall'originale)
# =========================================================
def load_model_config():
    """Carica configurazione JSON con fallback sicuro - OTTIMIZZATO con cache"""
    global _MODEL_CONFIG_CACHE

    # Usa cache se già caricata
    if _MODEL_CONFIG_CACHE["loaded"]:
        return _MODEL_CONFIG_CACHE["config"]

    try:
        with open("model_config.json", "r", encoding="utf-8") as f:
            config = json.load(f)
            rich_print_success("✅ Configurazione JSON caricata")
            _MODEL_CONFIG_CACHE["config"] = config
            _MODEL_CONFIG_CACHE["loaded"] = True
            return config
    except FileNotFoundError:
        rich_print_warning("📄 File model_config.json non trovato - uso categorizzazione automatica")
        _MODEL_CONFIG_CACHE["config"] = {}
        _MODEL_CONFIG_CACHE["loaded"] = True
        return {}
    except json.JSONDecodeError as e:
        rich_print_error(f"❌ Errore parsing JSON: {e} - uso categorizzazione automatica")
        _MODEL_CONFIG_CACHE["config"] = {}
        _MODEL_CONFIG_CACHE["loaded"] = True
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
    """Categorizzazione automatica basata su keywords - OTTIMIZZATO usa costanti globali"""
    model_lower = model_name.lower()

    # Usa keywords dalle costanti globali invece di ridefinirle
    anime_score = sum(1 for kw in MODEL_KEYWORDS["anime"] if kw in model_lower)
    realistic_score = sum(1 for kw in MODEL_KEYWORDS["realistic"] if kw in model_lower)
    artistic_score = sum(1 for kw in MODEL_KEYWORDS["artistic"] if kw in model_lower)

    if anime_score > realistic_score and anime_score > artistic_score:
        return 'anime'
    elif realistic_score > anime_score and realistic_score > artistic_score:
        return 'realistic'
    elif artistic_score > 0:
        return 'artistic'
    else:
        return 'general'

# =========================================================
# API SD DINAMICHE + HEALTH CHECK + RETRY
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
            log_function_exit("test_sd_api", error=f"Status code: {r.status_code}, Response: {r.text[:200]}")
            return False
    except Exception as e:
        rich_print_error(f"Errore connessione SD: {e}")
        log_function_exit("test_sd_api", error=str(e))
        return False

def check_server_health(max_wait_minutes=10):
    """NUOVO: Verifica salute del server RunPod con attesa intelligente"""
    log_function_entry("check_server_health", max_wait_minutes=max_wait_minutes)

    console.print("\n[yellow]🏥 Verifica salute server RunPod...[/yellow]")
    logger.info(">>> Inizio verifica salute server RunPod")

    for attempt in range(max_wait_minutes):
        try:
            # Test leggero per non sovraccaricare il server
            test_payload = {
                "prompt": "health_check",
                "steps": 1,
                "width": 512,
                "height": 512,
                "cfg_scale": 1.0
            }

            logger.info(f"Tentativo health check {attempt + 1}/{max_wait_minutes}")
            log_api_request(f"{SD_API_BASE}/sdapi/v1/txt2img", test_payload)

            r = requests.post(f"{SD_API_BASE}/sdapi/v1/txt2img",
                            json=test_payload, timeout=30)

            log_api_response(f"{SD_API_BASE}/sdapi/v1/txt2img", r.status_code)

            if r.status_code == 200:
                console.print("[green]✅ Server RunPod operativo e pronto[/green]")
                logger.info("Server RunPod operativo")
                log_function_exit("check_server_health", result=True)
                return True

            elif r.status_code in [502, 503, 504, 524]:
                # Server temporaneamente non disponibile
                console.print(f"[yellow]⏳ Server temporaneamente non disponibile "
                            f"(HTTP {r.status_code}), attendo 1 minuto... "
                            f"({attempt + 1}/{max_wait_minutes})[/yellow]")
                logger.warning(f"Server non pronto (status {r.status_code}), attesa...")

                if attempt < max_wait_minutes - 1:
                    time.sleep(60)  # Attende 1 minuto
                    continue
                else:
                    error_msg = f"Server non disponibile dopo {max_wait_minutes} minuti di attesa"
                    console.print(f"[red]❌ {error_msg}[/red]")
                    log_function_exit("check_server_health", error=error_msg)
                    return False

            else:
                # Errore non gestibile
                error_msg = f"Errore server non gestibile: HTTP {r.status_code}"
                console.print(f"[red]❌ {error_msg}[/red]")
                logger.error(f"Errore server non gestibile: {r.status_code} - {r.text[:200]}")
                log_function_exit("check_server_health", error=error_msg)
                return False

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            console.print(f"[yellow]⏳ Problema di connessione, attendo 1 minuto... "
                        f"({attempt + 1}/{max_wait_minutes})[/yellow]")
            logger.warning(f"Test connessione fallito (tentativo {attempt + 1}): {e}")

            if attempt < max_wait_minutes - 1:
                time.sleep(60)
            else:
                error_msg = f"Server non raggiungibile dopo {max_wait_minutes} minuti"
                console.print(f"[red]❌ {error_msg}[/red]")
                log_function_exit("check_server_health", error=error_msg)
                return False

        except Exception as e:
            logger.error(f"Errore imprevisto durante health check: {e}")
            console.print(f"[red]❌ Errore imprevisto: {e}[/red]")
            log_function_exit("check_server_health", error=str(e))
            return False

    # Questo non dovrebbe mai essere raggiunto
    error_msg = "Health check esaurito senza risultato"
    log_function_exit("check_server_health", error=error_msg)
    return False

def comprehensive_sd_check():
    """Controllo completo con fallback intelligente"""
    log_function_entry("comprehensive_sd_check")

    console.print("\n[yellow]🔍 Controllo configurazione SD completa...[/yellow]\n")

    checks = {
        "models": {"status": False, "count": 0, "data": [], "fallback": []},
        "samplers": {"status": False, "count": 0, "data": [], "fallback": ["Euler", "Euler a", "DDIM", "DPM++ 2M"]},
        "upscalers": {"status": False, "count": 0, "data": [], "fallback": ["None", "R-ESRGAN 4x+", "LDSR"]},
        "vaes": {"status": False, "count": 0, "data": [], "fallback": ["auto", "vae-ft-mse-840000-ema-pruned.ckpt"]},
        "loras": {"status": False, "count": 0, "data": [], "fallback": ["none", "add_detail", "perfecteyes"]}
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
        logger.info(f">>> Controllo componente: {component}")
        try:
            data = func()
            logger.info(f"    Dati ricevuti da API: {len(data) if data else 0} elementi")
            if data and len(data) > 0:
                checks[component]["status"] = True
                checks[component]["count"] = len(data)
                checks[component]["data"] = data[:5]  # Prime 5 per display
                rich_print_success(f"✅ {component.title()}: {len(data)} disponibili")
                logger.info(f"    SUCCESS: {component} - {len(data)} elementi disponibili")
            else:
                raise ValueError("Lista vuota")
        except Exception as e:
            logger.warning(f"    FALLBACK: {component} API fallita: {e}")
            rich_print_warning(f"⚠️ {component.title()} API fallita - uso fallback")
            fallback = checks[component]["fallback"]
            checks[component]["data"] = fallback
            checks[component]["count"] = len(fallback)
            checks[component]["status"] = True if fallback else False
            logger.info(f"    Usando fallback: {fallback}")

    successful_checks = sum(1 for check in checks.values() if check["status"])
    total_checks = len(checks)

    console.print()
    logger.info(f"Riepilogo controlli: {successful_checks}/{total_checks} riusciti")
    if successful_checks >= 2:  # Serve almeno models + samplers
        status_msg = "completi" if successful_checks == total_checks else "parziali"
        rich_print_success(f"🎉 Controlli {status_msg} ({successful_checks}/{total_checks})")
        log_function_exit("comprehensive_sd_check", result=f"SUCCESS: {successful_checks}/{total_checks}")
        return True, checks
    else:
        rich_print_error(f"❌ Troppi controlli falliti ({successful_checks}/{total_checks})")
        log_function_exit("comprehensive_sd_check", error=f"Controlli insufficienti: {successful_checks}/{total_checks}")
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
        log_api_response(endpoint, getattr(r, 'status_code', 0) if 'r' in locals() else 0, error=str(e))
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
# AUTORIZZAZIONE DROPBOX (dall'originale)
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

    open_browser = Prompt.ask(
        "\nVuoi aprire automaticamente il browser?",
        choices=["si", "no", "s", "n"],
        default="si"
    )
    if open_browser.lower() in ["si", "s"]:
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
    except:
        return False

def refresh_dropbox_token():
    """Genera un nuovo access token usando il refresh token"""
    if not os.path.exists(DROPBOX_REFRESH_FILE):
        raise FileNotFoundError(f"❌ File {DROPBOX_REFRESH_FILE} non trovato. Configurazione refresh necessaria.")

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

def load_dropbox_token(force_reload=False):
    """Carica token con gestione automatica refresh - OTTIMIZZATO con cache"""
    global _DROPBOX_TOKEN_CACHE

    # Usa cache se disponibile e non forzato reload (max 5 minuti)
    if not force_reload and _DROPBOX_TOKEN_CACHE["token"] and (time.time() - _DROPBOX_TOKEN_CACHE["last_update"] < 300):
        return _DROPBOX_TOKEN_CACHE["token"]

    if os.path.exists(DROPBOX_TOKEN_FILE):
        with open(DROPBOX_TOKEN_FILE, "r", encoding="utf-8") as f:
            token = f.read().strip()

        if token and test_token_validity(token):
            # Aggiorna cache
            _DROPBOX_TOKEN_CACHE["token"] = token
            _DROPBOX_TOKEN_CACHE["last_update"] = time.time()
            return token
        else:
            rich_print_warning("⚠️ Token scaduto, tentativo refresh automatico...")

            # Prova refresh automatico
            try:
                new_token = refresh_dropbox_token()
                # Aggiorna cache con nuovo token
                _DROPBOX_TOKEN_CACHE["token"] = new_token
                _DROPBOX_TOKEN_CACHE["last_update"] = time.time()
                return new_token
            except Exception as e:
                rich_print_error(f"❌ Refresh fallito: {e}")
                rich_print_warning("Richiedo nuova autorizzazione...")

    rich_print_warning("⚠️ Nessun token valido trovato. Configurazione necessaria.")
    new_token = first_time_authorization()
    # Aggiorna cache
    _DROPBOX_TOKEN_CACHE["token"] = new_token
    _DROPBOX_TOKEN_CACHE["last_update"] = time.time()
    return new_token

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
# SELEZIONE COMPONENTI UNIFICATA - INTERFACCIA AVANZATA
# =========================================================
def choose_model():
    """Selezione modello con sistema ibrido JSON + categorizzazione + interfaccia avanzata"""
    models = list_models()
    if not models:
        rich_print_error("❌ Nessun modello disponibile")
        return None, None, {}

    model_config = load_model_config()

    # INTERFACCIA RICH AVANZATA con tabelle stilizzate
    table = Table(title="[bold cyan]🤖 Modelli AI Disponibili[/bold cyan]", show_header=True, header_style="bold white")
    table.add_column("#", justify="center", style="bold white", width=4)
    table.add_column("Nome Modello", justify="left", style="white", min_width=25)
    table.add_column("Config", justify="center", width=15)
    table.add_column("Categoria", justify="center", width=12)
    table.add_column("Strategia", justify="left", width=25)

    model_info = {}

    for idx, model in enumerate(models):
        config_name, config_data = match_model_to_config(model, model_config)
        category = categorize_model(model)
        model_info[model] = (config_name, config_data, category)

        if config_name:
            config_display = f"[green]✓ {config_name[:10]}[/green]"
            strategy_display = "[blue]JSON Personalizzate[/blue]"
        else:
            config_display = f"[yellow]~ Auto[/yellow]"
            strategy_display = f"[cyan]Categoria: {category}[/cyan]"

        # Categoria con colori
        category_colored = {
            'anime': '[magenta]Anime[/magenta]',
            'realistic': '[green]Realistic[/green]',
            'artistic': '[blue]Artistic[/blue]',
            'general': '[yellow]General[/yellow]'
        }.get(category, category)

        table.add_row(
            str(idx+1),
            model[:40] + ("..." if len(model) > 40 else ""),
            config_display,
            category_colored,
            strategy_display
        )

    console.print(create_parameter_panel("Selezione Modello Avanzata", table, "cyan"))

    choice = Prompt.ask("[bold cyan]Seleziona modello[/bold cyan]", default="1", show_default=True)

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
    except:
        rich_print_warning("Input non valido, uso primo modello")
        first_model = models[0]
        config_name, config_data = match_model_to_config(first_model, model_config)
        category = categorize_model(first_model)
        return first_model, config_data, category

def get_enhanced_options(base_options, recommended_item, option_type):
    """Crea opzioni con evidenziazione raccomandazioni"""
    enhanced = []
    for option in base_options:
        if recommended_item and recommended_item != "auto" and recommended_item != "none":
            if recommended_item in option:
                enhanced.append(f"{option} [RACCOMANDATO JSON]")
            else:
                enhanced.append(option)
        else:
            enhanced.append(option)
    return enhanced

def choose_component_unified(component_name, api_func, fallback_list, config_data=None, config_key=None, style="cyan"):
    """Selezione unificata per qualsiasi componente SD con interfaccia avanzata"""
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

    selected = choose_from_list_rich(enhanced_options, component_name, default_idx, style)
    return selected.replace(" [RACCOMANDATO JSON]", "").split(" ")[0]

def get_advanced_parameters():
    """Interfaccia parametri avanzati con layout migliorato"""
    console.print()

    # Tabella preset risoluzioni
    resolution_table = Table(title="📐 Preset Risoluzioni Social", show_header=True, header_style="bold magenta")
    resolution_table.add_column("#", justify="center", style="bold white", width=4)
    resolution_table.add_column("Risoluzione", justify="center", style="cyan", width=15)
    resolution_table.add_column("Aspect Ratio", justify="center", style="yellow", width=15)
    resolution_table.add_column("Formato", justify="center", style="green", width=20)

    resolution_table.add_row("1", "1080x1440", "3:4", "Portrait")
    resolution_table.add_row("2", "1080x1080", "1:1", "Quadrato")
    resolution_table.add_row("3", "1080x1350", "4:5", "Portrait (Default)")
    resolution_table.add_row("4", "820x1440", "9:16", "Portrait")

    console.print(resolution_table)

    # Selezione preset
    resolution_choice = IntPrompt.ask(
        "[magenta]Seleziona preset risoluzione[/magenta]",
        choices=["1", "2", "3", "4"],
        default=3
    )

    # Mappatura risoluzioni
    resolution_presets = {
        1: {"width": 1080, "height": 1440, "ratio": "3:4"},
        2: {"width": 1080, "height": 1080, "ratio": "1:1"},
        3: {"width": 1080, "height": 1350, "ratio": "4:5"},
        4: {"width": 820, "height": 1440, "ratio": "9:16"}
    }

    selected_resolution = resolution_presets[resolution_choice]
    width = selected_resolution["width"]
    height = selected_resolution["height"]

    console.print(f"[green]✅ Risoluzione selezionata: {width}x{height} ({selected_resolution['ratio']})[/green]")

    # Parametri immagine
    img_params = Table(title="🖼️ Parametri Immagine", show_header=True, header_style="bold cyan")
    img_params.add_column("Parametro", style="cyan", width=15)
    img_params.add_column("Valore Attuale", style="yellow", width=15)
    img_params.add_column("Descrizione", style="dim", width=30)

    img_params.add_row("Steps", str(STEPS), "Passi di diffusion")
    img_params.add_row("CFG Scale", str(CFG_SCALE), "Aderenza al prompt")

    console.print(create_parameter_panel("Impostazioni Generazione", img_params, "blue"))
    steps = IntPrompt.ask("[blue]Steps (1-150)[/blue]", default=STEPS)
    cfg_scale = FloatPrompt.ask("[blue]CFG Scale (1.0-30.0)[/blue]", default=CFG_SCALE)

    # Parametri parallelismo ottimizzati
    console.print()
    parallel_params = Table(title="⚡ Parametri Parallelismo (Ottimizzati RunPod)", show_header=True, header_style="bold green")
    parallel_params.add_column("Parametro", style="green", width=20)
    parallel_params.add_column("Valore Attuale", style="yellow", width=15)
    parallel_params.add_column("Descrizione", style="dim", width=25)
    parallel_params.add_column("Raccomandazione", style="cyan", width=15)

    parallel_params.add_row("Prompt Paralleli", str(NUM_THREADS), "Prompt processati insieme", "1 (Stabile)")
    parallel_params.add_row("Immagini Parallele", str(MAX_THREADS_IMAGES), "Immagini per prompt", "2 (Ottimale)")

    console.print(create_parameter_panel("Controllo Performance RunPod", parallel_params, "green"))

    num_threads = IntPrompt.ask("[green]Prompt paralleli (1-5)[/green]", default=NUM_THREADS)
    max_threads_images = IntPrompt.ask("[green]Immagini parallele (1-5)[/green]", default=MAX_THREADS_IMAGES)

    return {
        'width': width, 'height': height, 'steps': steps, 'cfg_scale': cfg_scale,
        'num_threads': num_threads, 'max_threads_images': max_threads_images
    }

# =========================================================
# GENERAZIONE E SALVATAGGIO CON RETRY E CLOUD-FIRST
# =========================================================
def generate_image(prompt, sd_endpoint, scheduler, lora=None, vae=None, upscaler=None, negative_prompt=None, max_retries=3, **params):
    """NUOVO: Generazione immagine con retry automatico e backoff exponenziale per RunPod"""
    log_function_entry("generate_image",
                      prompt=prompt[:100] + "..." if len(prompt) > 100 else prompt,
                      endpoint=sd_endpoint,
                      scheduler=scheduler,
                      lora=lora,
                      vae=vae,
                      upscaler=upscaler,
                      max_retries=max_retries,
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
    logger.info("Payload base costruito: dimensioni=%dx%d, steps=%d, cfg=%s, sampler=%s",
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
            logger.info("Upscaler aggiunto: %s (scale: %s)", upscaler_name, payload['hr_scale'])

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
        neg_display = final_negative[:50] + '...' if len(final_negative) > 50 else final_negative
        logger.info("Negative prompt da separatore |||: %s", neg_display)
    elif negative_prompt:
        final_negative = negative_prompt
        neg_display = final_negative[:50] + '...' if len(final_negative) > 50 else final_negative
        logger.info("Negative prompt globale: %s", neg_display)

    if final_negative:
        payload["negative_prompt"] = final_negative

    # NUOVO: Retry logic con backoff exponenziale
    for attempt in range(max_retries + 1):
        try:
            if attempt > 0:
                # Backoff exponenziale: 30s, 60s, 120s
                wait_time = min(300, 30 * (2 ** (attempt - 1)))
                logger.info(f"🔄 Retry {attempt + 1}/{max_retries + 1} dopo {wait_time}s di attesa...")
                console.print(f"[yellow]⏳ Attesa {wait_time}s prima del retry {attempt + 1}...[/yellow]")
                time.sleep(wait_time)

            # Timeout progressivo per RunPod instabile
            timeout = 300 + (attempt * 60)  # 5min base + 1min per retry

            logger.info(f"Invio richiesta di generazione a: {sd_endpoint} (tentativo {attempt + 1}, timeout: {timeout}s)")
            log_api_request(sd_endpoint, payload)

            r = requests.post(sd_endpoint, json=payload, timeout=timeout)
            log_api_response(sd_endpoint, r.status_code)

            # Gestione specifica errori RunPod
            if r.status_code in [502, 503, 504, 524]:  # Gateway errors
                logger.warning(f"Errore gateway {r.status_code} (tentativo {attempt + 1})")
                console.print(f"[yellow]⚠️ Server RunPod temporaneamente non disponibile (HTTP {r.status_code})[/yellow]")
                if attempt < max_retries:
                    continue
                else:
                    error_msg = f"Server RunPod persistentemente non disponibile dopo {max_retries + 1} tentativi"
                    log_function_exit("generate_image", error=error_msg)
                    raise RuntimeError(error_msg)

            if r.status_code == 500:
                error_text = r.text[:500]
                logger.warning(f"Errore 500 dal server SD (tentativo {attempt + 1}). Response: {error_text}")
                console.print(f"[yellow]⚠️ Errore server interno (500)[/yellow]")
                if attempt < max_retries:
                    continue
                else:
                    log_function_exit("generate_image", error=f"Server Error 500: {error_text}")
                    raise RuntimeError("Server Error 500 persistente - Configurazione SD non valida")

            r.raise_for_status()
            data = r.json()
            logger.info(f"Response ricevuta. Keys: {list(data.keys())}")

            if "images" not in data or not data["images"]:
                logger.error(f"Risposta senza immagini. Data keys: {list(data.keys())}")
                log_function_exit("generate_image", error="Nessuna immagine nella risposta")
                raise RuntimeError("Nessuna immagine generata")

            logger.info(f"✅ Generazione completata al tentativo {attempt + 1}. {len(data['images'])} immagini ricevute")
            if attempt > 0:
                console.print(f"[green]✅ Successo al tentativo {attempt + 1}![/green]")

            image_data = base64.b64decode(data["images"][0])
            logger.info(f"Immagine decodificata. Dimensione: {len(image_data)} bytes")

            log_function_exit("generate_image", result=f"Immagine generata ({len(image_data)} bytes) al tentativo {attempt + 1}")
            return image_data

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            logger.warning(f"Errore di connessione (tentativo {attempt + 1}): {e}")
            console.print(f"[yellow]⚠️ Errore di connessione (tentativo {attempt + 1})[/yellow]")
            if attempt >= max_retries:
                error_msg = f"Connessione fallita dopo {max_retries + 1} tentativi: {e}"
                GLOBAL_STATS["errors"].append(error_msg)
                log_function_exit("generate_image", error=error_msg)
                raise RuntimeError(error_msg)

        except requests.exceptions.HTTPError as e:
            # Altri errori HTTP non gestiti sopra
            if e.response.status_code not in [500, 502, 503, 504, 524]:
                error_msg = f"Errore HTTP non retriabile: {e}"
                GLOBAL_STATS["errors"].append(error_msg)
                log_function_exit("generate_image", error=error_msg)
                raise RuntimeError(error_msg)

        except Exception as e:
            logger.warning(f"Errore generale (tentativo {attempt + 1}): {e}")
            if attempt >= max_retries:
                error_msg = f"Errore generale dopo {max_retries + 1} tentativi: {e}"
                logger.error(f"Traceback: {traceback.format_exc()}")
                GLOBAL_STATS["errors"].append(error_msg)
                log_function_exit("generate_image", error=error_msg)
                raise RuntimeError(error_msg)

    # Questo non dovrebbe mai essere raggiunto
    error_msg = f"Errore logico: tutti i tentativi esauriti senza risultato"
    log_function_exit("generate_image", error=error_msg)
    raise RuntimeError(error_msg)

def convert_png_to_jpg(png_bytes, quality=100):
    """Converte bytes PNG in bytes JPG con qualità specificata"""
    try:
        # Apri immagine PNG da bytes
        img = Image.open(io.BytesIO(png_bytes))

        # Converti RGBA in RGB se necessario (JPG non supporta trasparenza)
        if img.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')

        # Salva come JPG in buffer
        jpg_buffer = io.BytesIO()
        img.save(jpg_buffer, format='JPEG', quality=quality, optimize=True)
        jpg_buffer.seek(0)

        return jpg_buffer.getvalue()
    except Exception as e:
        logger.error(f"Errore conversione PNG->JPG: {e}")
        # In caso di errore, ritorna i bytes originali
        return png_bytes

def save_hybrid_storage(images, seed, token, prompt_number, prefer_cloud=True):
    """NUOVO: Sistema di salvataggio ibrido cloud-first con tracking file temporanei"""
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

    logger.info(f"Preparazione salvataggio: {len(successful_images)} immagini valide, filename: {zip_filename}")

    if prefer_cloud:
        try:
            logger.info("STRATEGIA 1: Tentativo salvataggio diretto su Dropbox")
            # **STRATEGIA 1: Salvataggio diretto su Dropbox (veloce)**
            result = save_directly_to_dropbox(successful_images, prompt_number, seed, token, zip_filename)
            log_function_exit("save_hybrid_storage", result=f"SUCCESS cloud direct: {result}")
            return result
        except Exception as e:
            logger.warning(f"STRATEGIA 1 FALLITA: {e}")
            rich_print_warning(f"⚠️ Upload diretto fallito: {e}")
            console.print("[yellow]🔄 Fallback a salvataggio locale + upload...[/yellow]")

            try:
                logger.info("STRATEGIA 2: Tentativo salvataggio locale + upload")
                # **STRATEGIA 2: Locale + Upload (compatibilità)**
                result = save_local_then_upload(successful_images, prompt_number, seed, token, zip_filename)
                log_function_exit("save_hybrid_storage", result=f"SUCCESS local+upload: {result}")
                return result
            except Exception as e2:
                logger.error(f"STRATEGIA 2 FALLITA: {e2}")
                rich_print_error(f"❌ Anche fallback locale fallito: {e2}")
                error_msg = f"Tutti i metodi di salvataggio falliti: {e}, {e2}"
                log_function_exit("save_hybrid_storage", error=error_msg)
                raise RuntimeError(error_msg)
    else:
        logger.info("STRATEGIA 3: Solo salvataggio locale (debug/backup)")
        # **STRATEGIA 3: Solo locale (debug/backup)**
        result = save_local_then_upload(successful_images, prompt_number, seed, token, zip_filename)
        log_function_exit("save_hybrid_storage", result=f"SUCCESS local only: {result}")
        return result

def dropbox_upload_with_retry(zip_data, dropbox_path, token):
    """OTTIMIZZAZIONE: Funzione helper per upload Dropbox con retry automatico - elimina duplicazione"""
    def upload_with_current_token():
        # Ricarica sempre il token più recente per l'upload
        current_token = load_dropbox_token() if os.path.exists(DROPBOX_TOKEN_FILE) else token
        dbx = dropbox.Dropbox(current_token)
        return dbx.files_upload(zip_data, dropbox_path, autorename=True)

    try:
        return upload_with_current_token()
    except dropbox.exceptions.AuthError:
        rich_print_warning("🔄 Token scaduto durante upload, refresh automatico...")
        try:
            refresh_dropbox_token()
            return upload_with_current_token()
        except Exception as e:
            raise RuntimeError(f"Upload fallito anche dopo refresh: {e}")

def save_directly_to_dropbox(images, prompt_number, seed, token, zip_filename):
    """Salvataggio diretto in memoria su Dropbox - VELOCE con retry automatico"""
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
        for i, img_bytes in enumerate(images):
            if img_bytes:
                # Converti PNG in JPG con qualità 100%
                jpg_bytes = convert_png_to_jpg(img_bytes, quality=100)
                filename = f"PROMPT_{prompt_number:03d}_SEED_{seed}_IMG_{i+1:02d}.jpg"
                zipf.writestr(filename, jpg_bytes)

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

        # OTTIMIZZATO: Usa funzione helper globale invece di duplicare codice
        dropbox_upload_with_retry(zip_data, dropbox_path, token)
        upload_progress.update(task, advance=len(zip_data))

    console.print(f"[green]✅ Upload diretto completato: {dropbox_path}[/green]")
    return dropbox_path

def save_local_then_upload(images, prompt_number, seed, token, zip_filename):
    """Salvataggio locale tradizionale + upload - COMPATIBILITÀ + tracking file temporanei"""
    # Assicurati che la directory esista
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    folder = os.path.join(OUTPUT_DIR, f"PROMPT_{prompt_number:03d}")
    os.makedirs(folder, exist_ok=True)

    saved_files = []

    # Salva ogni immagine localmente
    for i, img_bytes in enumerate(images):
        if img_bytes:
            # Converti PNG in JPG con qualità 100%
            jpg_bytes = convert_png_to_jpg(img_bytes, quality=100)
            fname = os.path.join(folder, f"PROMPT_{prompt_number:03d}_SEED_{seed}_IMG_{i+1:02d}.jpg")
            try:
                with open(fname, "wb") as f:
                    f.write(jpg_bytes)
                saved_files.append(fname)
                # NUOVO: Traccia file temporanei
                GLOBAL_STATS["temp_files_created"].append(fname)
            except Exception as e:
                console.print(f"[red]Errore salvataggio immagine {i+1}: {e}[/red]")

    if not saved_files:
        raise RuntimeError("Nessuna immagine salvata localmente")

    # Crea ZIP locale
    zip_path = os.path.join(OUTPUT_DIR, zip_filename)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for fname in saved_files:
            zipf.write(fname, os.path.basename(fname))

    # NUOVO: Traccia il file ZIP temporaneo
    GLOBAL_STATS["temp_files_created"].append(zip_path)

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

            # OTTIMIZZATO: Usa funzione helper globale invece di duplicare codice
            dropbox_upload_with_retry(zip_data, dropbox_path, token)
            upload_progress.update(task, advance=file_size)

    console.print(f"[green]✅ Upload locale completato: {dropbox_path}[/green]")

    # Cleanup locale opzionale
    try:
        os.remove(zip_path)
        for fname in saved_files:
            os.remove(fname)
        os.rmdir(folder)
        # Rimuovi dai file temporanei se puliti con successo
        GLOBAL_STATS["temp_files_created"] = [f for f in GLOBAL_STATS["temp_files_created"] if f not in saved_files + [zip_path]]
    except:
        pass  # Non critico se la pulizia fallisce

    return dropbox_path

def generate_final_summary():
    """NUOVO: Riepilogo finale con statistiche avanzate + WARNING per file temporanei"""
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
    stats_table = Table(title="📊 Statistiche Generazione", show_header=True, header_style="bold cyan")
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

    success_rate = (GLOBAL_STATS["completed_images"] / GLOBAL_STATS["total_images"] * 100) if GLOBAL_STATS["total_images"] > 0 else 0

    stats_table.add_row("Prompt processati", str(GLOBAL_STATS["completed_prompts"]), "✓ Completato")
    stats_table.add_row("Immagini generate", str(GLOBAL_STATS["completed_images"]), "✓ Completato")
    stats_table.add_row("Tasso successo", f"{success_rate:.1f}%", "✓ Completato")
    stats_table.add_row("File ZIP creati", str(len(GLOBAL_STATS["dropbox_links"])), "✓ Completato")
    stats_table.add_row("Velocità media", speed_str, "✓ Completato")
    stats_table.add_row("Tempo totale", time_str, "✓ Completato")
    stats_table.add_row("Errori", str(len(GLOBAL_STATS["errors"])), "⚠️" if GLOBAL_STATS["errors"] else "✓")

    console.print(create_parameter_panel("Statistiche", stats_table, "blue"))

    # Link Dropbox
    if GLOBAL_STATS["dropbox_links"]:
        dropbox_table = Table(title="☁️ File su Dropbox", show_header=True, header_style="bold blue")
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

    # NUOVO: WARNING per file temporanei sul server
    if GLOBAL_STATS["temp_files_created"]:
        console.print("\n" + "⚠️"*20)
        console.print(Panel(
            f"[bold red]🚨 ATTENZIONE: FILE TEMPORANEI SUL SERVER 🚨[/bold red]\n\n"
            f"[yellow]Sono stati creati {len(GLOBAL_STATS['temp_files_created'])} file temporanei che potrebbero essere ancora presenti sul server:[/yellow]\n\n"
            f"[cyan]Directory principale:[/cyan] [white]{OUTPUT_DIR}[/white]\n\n"
            f"[bold yellow]AZIONI RACCOMANDATE:[/bold yellow]\n"
            f"• Controlla manualmente la cartella [white]{OUTPUT_DIR}[/white]\n"
            f"• Cancella eventuali file/cartelle rimasti per liberare spazio\n"
            f"• Su RunPod: usa il terminale per pulire [white]rm -rf {OUTPUT_DIR}[/white]\n\n"
            f"[red]I file sono già stati caricati su Dropbox, quindi è sicuro cancellarli localmente.[/red]",
            title="[red]WARNING: Pulizia Server Necessaria[/red]",
            style="red"
        ))
        console.print("⚠️"*20 + "\n")

    # Errori (se presenti)
    if GLOBAL_STATS["errors"]:
        error_table = Table(title="⚠️ Log Errori", show_header=True, header_style="bold red")
        error_table.add_column("#", width=4, style="dim")
        error_table.add_column("Descrizione Errore", style="red")

        for i, error in enumerate(GLOBAL_STATS["errors"][:10], 1):
            error_table.add_row(str(i), error[:80] + ("..." if len(error) > 80 else ""))

        if len(GLOBAL_STATS["errors"]) > 10:
            error_table.add_row("...", f"e altri {len(GLOBAL_STATS['errors']) - 10} errori")

        console.print(create_parameter_panel("Log Errori", error_table, "red"))

    # Footer
    console.print()
    console.print(Panel(
        "[bold green]✅ Generazione batch social completata![/bold green]\n"
        "[dim]NuovoGeneratoreSocial v4.0: Retry automatici + Cloud-first + Tracking avanzato[/dim]",
        style="green"
    ))
    console.print("="*80 + "\n")

def create_global_progress():
    """NUOVO: Progress bar globale con stile migliorato e contatori dettagliati"""
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan][progress.description]{task.description}[/bold cyan]"),
        BarColumn(bar_width=40),
        "[progress.percentage]{task.percentage:>3.1f}%",
        "•",
        MofNCompleteColumn(),
        "•",
        TextColumn("[bold green]✓{task.completed}[/bold green]", justify="right"),
        "•",
        TimeElapsedColumn(),
        console=console,
        transient=False
    )

def process_prompt_unified(prompt, num_images, sd_endpoint, token, scheduler, prompt_number,
                          lora=None, vae=None, upscaler=None, negative_prompt=None, global_progress=None, main_task=None, prompt_task=None, **params):
    """NUOVO: Processamento prompt con sistema unificato e tracking migliorato"""

    # **NUOVO: Tracker tempo inizio prompt**
    prompt_start_time = time.time()

    prompt_short = prompt[:50] + "..." if len(prompt) > 50 else prompt

    # Aggiorna display progress con informazioni dettagliate
    if global_progress and main_task:
        completed_images_before = GLOBAL_STATS["completed_images"]
        console.print(f"\n[cyan]⚙️ Prompt {prompt_number}/{GLOBAL_STATS['total_prompts']} "
                     f"({completed_images_before}/{GLOBAL_STATS['total_images']} immagini completate):[/cyan]")
    else:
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

        task = prompt_progress.add_task(f"🎨 Generando {num_images} immagini", total=num_images)

        def generate_and_store(idx):
            try:
                # Tracker tempo inizio generazione
                start_time = time.time()

                img_bytes = generate_image(
                    prompt, sd_endpoint, scheduler,
                    lora, vae, upscaler, negative_prompt, **params
                )

                # Verifica timeout (anche se completata)
                elapsed = time.time() - start_time
                if elapsed > SINGLE_IMAGE_TIMEOUT:
                    GLOBAL_STATS["timeout_count"] += 1
                    logger.warning(f"⚠️  Immagine {idx+1} completata ma ha impiegato {int(elapsed)}s (>{SINGLE_IMAGE_TIMEOUT}s)")
                    console.print(f"[yellow]⚠️  Timeout rilevato: immagine {idx+1} completata in {int(elapsed)}s[/yellow]")
                    check_timeout_alert()

                images[idx] = img_bytes
                GLOBAL_STATS["completed_images"] += 1
                prompt_progress.update(task, advance=1)

                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)
                    logger.debug(f"Progress globale aggiornato: {GLOBAL_STATS['completed_images']}/{GLOBAL_STATS['total_images']}")

            except requests.exceptions.Timeout as e:
                # Timeout specifico
                GLOBAL_STATS["timeout_count"] += 1
                error_msg = f"Immagine {idx+1}: TIMEOUT ({SINGLE_IMAGE_TIMEOUT}s superati)"
                errors.append(error_msg)
                GLOBAL_STATS["errors"].append(error_msg)
                logger.error(error_msg)
                console.print(f"[red]❌ {error_msg}[/red]")
                prompt_progress.update(task, advance=1)

                check_timeout_alert()

                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)

            except Exception as e:
                error_msg = f"Immagine {idx+1}: {str(e)}"
                errors.append(error_msg)
                GLOBAL_STATS["errors"].append(error_msg)
                prompt_progress.update(task, advance=1)

                if global_progress and main_task:
                    global_progress.update(main_task, advance=1)
                    logger.debug(f"Progress globale aggiornato (errore): tentativo {idx+1} completato")

        # Parallelismo immagini OTTIMIZZATO per RunPod
        max_workers = min(params.get('max_threads_images', MAX_THREADS_IMAGES), num_images)
        with ThreadPoolExecutor(max_workers=max_workers) as img_executor:
            futures = [img_executor.submit(generate_and_store, i) for i in range(num_images)]
            for future in as_completed(futures):
                future.result()

    # Salvataggio con sistema ibrido cloud-first
    successful_images = [img for img in images if img is not None]
    if successful_images:
        seed = int(time.time())
        try:
            dropbox_path = save_hybrid_storage(successful_images, seed, token, prompt_number, prefer_cloud=True)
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

    # Aggiorna contatore prompt completati e barra progress
    GLOBAL_STATS["completed_prompts"] += 1
    if global_progress and prompt_task:
        global_progress.update(prompt_task, advance=1)
        # Aggiorna descrizione con conteggio dinamico
        global_progress.update(prompt_task,
                              description=f"📝 PROMPT PROCESSATI ({GLOBAL_STATS['completed_prompts']}/{GLOBAL_STATS['total_prompts']})")

    # Calcola tempo impiegato per questo prompt (per statistiche)
    prompt_time_taken = time.time() - prompt_start_time

    # **NUOVO: Notifiche Telegram basate su progresso PROMPT (33%, 66%)**
    if TELEGRAM_BOT_ENABLED and TELEGRAM_BOT_INSTANCE:
        current_percent = (GLOBAL_STATS["completed_prompts"] / GLOBAL_STATS["total_prompts"] * 100) if GLOBAL_STATS["total_prompts"] > 0 else 0
        last_notified = GLOBAL_STATS.get("last_telegram_prompt_percent", 0)

        # Controlla se abbiamo superato un milestone (33% o 66%)
        current_milestone = int(current_percent / TELEGRAM_PROGRESS_INTERVAL) * TELEGRAM_PROGRESS_INTERVAL
        last_milestone = int(last_notified / TELEGRAM_PROGRESS_INTERVAL) * TELEGRAM_PROGRESS_INTERVAL

        if current_milestone > last_milestone and current_milestone > 0:
            GLOBAL_STATS["last_telegram_prompt_percent"] = current_percent

            # Calcola ETA e costi
            elapsed = time.time() - GLOBAL_STATS.get("generation_start_time", time.time())
            if GLOBAL_STATS["completed_prompts"] > 0:
                avg_time_per_prompt = elapsed / GLOBAL_STATS["completed_prompts"]
                remaining_prompts = GLOBAL_STATS["total_prompts"] - GLOBAL_STATS["completed_prompts"]
                eta_seconds = remaining_prompts * avg_time_per_prompt

                if eta_seconds >= 3600:
                    eta_str = f"{int(eta_seconds // 3600)}h {int((eta_seconds % 3600) // 60)}m"
                elif eta_seconds >= 60:
                    eta_str = f"{int(eta_seconds // 60)}m"
                else:
                    eta_str = f"{int(eta_seconds)}s"
            else:
                eta_str = "Calcolo..."

            cost = (elapsed / 3600) * RUNPOD_COST_PER_HOUR

            send_telegram_progress(
                current_percent,
                GLOBAL_STATS["completed_prompts"],
                GLOBAL_STATS["total_prompts"],
                GLOBAL_STATS["completed_images"],
                GLOBAL_STATS["total_images"],
                eta_str,
                cost
            )
            logger.info(f"Notifica Telegram inviata: {current_milestone}% progresso prompt")

    # Stampa riepilogo real-time
    console.print(f"[bold blue]📊 Stato: {GLOBAL_STATS['completed_prompts']}/{GLOBAL_STATS['total_prompts']} prompt • "
                 f"{GLOBAL_STATS['completed_images']}/{GLOBAL_STATS['total_images']} immagini completate[/bold blue]\n")

# =========================================================
# SCRIPT PRINCIPALE UNIFICATO
# =========================================================
def main():
    """Main unificato con tutte le features dei migliori script"""
    global WIDTH, HEIGHT, STEPS, CFG_SCALE, NUM_THREADS, MAX_THREADS_IMAGES

    log_function_entry("main", argv=sys.argv)

    # Gestione opzioni comando
    if len(sys.argv) > 1:
        if sys.argv[1] == "--authorize":
            first_time_authorization()
            return
        elif sys.argv[1] == "--help":
            console.print(Panel(
                "[bold cyan]NuovoGeneratoreSocial v4.0[/bold cyan]\n\n"
                "[yellow]Opzioni disponibili:[/yellow]\n"
                "• python script.py --authorize  → Configura token Dropbox\n"
                "• python script.py --help       → Mostra questo aiuto\n"
                "• python script.py              → Avvia generazione normale\n\n"
                "[green]Caratteristiche Unificate:[/green]\n"
                "• 🔧 Sistema di configurazione iniziale interattivo\n"
                "• 🏥 Health check RunPod con attesa intelligente\n"
                "• 🔄 Sistema di retry automatico con backoff exponenziale\n"
                "• ⚡ Parallelismo ottimizzato per RunPod\n"
                "• 📊 Progress tracking migliorato con contatori dettagliati\n"
                "• 🎨 Interfaccia Rich avanzata con tabelle stilizzate\n"
                "• ☁️ Sistema di salvataggio cloud-first con fallback\n"
                "• ⚠️ Warning per file temporanei sul server\n"
                "• 📱 Formato sociale ottimizzato (1080x1920)",
                title="[blue]Aiuto[/blue]",
                style="blue"
            ))
            return

    # Header applicazione
    show_styled_header()
    GLOBAL_STATS["start_time"] = time.time()

    # **FASE 0B: Setup Telegram Bot (se abilitato)**
    if TELEGRAM_BOT_ENABLED:
        logger.info("=== FASE 0B: Configurazione Telegram Bot ===")
        console.print("[yellow]📱 Configurazione Telegram Bot...[/yellow]")
        if load_telegram_config():
            console.print("[green]✅ Bot Telegram configurato correttamente[/green]")
            send_telegram("🚀 *Generazione Social Avviata*\n\n_Inizializzazione in corso..._")
        else:
            console.print("[yellow]⚠️ Telegram Bot non configurato - userò email come fallback[/yellow]")
        console.print()

    # **FASE 1: Verifica Dropbox**
    logger.info("=== FASE 1: Verifica credenziali Dropbox ===")
    console.print("[yellow]🔑 Verifica credenziali Dropbox...[/yellow]")
    token = load_dropbox_token()
    if not test_dropbox(token):
        logger.error("FASE 1 FALLITA: Test Dropbox fallito")
        return

    # **FASE 2: Health Check RunPod - NUOVO**
    logger.info("=== FASE 2: Health Check Server RunPod ===")
    if not check_server_health():
        logger.error("FASE 2 FALLITA: Server RunPod non disponibile")
        rich_print_error("❌ Server RunPod non disponibile - riprova più tardi")
        return

    # **FASE 3: Verifica API SD**
    logger.info("=== FASE 3: Verifica connessione API SD ===")
    console.print("[yellow]⚙️ Verifica connessione API SD...[/yellow]")
    sd_endpoint = f"{SD_API_BASE}/sdapi/v1/txt2img"
    if not test_sd_api(sd_endpoint):
        logger.error("FASE 3 FALLITA: Test API SD fallito")
        return

    # **FASE 4: Controllo completo componenti SD**
    logger.info("=== FASE 4: Controllo completo componenti SD ===")
    sd_check_success, sd_components = comprehensive_sd_check()
    if not sd_check_success:
        logger.error("FASE 4 FALLITA: Configurazione SD insufficiente")
        rich_print_error("❌ Configurazione SD insufficiente")
        return

    console.print("\n[green]✅ Tutti i controlli superati![/green]\n")

    # **FASE 4B: Avvio monitoraggio GPU in background (se abilitato)**
    if GPU_MONITORING_ENABLED:
        logger.info("=== FASE 4B: Avvio monitoraggio GPU in background ===")
        gpu_monitor_thread = threading.Thread(target=monitor_gpu_background, daemon=True)
        gpu_monitor_thread.start()
        console.print("[yellow]🔍 Monitoraggio GPU avviato in background[/yellow]")
        console.print(f"[dim]   • Soglia idle: {GPU_THRESHOLD}% | Durata: {IDLE_DURATION}s | Email: {DESTINATION_EMAIL}[/dim]\n")

    # **FASE 5: Selezione modello (sistema ibrido con interfaccia avanzata)**
    model, config_data, category = choose_model()
    if not model:
        return

    # **FASE 6: Selezione scheduler**
    available_samplers = sd_components["samplers"]["data"] or ["Euler", "DDIM", "Euler a"]
    scheduler = choose_component_unified("Scheduler", lambda: available_samplers,
                                       ["Euler", "DDIM"], style="cyan")

    # **FASE 7: Configurazione parametri**
    console.print()
    use_advanced = Prompt.ask(
        "[cyan]Vuoi configurare parametri avanzati?[/cyan]",
        choices=["si", "no", "s", "n"],
        default="no"
    )
    use_advanced = use_advanced.lower() in ["si", "s"]

    if use_advanced:
        params = get_advanced_parameters()
        WIDTH, HEIGHT, STEPS, CFG_SCALE = params['width'], params['height'], params['steps'], params['cfg_scale']
        NUM_THREADS, MAX_THREADS_IMAGES = params['num_threads'], params['max_threads_images']

        # **Selezione componenti con sistema unificato**
        available_loras = sd_components["loras"]["data"] or ["none"]
        available_vaes = sd_components["vaes"]["data"] or ["auto"]
        available_upscalers = sd_components["upscalers"]["data"] or ["None"]

        lora = choose_component_unified("LoRA", lambda: available_loras, ["none"],
                                      config_data, "default_lora", "magenta")
        vae = choose_component_unified("VAE", lambda: available_vaes, ["auto"],
                                     config_data, "vae", "yellow")
        upscaler = choose_component_unified("Upscaler", lambda: available_upscalers, ["None"],
                                          config_data, "default_upscaler", "red")

        if upscaler.lower() != "none":
            upscale_factor = FloatPrompt.ask("[red]Fattore upscaling (1.5-4.0)[/red]", default=2.0)
        else:
            upscale_factor = 1.0

    else:
        console.print("[dim]Utilizzo configurazione standard ottimizzata per social[/dim]\n")
        lora, vae, upscaler, upscale_factor = "none", "auto", "None", 1.0
        params = {}

    params['upscale_factor'] = upscale_factor

    # **FASE 7B: Determinazione Negative Prompt finale**
    negative_prompt = None
    if USE_NEGATIVE_PROMPT:
        if CUSTOM_NEGATIVE_PROMPT:
            negative_prompt = CUSTOM_NEGATIVE_PROMPT
            console.print(f"[green]✅ Uso negative prompt personalizzato[/green]")
            console.print(f"[dim]{negative_prompt[:100]}{'...' if len(negative_prompt) > 100 else ''}[/dim]\n")
        else:
            negative_prompt = DEFAULT_NEGATIVE_PROMPT
            console.print(f"[green]✅ Uso negative prompt hardcoded[/green]")
            console.print(f"[dim]{negative_prompt[:100]}...[/dim]\n")
    else:
        console.print("[yellow]⚠️ Nessun negative prompt globale configurato[/yellow]\n")

    # **FASE 8: Selezione e lettura prompts (da file o manuale)**
    logger.info("=== FASE 8: Selezione sorgente prompts ===")

    prompt_source, source_type = get_prompts_source()
    if not prompt_source:
        logger.error("FASE 8 FALLITA: Nessuna sorgente selezionata")
        rich_print_error("Operazione annullata: nessuna sorgente selezionata")
        return

    try:
        if source_type == "file":
            # Lettura da file
            logger.info(f"Lettura file TXT: {prompt_source}")
            with open(prompt_source, 'r', encoding='utf-8') as f:
                prompts = [line.strip() for line in f.readlines() if line.strip()]
            logger.info(f"TXT caricato con successo. Prompt trovati: {len(prompts)}")
            console.print(f"[green]✅ Caricati {len(prompts)} prompt dal file[/green]")
        else:
            # Prompts inseriti manualmente
            prompts = prompt_source
            logger.info(f"Prompts manuali ricevuti: {len(prompts)}")

        # Mostra preview primi prompt
        console.print("\n[cyan]📋 Preview primi 3 prompt:[/cyan]")
        for i, p in enumerate(prompts[:3], 1):
            preview = p[:70] + "..." if len(p) > 70 else p
            console.print(f"[dim]  {i}. {preview}[/dim]")
        if len(prompts) > 3:
            console.print(f"[dim]  ... e altri {len(prompts)-3} prompt[/dim]")

    except FileNotFoundError:
        logger.error(f"FASE 8 FALLITA: File {prompt_source} non trovato")
        rich_print_error(f"File {prompt_source} non trovato!")
        return
    except Exception as e:
        logger.error(f"FASE 8 FALLITA: Errore lettura prompts: {e}")
        rich_print_error(f"Errore lettura prompts: {e}")
        return

    # Chiedi quante immagini per prompt
    console.print("\n[yellow]🖼️  Immagini per prompt:[/yellow]")
    num_images_per_prompt = IntPrompt.ask(
        "[yellow]Quante immagini generare per ogni prompt?[/yellow]",
        default=1
    )

    # Crea DataFrame per compatibilità con il resto del codice
    df = pd.DataFrame({
        'prompt': prompts,
        'num_images': num_images_per_prompt,
        'seed': -1  # Aggiungi seed di default per compatibilità con pre-flight check
    })

    # **FASE 9: Pre-Flight Check e Conferma**
    logger.info("=== FASE 9: Pre-Flight Check ===")

    # Mostra pre-flight check e chiedi conferma
    if not show_preflight_check_and_confirm(df):
        logger.info("Generazione annullata dall'utente durante pre-flight check")
        return

    logger.info("Pre-flight check superato, procedo con la generazione")

    # **FASE 9B: Calcolo statistiche**
    logger.info("=== FASE 9B: Calcolo statistiche ===")
    GLOBAL_STATS["total_prompts"] = len(df)
    GLOBAL_STATS["total_images"] = df['num_images'].sum()
    logger.info(f"Statistiche: {GLOBAL_STATS['total_prompts']} prompt, {GLOBAL_STATS['total_images']} immagini totali")

    # **NUOVO: Invia notifica Telegram con stima iniziale**
    if TELEGRAM_BOT_ENABLED and TELEGRAM_BOT_INSTANCE:
        estimate_data = estimate_session_stats(GLOBAL_STATS["total_prompts"], GLOBAL_STATS["total_images"])
        send_telegram_preflight(estimate_data)
        logger.info("Notifica Telegram pre-flight inviata con stime")

    console.print(f"[cyan]📱 Processamento Social: {GLOBAL_STATS['total_prompts']} prompt → {GLOBAL_STATS['total_images']} immagini ({WIDTH}x{HEIGHT})[/cyan]")
    console.print(f"[bold yellow]🚀 Avvio generazione batch unificata...[/bold yellow]\n")

    # **FASE 10: Generazione batch con progress globale migliorato**
    logger.info("=== FASE 10: Generazione batch ===")
    logger.info(f"Configurazione parallelismo ottimizzato: {NUM_THREADS} thread per prompt, {MAX_THREADS_IMAGES} thread per immagini")

    # NUOVO: Timestamp inizio generazione per benchmark
    GLOBAL_STATS["generation_start_time"] = time.time()
    console.print(f"[cyan]⏱️ Inizio generazione: {datetime.now().strftime('%H:%M:%S')}[/cyan]\n")

    with create_global_progress() as global_progress:
        main_task = global_progress.add_task(
            f"🎨 GENERAZIONE SOCIAL ({GLOBAL_STATS['total_prompts']} prompts → {GLOBAL_STATS['total_images']} immagini)",
            total=GLOBAL_STATS['total_images']
        )
        logger.info(f"Progress bar globale creata: {GLOBAL_STATS['total_images']} immagini totali")

        # Task separato per tracciare i prompt
        prompt_task = global_progress.add_task(
            f"📝 PROMPT PROCESSATI (0/{GLOBAL_STATS['total_prompts']})",
            total=GLOBAL_STATS['total_prompts']
        )

        # NUOVO: Aggiorna GPU stats iniziali
        initial_gpu_stats = get_gpu_stats()
        if initial_gpu_stats:
            GLOBAL_STATS["last_gpu_stats"] = initial_gpu_stats
            GLOBAL_STATS["last_gpu_update"] = time.time()
            console.print(f"[dim]📊 {format_gpu_stats(initial_gpu_stats)}[/dim]")

        # Parallelismo prompt OTTIMIZZATO
        with ThreadPoolExecutor(max_workers=NUM_THREADS) as executor:
            futures = []

            for prompt_idx, (_, row) in enumerate(df.iterrows(), 1):
                prompt_text = str(row['prompt'])
                num_images = int(row['num_images'])

                logger.info(f"Sottomissione prompt {prompt_idx}/{GLOBAL_STATS['total_prompts']}: {num_images} immagini")

                future = executor.submit(
                    process_prompt_unified,
                    prompt_text, num_images, sd_endpoint, token,
                    scheduler, prompt_idx, lora, vae, upscaler, negative_prompt,
                    global_progress, main_task, prompt_task, **params
                )
                futures.append(future)

            # Attendi completamento con tracking dettagliato
            logger.info("Attesa completamento di tutti i task...")
            completed_count = 0
            total_tasks = len(futures)

            for future in as_completed(futures):
                try:
                    future.result()
                    completed_count += 1

                    # Aggiorna progress con informazioni real-time + GPU stats + costi ogni 30s
                    if global_progress and main_task:
                        current_time = time.time()

                        # Aggiorna stats GPU ogni 30 secondi
                        if current_time - GLOBAL_STATS["last_gpu_update"] >= COST_UPDATE_INTERVAL:
                            gpu_stats = get_gpu_stats()
                            if gpu_stats:
                                GLOBAL_STATS["last_gpu_stats"] = gpu_stats
                                GLOBAL_STATS["last_gpu_update"] = current_time
                                logger.info(f"GPU stats aggiornate: {format_gpu_stats(gpu_stats)}")

                        success_rate = (GLOBAL_STATS["completed_images"] / GLOBAL_STATS["total_images"] * 100) if GLOBAL_STATS["total_images"] > 0 else 0

                        # Calcola costi correnti
                        cost_data = calculate_current_cost()

                        # Calcola velocità e ETA
                        speed_data = calculate_speed_and_eta()

                        # Costruisci descrizione compatta con tutte le info
                        description = f"🎨 {GLOBAL_STATS['completed_images']}/{GLOBAL_STATS['total_images']} img ({success_rate:.1f}%)"

                        # Aggiungi ETA e velocità
                        description += f" • ⏱️ ETA: {speed_data['eta_formatted']}"
                        description += f" • 🚀 {speed_data['speed_current']:.1f} img/min"
                        if abs(speed_data['speed_current'] - speed_data['speed_avg']) > 0.5:
                            description += f" (avg:{speed_data['speed_avg']:.1f})"

                        # Aggiungi GPU stats se disponibili
                        if GLOBAL_STATS["last_gpu_stats"]:
                            gpu = GLOBAL_STATS["last_gpu_stats"]
                            description += f" • GPU:{gpu['usage']:.0f}%"

                        # Aggiungi costi
                        description += f" • €{cost_data['cost_eur']:.3f}"

                        global_progress.update(main_task, description=description)

                except Exception as e:
                    error_msg = f"Errore processo prompt: {str(e)}"
                    logger.error(error_msg)
                    GLOBAL_STATS["errors"].append(error_msg)
                    completed_count += 1

            # NUOVO: Timestamp fine generazione per benchmark
            GLOBAL_STATS["generation_end_time"] = time.time()

            # Calcola tempo totale di generazione
            generation_time = GLOBAL_STATS["generation_end_time"] - GLOBAL_STATS["generation_start_time"]
            hours = int(generation_time // 3600)
            minutes = int((generation_time % 3600) // 60)
            seconds = int(generation_time % 60)

            # Riepilogo finale del batch con timing
            console.print(f"\n[bold green]🎉 BATCH SOCIAL COMPLETATO![/bold green]")
            console.print(f"[bold blue]📊 Risultati finali: {GLOBAL_STATS['completed_prompts']}/{GLOBAL_STATS['total_prompts']} prompt • "
                         f"{GLOBAL_STATS['completed_images']}/{GLOBAL_STATS['total_images']} immagini • "
                         f"{len(GLOBAL_STATS['errors'])} errori[/bold blue]")

            # NUOVO: Display timing dettagliato
            time_str = f"{hours}h {minutes}m {seconds}s" if hours > 0 else f"{minutes}m {seconds}s" if minutes > 0 else f"{seconds}s"
            console.print(f"[bold cyan]⏱️ Tempo totale generazione: {time_str}[/bold cyan]")

            if GLOBAL_STATS['completed_images'] > 0:
                avg_time_per_image = generation_time / GLOBAL_STATS['completed_images']
                console.print(f"[cyan]📊 Tempo medio per immagine: {avg_time_per_image:.1f}s[/cyan]\n")

            logger.info(f"=== TIMING: Generazione completata in {time_str} ({generation_time:.2f}s totali) ===")
            logger.info(f"=== PERFORMANCE: {avg_time_per_image:.2f}s/immagine media ===")

    logger.info("=== FASE 10 COMPLETATA ===")

    # **FASE 11: Riepilogo finale con warning file temporanei**
    logger.info("=== FASE 11: Generazione riepilogo finale ===")
    generate_final_summary()

    # **FASE 12: Notifica completamento via Telegram/Email**
    logger.info("=== FASE 12: Invio notifica completamento ===")
    console.print("\n[yellow]📱 Invio notifica di completamento...[/yellow]")

    # Calcola statistiche per notifica
    if GLOBAL_STATS["start_time"]:
        total_time = time.time() - GLOBAL_STATS["start_time"]
        hours = int(total_time // 3600)
        minutes = int((total_time % 3600) // 60)
        if hours > 0:
            time_str = f"{hours}h {minutes}m"
        elif minutes > 0:
            time_str = f"{minutes}m"
        else:
            time_str = f"{int(total_time)}s"
    else:
        time_str = "N/A"

    # Calcola tempo per immagine
    if GLOBAL_STATS['completed_images'] > 0 and GLOBAL_STATS["start_time"]:
        avg_time_per_image = (time.time() - GLOBAL_STATS["start_time"]) / GLOBAL_STATS['completed_images']
        if avg_time_per_image >= 60:
            time_per_image_str = f"{int(avg_time_per_image/60)}m {int(avg_time_per_image%60)}s"
        else:
            time_per_image_str = f"{avg_time_per_image:.1f}s"
    else:
        time_per_image_str = "N/A"

    # Calcola velocità media
    if GLOBAL_STATS['completed_images'] > 0 and GLOBAL_STATS["start_time"]:
        total_minutes = (time.time() - GLOBAL_STATS["start_time"]) / 60
        speed_avg = GLOBAL_STATS['completed_images'] / total_minutes if total_minutes > 0 else 0
    else:
        speed_avg = 0

    # Calcola costi finali
    cost_data = calculate_current_cost()

    # Prepara dict per la nuova funzione
    stats_summary = {
        'completed_prompts': GLOBAL_STATS["completed_prompts"],
        'total_prompts': GLOBAL_STATS["total_prompts"],
        'completed_images': GLOBAL_STATS["completed_images"],
        'total_images': GLOBAL_STATS["total_images"],
        'errors': len(GLOBAL_STATS["errors"]),
        'time_total': time_str,
        'time_per_image': time_per_image_str,
        'speed_avg': speed_avg,
        'timeout_count': GLOBAL_STATS.get("timeout_count", 0),
        'cost_total': cost_data['cost_eur'],
        'cost_per_image': cost_data['cost_per_image'],
        'zip_files': len(GLOBAL_STATS["dropbox_links"])
    }

    # **NUOVO: Usa la nuova funzione con riepilogo completo e link RunPod**
    if TELEGRAM_BOT_ENABLED and TELEGRAM_BOT_INSTANCE:
        send_telegram_final_summary(stats_summary)
        console.print("[green]✅ Notifica Telegram completa inviata con successo![/green]")
    else:
        # Fallback a email (versione semplificata)
        email_subject = "RunPod - Generazione Completata"
        email_body = f"""Generazione Social Media Completata!

STATISTICHE:
- Prompt: {stats_summary['completed_prompts']}/{stats_summary['total_prompts']}
- Immagini: {stats_summary['completed_images']}/{stats_summary['total_images']}
- Tempo totale: {stats_summary['time_total']}
- Costi: €{stats_summary['cost_total']:.3f}

Ferma il pod RunPod: {RUNPOD_CONSOLE_URL}"""

        if send_email(email_subject, email_body):
            console.print("[green]✅ Notifica email inviata con successo![/green]")
        else:
            console.print("[red]❌ Errore invio notifica (vedi log)[/red]")

    logger.info("=== PROGRAMMA COMPLETATO ===")
    log_function_exit("main", result="Processo completato")

if __name__ == "__main__":
    # Assicura esistenza directory locale come fallback
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    main()