#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script di test automatico per 2.Cropping_esteso.py
Simula input utente e testa tutte le nuove funzionalità
"""

import os
import sys
import subprocess

# Percorsi
BASE_DIR = "/Volumes/Dati/Dropbox/Applicazioni/+Batch generation"
INPUT_DIR = os.path.join(BASE_DIR, "test_input")
OUTPUT_DIR = os.path.join(BASE_DIR, "test_output")
SCRIPT_PATH = os.path.join(BASE_DIR, "2.Cropping_esteso.py")

print("="*60)
print("  🧪 TEST AUTOMATICO - 2.Cropping_esteso.py v2.1")
print("="*60)
print(f"\n📂 Input:  {INPUT_DIR}")
print(f"📂 Output: {OUTPUT_DIR}")
print(f"\n🔧 Configurazione test:")
print("   • Smart Carousel: SÌ")
print("   • Watermark: SÌ")
print("   • CTA Frame: SÌ")
print("   • Hashtag Style: soft")
print("   • Character: Aria Bloom")
print("   • Recursive: NO")
print("\n⏳ Avvio test in 3 secondi...\n")

import time
time.sleep(3)

# Simula input utente (risponde automaticamente ai prompt)
# NOTA: Questo script non può simulare tkinter dialog, quindi uso import diretto
print("🚀 Esecuzione diretta delle funzioni (bypass GUI)...\n")

# Importa modulo
sys.path.insert(0, BASE_DIR)
from importlib import import_module

# Carica il modulo (nota: questo caricherà anche le dipendenze)
print("📦 Caricamento dipendenze Smart Carousel...\n")

# Import manuale delle funzioni necessarie
import importlib.util
spec = importlib.util.spec_from_file_location("cropping", SCRIPT_PATH)
cropping = importlib.util.module_from_spec(spec)

# Esegui il modulo per caricare le funzioni
try:
    spec.loader.exec_module(cropping)
except SystemExit:
    pass  # Ignora exit dal __main__

print("\n✅ Modulo caricato con successo!")
print("\n" + "="*60)
print("  🎬 INIZIO ELABORAZIONE TEST")
print("="*60 + "\n")

# Esegui batch_process direttamente
stats = cropping.batch_process(
    input_dir=INPUT_DIR,
    output_dir=OUTPUT_DIR,
    templates=["9x16"],
    recursive=False,
    use_smart_carousel=True,
    enable_watermark=True,
    enable_cta_frame=True,
    hashtag_style="soft",
    character_name="Aria Bloom"
)

print("\n" + "="*60)
print("  📊 RISULTATI TEST")
print("="*60)
cropping.print_stats(stats, use_smart_carousel=True)

print("\n✅ TEST COMPLETATO!")
print(f"\n📂 Controlla i risultati in: {OUTPUT_DIR}\n")
