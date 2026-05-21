#!/usr/bin/env python3
"""
Script per controllare la configurazione disponibile sul server Stable Diffusion
Verifica: modelli, samplers, VAE, upscaler, LoRA disponibili
"""

import requests
import json
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns

console = Console()

# URL base del server SD (modificalo se necessario)
SD_API_BASE = "https://5e4580i13jalfk-3000.proxy.runpod.net"

def check_api_endpoint(endpoint, description):
    """Controlla se un endpoint API è raggiungibile"""
    try:
        response = requests.get(endpoint, timeout=10)
        if response.status_code == 200:
            console.print(f"[green]✓ {description}[/green]")
            return response.json()
        else:
            console.print(f"[red]✗ {description} - Status: {response.status_code}[/red]")
            return None
    except Exception as e:
        console.print(f"[red]✗ {description} - Errore: {str(e)}[/red]")
        return None

def display_list_table(title, items, style="cyan"):
    """Mostra una lista di elementi in una tabella"""
    if not items:
        console.print(f"[red]Nessun {title.lower()} trovato[/red]")
        return
    
    table = Table(title=f"[bold {style}]{title}[/bold {style}]")
    table.add_column("#", justify="center", style="dim", width=4)
    table.add_column("Nome", style="white")
    table.add_column("Dettagli", style="dim")
    
    for i, item in enumerate(items, 1):
        if isinstance(item, dict):
            name = item.get('name', item.get('model_name', str(item)))
            details = item.get('filename', item.get('title', ''))
        else:
            name = str(item)
            details = ""
        
        table.add_row(str(i), name[:50], details[:30])
    
    console.print(table)
    console.print()

def main():
    console.print(Panel(
        "[bold cyan]🔍 SD Configuration Inspector[/bold cyan]\n"
        "[dim]Verifica la configurazione disponibile sul server Stable Diffusion[/dim]",
        title="[blue]Analisi Configurazione[/blue]",
        style="blue"
    ))
    console.print()
    
    # Test connessione base
    console.print("[yellow]📡 Test connessione server...[/yellow]")
    base_test = check_api_endpoint(f"{SD_API_BASE}/", "Connessione base")
    console.print()
    
    # 1. Controlla modelli disponibili
    console.print("[yellow]🤖 Controllo modelli disponibili...[/yellow]")
    models = check_api_endpoint(f"{SD_API_BASE}/sdapi/v1/sd-models", "Modelli SD")
    if models:
        display_list_table("🤖 Modelli disponibili", models, "green")
    
    # 2. Controlla samplers
    console.print("[yellow]⚙️ Controllo samplers disponibili...[/yellow]")
    samplers = check_api_endpoint(f"{SD_API_BASE}/sdapi/v1/samplers", "Samplers")
    if samplers:
        sampler_names = [s.get('name', str(s)) for s in samplers]
        display_list_table("⚙️ Samplers disponibili", sampler_names, "cyan")
    
    # 3. Controlla upscaler
    console.print("[yellow]🔍 Controllo upscaler disponibili...[/yellow]")
    upscalers = check_api_endpoint(f"{SD_API_BASE}/sdapi/v1/upscalers", "Upscalers")
    if upscalers:
        upscaler_names = [u.get('name', str(u)) for u in upscalers]
        display_list_table("🔍 Upscalers disponibili", upscaler_names, "red")
    
    # 4. Controlla VAE
    console.print("[yellow]🎨 Controllo VAE disponibili...[/yellow]")
    vae_list = check_api_endpoint(f"{SD_API_BASE}/sdapi/v1/sd-vae", "VAE")
    if vae_list:
        display_list_table("🎨 VAE disponibili", vae_list, "yellow")
    
    # 5. Controlla LoRA (potrebbe non essere supportato)
    console.print("[yellow]✨ Controllo LoRA disponibili...[/yellow]")
    lora_list = check_api_endpoint(f"{SD_API_BASE}/sdapi/v1/loras", "LoRA")
    if lora_list:
        display_list_table("✨ LoRA disponibili", lora_list, "magenta")
    
    # 6. Controlla configurazione generale
    console.print("[yellow]⚙️ Controllo configurazione generale...[/yellow]")
    config = check_api_endpoint(f"{SD_API_BASE}/sdapi/v1/options", "Configurazione")
    if config:
        # Mostra solo alcune opzioni chiave
        important_keys = [
            'sd_model_checkpoint', 'sd_vae', 'CLIP_stop_at_last_layers',
            'samples_save', 'samples_format', 'grid_save'
        ]
        
        config_table = Table(title="[bold blue]⚙️ Configurazione attuale[/bold blue]")
        config_table.add_column("Opzione", style="cyan")
        config_table.add_column("Valore", style="yellow")
        
        for key in important_keys:
            if key in config:
                value = str(config[key])[:50]
                config_table.add_row(key, value)
        
        console.print(config_table)
        console.print()
    
    # 7. Test endpoint txt2img con payload minimale
    console.print("[yellow]🧪 Test endpoint txt2img...[/yellow]")
    test_payload = {
        "prompt": "test",
        "steps": 1,
        "width": 512,
        "height": 512,
        "cfg_scale": 7
    }
    
    try:
        response = requests.post(
            f"{SD_API_BASE}/sdapi/v1/txt2img", 
            json=test_payload, 
            timeout=10
        )
        if response.status_code == 200:
            console.print("[green]✓ Endpoint txt2img funziona correttamente[/green]")
        else:
            console.print(f"[red]✗ Endpoint txt2img - Status: {response.status_code}[/red]")
            console.print(f"[dim]Risposta: {response.text[:200]}...[/dim]")
    except Exception as e:
        console.print(f"[red]✗ Test txt2img fallito: {str(e)}[/red]")
    
    console.print()
    
    # Riepilogo finale
    console.print(Panel(
        "[bold green]✅ Analisi completata![/bold green]\n\n"
        "[cyan]💡 Suggerimenti:[/cyan]\n"
        "• Usa solo samplers dalla lista sopra\n"
        "• Verifica che gli upscaler siano disponibili prima dell'uso\n" 
        "• Controlla che i VAE siano caricati correttamente\n"
        "• Se LoRA non è supportato, usa 'none' o rimuovi dal payload",
        title="[green]Riepilogo[/green]",
        style="green"
    ))

if __name__ == "__main__":
    main()