#!/usr/bin/env python3
"""Quick test - 1 immagine sola"""
import sys
import os

# Setup paths
sys.path.insert(0, "/Volumes/Dati/Dropbox/Applicazioni/+Batch generation")
os.chdir("/Volumes/Dati/Dropbox/Applicazioni/+Batch generation")

# Import diretto (senza eseguire __main__)
import importlib.util
spec = importlib.util.spec_from_file_location("cropping", "2.Cropping_esteso.py")
cropping = importlib.util.module_from_spec(spec)

print("📦 Caricamento modulo...")
# Carica senza eseguire __main__
import sys
old_argv = sys.argv
sys.argv = ["cropping"]  # Simula nessun argomento
try:
    spec.loader.exec_module(cropping)
except SystemExit:
    pass
sys.argv = old_argv

print("✅ Modulo caricato!\n")
print("="*60)
print("  🎬 TEST: 1 immagine, tutte le funzionalità attive")
print("="*60 + "\n")

# Esegui
stats = cropping.batch_process(
    input_dir="test_input",
    output_dir="test_output",
    templates=["9x16"],
    recursive=False,
    use_smart_carousel=True,
    enable_watermark=True,
    enable_cta_frame=True,
    hashtag_style="soft",
    character_name="Aria Bloom"
)

print("\n" + "="*60)
print("  📊 RISULTATI")
print("="*60)
cropping.print_stats(stats, use_smart_carousel=True)
print("\n✅ FATTO!\n")
