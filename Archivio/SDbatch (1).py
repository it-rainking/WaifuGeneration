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
import json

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
# CARICAMENTO CONFIGURAZIONE JSON
# =========================================================
def load_model_config():
    """Carica la configurazione dei modelli dal file JSON"""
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

# =========================================================
# VARIABILI DI DEFAULT
# =========================================================

# Lista plug-in disponibili - inizializzate con valori di fallback
LORA_OPTIONS = [
    "none (nessun LoRA)",
    "detail_enhancer (migliora dettagli)",
    "style_realistic (stile realistico)",
    "anime_style (stile anime)"
]

VAE_OPTIONS = [
    "auto (automatico)",
    "vae-ft-mse-840000-ema-pruned (standard)",
    "animevae (per anime)",
    "blessed2_vae (versatile)"
]

UPSCALER_OPTIONS = [
    "none (nessun upscaling)",
    "ESRGAN_4x (general purpose)",
    "RealESRGAN_x4plus (fotorealistico)",
    "RealESRGAN_x4plus_anime_6B (anime)",
    "LDSR (dettagli preservati)"
]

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
# SOSTITUISCI QUESTE CREDENZIALI CON QUELLE DELLA TUA APP DROPBOX
CLIENT_ID = "do7jidmz2zxyy7e"  # App Key dalla tua app Dropbox
CLIENT_SECRET = "3ug53hclqhf4cde"  # App Secret dalla tua app Dropbox
REDIRECT_URI = "https://localhost"  # URI di redirect (può essere fittizio)
CSV_FILE = "prompts.csv"
OUTPUT_DIR = "workspace/outputs"
DROPBOX_FOLDER = "/RunPod_SD_Outputs"
SD_API_BASE = "https://5e4580i13jalfk-3000.proxy.runpod.net"

# valori di fallback hardcoded
WIDTH = 1080
HEIGHT = 1920
STEPS = 32
CFG_SCALE = 7.5

# I parametri dal JSON verranno recuperati nel main() quando config_data sarà disponibile
UPSCALE = True
UPSCALE_FACTOR = 2
NUM_THREADS = 3  # prompt paralleli
MAX_THREADS_IMAGES = 5  # immagini parallele per prompt

SCHEDULERS = [
    "Euler (Standard, bilanciato, dettagli moderati)",
    "Euler_a (Variante antitetica di Euler, più cinematica)",
    "DDIM (Rapido, controllabile, leggermente morbido)",
    "LMS (Dettaglio più morbido, meno artefatti)",
    "Heun (Variante numerica simile a Euler, contrasto medio)",
    "DPM_2 (Alta fedeltà, buono per dettagli fini)",
    "DPM_2_a (Variante antitetica di DPM_2, colori più saturi)",
    "DPM++_2S (Versione avanzata, step stabili)",
    "DPM++_2M (Variante multistep, dettagli equilibrati)",
    "DPM++_SDE (Stile cinematografico, sfumature morbide)",
    "DDIM_ancestral (Generazioni più casuali ma artistiche)",
    "UniPC (Nuovo sampler, resa stabile e rapida)"
]

