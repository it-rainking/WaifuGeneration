#!/usr/bin/env python3
"""
Script per riorganizzare le sottocartelle:
- Cancella cartelle PNG
- Cancella file .txt
- Sposta file da JPG alla sottocartella padre
- Cancella cartella JPG
"""

import os
import shutil
import sys
from pathlib import Path


def check_dependencies():
    """
    Verifica che tutte le dipendenze necessarie siano disponibili.
    """
    print("Verificando dipendenze...")

    # Verifica moduli standard (dovrebbero sempre essere presenti)
    required_modules = {
        'os': 'Modulo OS',
        'shutil': 'Modulo shutil',
        'pathlib': 'Modulo pathlib',
        'tkinter': 'Tkinter (GUI)'
    }

    missing = []
    for module_name, description in required_modules.items():
        try:
            __import__(module_name)
            print(f"  ✓ {description}")
        except ImportError:
            print(f"  ✗ {description} - NON TROVATO")
            missing.append(module_name)

    if missing:
        print(f"\n⚠ ERRORE: Moduli mancanti: {', '.join(missing)}")
        if 'tkinter' in missing:
            print("\nPer installare tkinter su macOS:")
            print("  - Se usi Python da Homebrew: brew install python-tk")
            print("  - Oppure usa il Python di sistema che ha tkinter incluso")
        return False

    print("✓ Tutte le dipendenze sono disponibili\n")
    return True


def select_folder_gui():
    """
    Apre una finestra di dialogo per selezionare la cartella principale.

    Returns:
        Path object della cartella selezionata, o None se annullato
    """
    try:
        import tkinter as tk
        from tkinter import filedialog

        # Crea una finestra root nascosta
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)

        # Apri il dialogo di selezione cartella
        folder_path = filedialog.askdirectory(
            title="Seleziona la cartella principale da riorganizzare",
            mustexist=True
        )

        root.destroy()

        if folder_path:
            return Path(folder_path)
        return None

    except Exception as e:
        print(f"Errore nell'apertura della GUI: {e}")
        return None


def reorganize_subfolder(subfolder_path, level=0):
    """
    Riorganizza una singola sottocartella in modo ricorsivo.

    Args:
        subfolder_path: Path object della sottocartella da processare
        level: Livello di profondità (per l'indentazione dell'output)
    """
    indent = "  " * level
    print(f"\n{indent}Processando: {subfolder_path.name}")

    # Percorsi delle cartelle e file da gestire
    png_folder = subfolder_path / "PNG"
    jpg_folder = subfolder_path / "JPG"

    # 1. Cancella cartella PNG se presente
    if png_folder.exists() and png_folder.is_dir():
        print(f"{indent}  - Cancellando cartella PNG...")
        shutil.rmtree(png_folder)

    # 2. Cancella file .txt se presente
    txt_files = list(subfolder_path.glob("*.txt"))
    for txt_file in txt_files:
        print(f"{indent}  - Cancellando file: {txt_file.name}")
        txt_file.unlink()

    # 3. Sposta file da JPG alla sottocartella e cancella JPG
    if jpg_folder.exists() and jpg_folder.is_dir():
        # Sposta tutti i file dalla cartella JPG
        jpg_files = [f for f in jpg_folder.iterdir() if f.is_file()]

        if jpg_files:
            print(f"{indent}  - Spostando {len(jpg_files)} file da JPG/...")
            for file in jpg_files:
                destination = subfolder_path / file.name
                shutil.move(str(file), str(destination))
                print(f"{indent}    • {file.name}")

        # Cancella la cartella JPG (ora vuota)
        print(f"{indent}  - Cancellando cartella JPG...")
        shutil.rmtree(jpg_folder)

    print(f"{indent}  ✓ Completato: {subfolder_path.name}")

    # 4. RICORSIONE: processa tutte le sottocartelle
    subfolders = [f for f in subfolder_path.iterdir() if f.is_dir() and not f.name.startswith('.')]
    if subfolders:
        print(f"{indent}  → Trovate {len(subfolders)} sottocartelle, elaborazione ricorsiva...")
        for sub in subfolders:
            try:
                reorganize_subfolder(sub, level + 1)
            except Exception as e:
                print(f"{indent}  ✗ ERRORE processando {sub.name}: {e}")


def main():
    print("=" * 60)
    print("RIORGANIZZAZIONE CARTELLE - JPG/PNG/TXT")
    print("=" * 60)
    print()

    # 1. Verifica dipendenze
    if not check_dependencies():
        sys.exit(1)

    # 2. Seleziona cartella tramite GUI
    print("Apertura finestra di selezione cartella...")
    main_folder = select_folder_gui()

    if main_folder is None:
        print("Operazione annullata dall'utente.")
        sys.exit(0)

    print(f"\nCartella selezionata: {main_folder}")
    print("=" * 60)

    # 3. Verifica che la cartella esista
    if not main_folder.exists() or not main_folder.is_dir():
        print(f"⚠ ERRORE: La cartella selezionata non esiste o non è una directory!")
        sys.exit(1)

    # 4. Trova tutte le sottocartelle (solo livello 1)
    subfolders = [f for f in main_folder.iterdir() if f.is_dir() and not f.name.startswith('.')]

    if not subfolders:
        print("Nessuna sottocartella trovata!")
        return

    print(f"\nTrovate {len(subfolders)} sottocartelle da processare:")
    for i, subfolder in enumerate(subfolders, 1):
        print(f"  {i}. {subfolder.name}")

    # 5. Chiedi conferma
    print()
    response = input("Vuoi procedere con la riorganizzazione? (s/n): ")
    if response.lower() != 's':
        print("Operazione annullata.")
        return

    # 6. Processa ogni sottocartella
    print("\nInizio elaborazione...")
    for subfolder in subfolders:
        try:
            reorganize_subfolder(subfolder)
        except Exception as e:
            print(f"  ✗ ERRORE processando {subfolder.name}: {e}")

    print("\n" + "=" * 60)
    print("✓ Operazione completata!")
    print("=" * 60)


if __name__ == "__main__":
    main()
