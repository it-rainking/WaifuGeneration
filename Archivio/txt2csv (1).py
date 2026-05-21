#!/usr/bin/env python3
"""
Script semplice per convertire file TXT in CSV per SD Batch Generator
Prende un file TXT con una stringa per riga e crea un CSV con colonne prompt,num_images
"""

import sys
import subprocess

# Verifica e installa pandas se necessario
def ensure_pandas():
    try:
        import pandas as pd
        return pd
    except ImportError:
        print("📦 Installazione pandas...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pandas"])
        import pandas as pd
        print("✅ Pandas installato!")
        return pd

def main():
    print("🎨 Convertitore TXT -> CSV semplice")
    print("=" * 40)
    
    # File fissi
    input_file = "promptTXT.txt"
    output_file = "prompts.csv"
    
    print(f"📂 Lettura file: {input_file}")
    
    # Verifica esistenza file
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
    except FileNotFoundError:
        print(f"❌ File non trovato: {input_file}")
        print("💡 Assicurati che il file 'pomptTXT.txt' sia nella stessa cartella")
        return
    except Exception as e:
        print(f"❌ Errore lettura file: {e}")
        return
    
    print(f"📋 Trovate {len(lines)} righe")
    
    # Numero immagini
    try:
        num_images = int(input("🔢 Numero immagini per ogni prompt: "))
    except ValueError:
        print("❌ Valore non valido")
        return
    
    # Installa pandas e crea CSV
    pd = ensure_pandas()
    
    data = []
    for line in lines:
        if line:  # Solo righe non vuote
            data.append({
                "prompt": line,
                "num_images": num_images
            })
    
    # Salva CSV
    try:
        df = pd.DataFrame(data)
        df.to_csv(output_file, index=False, encoding='utf-8')
        print(f"✅ File salvato: {output_file}")
        print(f"📊 {len(data)} prompt, {len(data) * num_images} immagini totali")
    except Exception as e:
        print(f"❌ Errore salvataggio: {e}")

if __name__ == "__main__":
    main()