# =========================================================
# FUNZIONI DI AUTORIZZAZIONE DROPBOX
# =========================================================
def first_time_authorization():
    """Configurazione semplificata con token diretto"""
    rich_print_success("🔐 Configurazione token Dropbox")
    console.print()
    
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
    
    token = input("\n📥 Incolla qui il tuo token Dropbox: ").strip()
    
    if not token:
        raise ValueError("❌ Token vuoto inserito")
    
    # Testa il token
    if not test_token_validity(token):
        raise ValueError("❌ Token non valido")
    
    # Salva il token
    with open(DROPBOX_TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(token)
    
    rich_print_success("✅ Token salvato e verificato con successo!")
    return token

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
    """Carica il token Dropbox"""
    # Prima prova a leggere l'access token esistente
    if os.path.exists(DROPBOX_TOKEN_FILE):
        with open(DROPBOX_TOKEN_FILE, "r", encoding="utf-8") as f:
            token = f.read().strip()
        
        if token and test_token_validity(token):
            return token
        else:
            rich_print_warning("⚠️ Token scaduto o non valido. Richiedo nuovo token...")
    
    # Se non esiste o non è valido, richiedi nuovo token
    rich_print_warning("⚠️ Nessun token valido trovato. Configurazione necessaria.")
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
    payload = {"prompt": "test", "steps": 1}
    try:
        r = requests.post(endpoint, json=payload)
        if r.status_code == 200:
            rich_print_success("API SD raggiungibile")
            return True
        else:
            rich_print_error(f"API SD errore: {r.status_code}")
            return False
    except Exception as e:
        rich_print_error(f"Errore connessione SD: {e}")
        return False

def list_models():
    endpoint = f"{SD_API_BASE}/sdapi/v1/sd-models"
    r = requests.get(endpoint)
    r.raise_for_status()
    models = r.json()
    return [m['model_name'] for m in models]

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

def create_enhanced_vae_options(recommended_vae):
    """Crea lista VAE con raccomandazione evidenziata"""
    enhanced_options = []
    for vae in VAE_OPTIONS:
        if recommended_vae != "auto" and recommended_vae in vae:
            enhanced_options.append(f"{vae} [RACCOMANDATO]")
        else:
            enhanced_options.append(vae)
    
    return enhanced_options

def create_enhanced_upscaler_options(recommended_upscaler):
    """Crea lista upscaler con raccomandazione evidenziata"""
    enhanced_options = []
    for upscaler in UPSCALER_OPTIONS:
        if recommended_upscaler != "none" and recommended_upscaler in upscaler:
            enhanced_options.append(f"{upscaler} [RACCOMANDATO]")
        else:
            enhanced_options.append(upscaler)
    
    return enhanced_options

def choose_model():
    """Selezione modello con configurazione da JSON"""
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
            if "presets" in config_data:
                preset_count = len(config_data["presets"])
                presets_display = f"[dim green]{preset_count} preset configurati[/dim green]"
            else:
                presets_display = "[dim red]Nessun preset[/dim red]"
        else:
            config_display = "[red]✗ Non configurato[/red]"
            presets_display = "[dim red]Configurazione manuale[/dim red]"
            
        table.add_row(
            str(idx+1),
            model[:45] + ("..." if len(model) > 45 else ""),
            config_display,
            presets_display
        )
    
    console.print(create_parameter_panel("Selezione Modello AI", table, "cyan"))
    
    # Info aggiuntiva sulla configurazione JSON
    console.print(Panel(
        "[bold cyan]ℹ️  Informazioni configurazione JSON:[/bold cyan]\n"
        "• [green]✓ Configurato[/green]: Preset, VAE e LoRA ottimizzati automaticamente\n"  
        "• [red]✗ Non configurato[/red]: Utilizzerà configurazione manuale standard\n"
        "• I modelli configurati offrono un'esperienza ottimizzata\n\n"
        "[dim]La configurazione viene caricata da model_config.json[/dim]",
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
        
        # Mostra riepilogo selezione
        console.print()
        console.print(f"[green]✓ Modello selezionato:[/green] [white]{selected_model}[/white]")
        if config_name:
            console.print(f"[green]✓ Configurazione:[/green] [white]{config_name}[/white]")
            if "presets" in config_data:
                console.print(f"[green]✓ Preset disponibili:[/green] [dim]{len(config_data['presets'])} configurati[/dim]")
        else:
            console.print(f"[yellow]⚠️ Configurazione:[/yellow] [dim]Standard (non ottimizzata)[/dim]")
        console.print()
        
        return selected_model, config_name, config_data
    except:
        rich_print_warning("Input non valido, uso il primo modello")
        selected_model = models[0]
        config_name, config_data = match_model_to_config(selected_model, model_config)
        return selected_model, config_name, config_data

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
    """Selezione LoRA con descrizioni"""
    return choose_from_list_rich(LORA_OPTIONS, "LoRA", default_idx=0, style="magenta")

def choose_vae_with_recommendation(config_data):
    """Selezione VAE con raccomandazione dalla configurazione JSON"""
    recommended_vae = get_recommended_vae(config_data)
    enhanced_vae_options = create_enhanced_vae_options(recommended_vae)
    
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
    
    return choose_from_list_rich(enhanced_vae_options, "VAE", default_idx=default_idx, style="yellow")

def choose_upscaler_with_recommendation(config_data):
    """Selezione Upscaler con raccomandazione dalla configurazione JSON"""
    recommended_upscaler = get_recommended_upscaler(config_data)
    enhanced_upscaler_options = create_enhanced_upscaler_options(recommended_upscaler)
    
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
    
    if upscaler != "none":
        upscale_factor = FloatPrompt.ask(
            "[red]Fattore di upscaling (1.5-4.0)[/red]", 
            default=2.0
        )
        return upscaler, upscale_factor
    return upscaler, 1.0

def generate_image(prompt, sd_endpoint, scheduler, style_preset, lora=None, vae=None, upscaler=None, **params):
    """Generazione immagine con parametri standard sicuri"""
    
    # Mapping per valori sicuri
    safe_schedulers = {
        "Euler": "Euler",
        "Euler_a": "Euler a", 
        "DDIM": "DDIM",
        "LMS": "LMS",
        "Heun": "Heun",
        "DPM_2": "DPM2",
        "DPM_2_a": "DPM2 a",
        "DPM++_2S": "DPM++ 2S a",
        "DPM++_2M": "DPM++ 2M",
        "DPM++_SDE": "DPM++ SDE"
    }
    
    # Estrai nome base del scheduler
    scheduler_name = scheduler.split()[0] if scheduler else "Euler"
    safe_scheduler = safe_schedulers.get(scheduler_name, "Euler")
    
    # Payload base
    payload = {
        "prompt": prompt,
        "steps": params.get('steps', STEPS),
        "cfg_scale": params.get('cfg_scale', CFG_SCALE),
        "width": params.get('width', WIDTH),
        "height": params.get('height', HEIGHT),
        "sampler_name": safe_scheduler,
        "seed": -1
    }
    
    # Aggiungi parametri avanzati solo se non sono "none" o "auto"
    if lora and lora != "none" and not lora.startswith("none"):
        # Estrai solo il nome base del LoRA
        lora_name = lora.split()[0]
        if lora_name != "none":
            payload["override_settings"] = payload.get("override_settings", {})
            payload["override_settings"]["sd_lora"] = lora_name
    
    if vae and vae != "auto" and not vae.startswith("auto"):
        vae_name = vae.split()[0] 
        if vae_name != "auto":
            payload["override_settings"] = payload.get("override_settings", {})
            payload["override_settings"]["sd_vae"] = vae_name
    
    if upscaler and upscaler != "none" and not upscaler.startswith("none"):
        upscaler_name = upscaler.split()[0]
        if upscaler_name != "none":
            payload["enable_hr"] = True
            payload["hr_upscaler"] = upscaler_name
            payload["hr_scale"] = params.get('upscale_factor', 2.0)
    
    # Aggiungi negative prompt se presente nel prompt
    if "|||" in prompt:
        positive, negative = prompt.split("|||", 1)
        payload["prompt"] = positive.strip()
        payload["negative_prompt"] = negative.strip()
    
    try:
        console.print(f"[yellow]🔧 Test con parametri standard: {payload}[/yellow]")
        r = requests.post(sd_endpoint, json=payload, timeout=300)
        
        console.print(f"[dim]Status: {r.status_code}[/dim]")
        
        if r.status_code == 500:
            console.print(f"[red]Errore 500 - Dettagli:[/red]")
            try:
                error_text = r.text[:1000]  # Primi 1000 caratteri
                console.print(f"[red]{error_text}[/red]")
            except:
                console.print(f"[red]Impossibile leggere dettagli errore[/red]")
            
            raise RuntimeError(f"Server Error 500 - Verificare configurazione server SD")
        
        r.raise_for_status()
        data = r.json()
        
        if "images" not in data or not data["images"]:
            raise RuntimeError("Nessuna immagine generata")
            
        return base64.b64decode(data["images"][0])
        
    except requests.exceptions.Timeout:
        error_msg = "Timeout generazione (>5min)"
        GLOBAL_STATS["errors"].append(error_msg)
        raise RuntimeError(error_msg)
    except requests.exceptions.RequestException as e:
        error_msg = f"Errore connessione: {str(e)}"
        GLOBAL_STATS["errors"].append(error_msg)
        raise RuntimeError(error_msg)
    except Exception as e:
        error_msg = f"Errore: {str(e)}"
        GLOBAL_STATS["errors"].append(error_msg)
        raise RuntimeError(error_msg)

def save_and_zip(images, prompt, seed):
    """Salva immagini e crea ZIP con gestione errori migliorata"""
    # Nome sicuro per file e cartelle
    safe_prompt = "".join(c for c in prompt if c.isalnum() or c in " -_").rstrip()[:50]
    safe_prompt = safe_prompt.replace(" ", "_")
    
    folder = os.path.join(OUTPUT_DIR, safe_prompt)
    os.makedirs(folder, exist_ok=True)
    
    saved_files = []
    
    # Salva ogni immagine
    for i, img_bytes in enumerate(images):
        if img_bytes:  # Controlla che l'immagine non sia None
            fname = os.path.join(folder, f"{safe_prompt}_{i+1:02d}.png")
            try:
                with open(fname, "wb") as f:
                    f.write(img_bytes)
                saved_files.append(fname)
            except Exception as e:
                console.print(f"[red]Errore salvataggio immagine {i+1}: {e}[/red]")
    
    if not saved_files:
        raise RuntimeError("Nessuna immagine da salvare")
    
    # Crea ZIP
    timestamp = int(time.time())
    zip_filename = os.path.join(OUTPUT_DIR, f"{safe_prompt}_[SEED_{seed}]_[{timestamp}].zip")
    
    with zipfile.ZipFile(zip_filename, "w", zipfile.ZIP_DEFLATED) as zipf:
        for fname in saved_files:
            zipf.write(fname, os.path.basename(fname))
    
    return zip_filename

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

def process_prompt(prompt, num_images, sd_endpoint, token, scheduler, style_preset, 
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
                    prompt, sd_endpoint, scheduler, style_preset, 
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
            zip_path = save_and_zip(successful_images, prompt, seed)
            upload_dropbox(zip_path, token)
            
            # Genera link Dropbox
            dropbox_path = f"{DROPBOX_FOLDER}/{os.path.basename(zip_path)}"
            GLOBAL_STATS["generated_files"].append(zip_path)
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
    
    console.print("\n[green]✓ Connessioni verificate con successo![/green]\n")
    
    # Selezione modello e caricamento configurazione
    model, config_name, config_data = choose_model()
    
    # Crea preset options dalla configurazione JSON o usa default
    if config_data and "presets" in config_data:
        preset_options = create_preset_options_from_config(config_data)
        default_preset_idx = get_default_preset_index(config_data, preset_options)
        preset_title = f"Style preset (configurato per {config_name})" if config_name else "Style preset"
    else:
        # Fallback ai preset hardcoded originali se non c'è configurazione JSON
        preset_options = [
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
        default_preset_idx = 0
        preset_title = "Style preset (configurazione standard)"
    
    # Selezione scheduler e preset
    scheduler = choose_from_list_rich(SCHEDULERS, "Scheduler", default_idx=0)
    style_preset = choose_from_list_rich(
        preset_options, 
        preset_title, 
        default_idx=default_preset_idx,
        style="magenta"
    )
    
    # Parametri con valori standard sicuri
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
        
        # Usa valori standard sicuri invece delle funzioni di scelta complesse
        console.print("[yellow]⚡ Usando configurazione standard per compatibilità API[/yellow]")
        lora = "none"  # Nessun LoRA per ora
        vae = "auto"   # VAE automatico
        upscaler = "none"  # Nessun upscaling per ora
        upscale_factor = 1.0
        
    else:
        console.print("[dim]Utilizzo parametri di default con valori standard sicuri[/dim]\n")
        
        # Valori standard sicuri
        lora = "none"
        vae = "auto"
        upscaler = "none" 
        upscale_factor = 1.0
        params = {}
        
        console.print(Panel(
            f"[bold green]🤖 Configurazione standard sicura:[/bold green]\n"
            f"• Dimensioni: {WIDTH}x{HEIGHT}\n"
            f"• Steps: {STEPS}\n"
            f"• CFG Scale: {CFG_SCALE}\n"
            f"• Sampler: Euler (standard)\n"
            f"• LoRA: {lora}\n"
            f"• VAE: {vae}\n"
            f"• Upscaler: {upscaler}",
            title="[green]Parametri Sicuri[/green]",
            style="green"
        ))
    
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
                    scheduler, style_preset, lora, vae, upscaler,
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
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    main()