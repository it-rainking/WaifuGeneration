#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import importlib
import subprocess
import sys
import os

print("\n" + "="*60)
print("  📝  SPLIT TXT - Divisione e Mescolamento Prompt")
print("="*60 + "\n")

# === FUNZIONE PER CONTROLLARE E INSTALLARE DIPENDENZE ===
def ensure_dependencies():
    """Verifica e installa tutte le dipendenze necessarie."""
    print("🔍 Verifica dipendenze in corso...\n")

    # Moduli standard (già inclusi in Python)
    standard_modules = ["random", "math", "csv", "datetime"]
    for module in standard_modules:
        try:
            importlib.import_module(module)
            print(f"✅ Modulo standard '{module}' disponibile")
        except ImportError:
            print(f"❌ Errore: modulo standard '{module}' non trovato")
            sys.exit(1)

    # tkinter (per GUI)
    try:
        import tkinter
        print(f"✅ tkinter disponibile")
    except ImportError:
        print("❌ tkinter non trovato. tkinter è incluso in Python standard.")
        print("   Se manca, reinstalla Python da python.org")
        sys.exit(1)

    print("\n✅ Tutte le dipendenze sono soddisfatte!\n")

ensure_dependencies()

# === IMPORT DOPO LA VERIFICA ===
import random
import math
import csv
from datetime import datetime
import tkinter as tk
from tkinter import filedialog

# === FUNZIONI UTILITY ===
def select_file():
    """Apre GUI per selezionare il file di input."""
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    file_path = filedialog.askopenfilename(
        title="Seleziona il file di prompt da dividere",
        filetypes=[("File di testo", "*.txt"), ("Tutti i file", "*.*")]
    )
    root.destroy()
    return file_path

def get_lines_per_file():
    """Chiede all'utente quante righe per file."""
    while True:
        try:
            lines = input("📊 Quante righe per file? (default: 20): ").strip()
            if lines == "":
                return 20
            lines = int(lines)
            if lines > 0:
                return lines
            else:
                print("❌ Inserisci un numero positivo!")
        except ValueError:
            print("❌ Inserisci un numero valido!")

def generate_log(log_data, output_dir):
    """Genera file di log con corrispondenze."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = os.path.join(output_dir, f"split_log_{timestamp}.csv")

    with open(log_filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['original_line', 'original_text', 'output_file', 'new_line', 'new_position']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(log_data)

    print(f"\n📄 Log salvato: {log_filename}")
    return log_filename

# === MAIN ===
def main():
    # Selezione file input
    print("📁 Seleziona il file di prompt da dividere...")
    input_file = select_file()

    if not input_file:
        print("❌ Nessun file selezionato. Uscita.")
        sys.exit(1)

    print(f"   ✅ File selezionato: {os.path.basename(input_file)}\n")

    # Scelta numero righe per file
    lines_per_file = get_lines_per_file()
    print(f"   ✅ Righe per file: {lines_per_file}\n")

    # Crea cartella output nella stessa directory del file input
    input_dir = os.path.dirname(input_file)
    input_basename = os.path.splitext(os.path.basename(input_file))[0]
    output_dir = os.path.join(input_dir, f"{input_basename}_split")
    os.makedirs(output_dir, exist_ok=True)

    print(f"📂 Output in: {output_dir}\n")
    print("="*60)
    print("  🚀 INIZIO ELABORAZIONE")
    print("="*60 + "\n")

    # === LETTURA DEL FILE ===
    with open(input_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    total_lines = len(lines)
    print(f"📊 Totale righe da processare: {total_lines}")

    # === AGGIUNTA NUMERI DI RIGA ORIGINALI ===
    indexed_lines = [(i + 1, line) for i, line in enumerate(lines)]

    # === MESCOLAMENTO CASUALE ===
    random.shuffle(indexed_lines)
    print("🔀 Righe mescolate casualmente")

    # === CALCOLO NUMERO DI FILE ===
    num_files = math.ceil(len(indexed_lines) / lines_per_file)
    print(f"📁 Verranno creati {num_files} file\n")

    # === CREAZIONE FILE DIVISI ===
    log_data = []
    output_prefix = "prompts_"

    for i in range(num_files):
        start = i * lines_per_file
        end = start + lines_per_file
        chunk = indexed_lines[start:end]

        output_filename = f"{output_prefix}{i + 1:03d}.txt"
        output_path = os.path.join(output_dir, output_filename)

        with open(output_path, "w", encoding="utf-8") as out:
            for new_position, (original_number, text) in enumerate(chunk, start=1):
                out.write(f"{text.rstrip()}\n")

                # Aggiungi al log
                log_data.append({
                    'original_line': original_number,
                    'original_text': text.rstrip()[:50] + "..." if len(text) > 50 else text.rstrip(),
                    'output_file': output_filename,
                    'new_line': new_position,
                    'new_position': f"{output_filename}:{new_position}"
                })

        print(f"  ✅ Creato {output_filename} con {len(chunk)} righe")

    # Genera log
    log_path = generate_log(log_data, output_dir)

    print("\n" + "="*60)
    print("  ✅ COMPLETATO CON SUCCESSO")
    print("="*60)
    print(f"\n📊 Statistiche:")
    print(f"   • Righe totali processate: {total_lines}")
    print(f"   • File generati: {num_files}")
    print(f"   • Righe per file: ~{lines_per_file}")
    print(f"   • Output directory: {output_dir}")
    print(f"   • Log: {os.path.basename(log_path)}")
    print("\n")

if __name__ == "__main__":
    main()