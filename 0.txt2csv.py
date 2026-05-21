#!/usr/bin/env python3
"""
🎨 TXT to CSV Converter per SD Batch Generator
Versione ottimizzata per workflow A1111 con quote wrapping automatico
"""

import sys
import subprocess
import logging
from pathlib import Path
from typing import List
import tkinter as tk
from tkinter import filedialog

# Setup logging professionale ma semplice
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SimpleTxtToCsv:
    """Convertitore TXT->CSV ottimizzato per pipeline A1111"""
    
    def __init__(self):
        # Lista encoding per compatibilità globale
        # L'ordine è importante: UTF-8 prima (più comune), poi fallback
        self.encodings = ['utf-8', 'utf-16', 'latin-1', 'cp1252']
        self.pd = self._ensure_pandas()
    
    def _ensure_pandas(self):
        """Installa pandas solo se necessario, con logging chiaro"""
        try:
            import pandas as pd
            logger.info("✅ Pandas già disponibile")
            return pd
        except ImportError:
            logger.info("📦 Pandas non trovato, installazione in corso...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "pandas"])
                import pandas as pd
                logger.info("✅ Pandas installato con successo!")
                return pd
            except Exception as e:
                logger.error(f"❌ Errore installazione pandas: {e}")
                raise
    
    def read_file_safe(self, file_path: str) -> List[str]:
        """
        Lettura sicura del file con fallback multipli encoding.
        Questo risolve il problema comune quando ricevi file da sistemi diversi:
        - Windows spesso usa CP1252 
        - Mac/Linux usano UTF-8
        - File legacy potrebbero essere Latin-1
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"❌ File non trovato: {file_path}")
        
        # Prova ogni encoding finché non trova quello giusto
        last_error = None
        for encoding in self.encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    lines = [line.strip() for line in f.readlines() if line.strip()]
                
                logger.info(f"📂 File '{file_path.name}' letto con encoding: {encoding}")
                logger.info(f"📋 Trovate {len(lines)} righe valide")
                return lines
                
            except UnicodeDecodeError as e:
                last_error = e
                logger.debug(f"⚠️ Encoding {encoding} fallito, provo il prossimo...")
                continue
            except Exception as e:
                logger.error(f"❌ Errore inaspettato durante lettura: {e}")
                raise
        
        # Se arriviamo qui, nessun encoding ha funzionato
        raise ValueError(f"❌ Impossibile leggere il file con nessuno degli encoding supportati. Ultimo errore: {last_error}")
    
    def wrap_prompts_with_quotes(self, prompts: List[str]) -> List[str]:
        """
        Aggiunge virgolette a ogni prompt per garantire parsing corretto in A1111.
        
        Perché è necessario:
        - I prompt spesso contengono virgole: "red car, sunny day, photorealistic"
        - Senza quote, il CSV parser interpreta ogni virgola come separatore
        - Con quote: "red car, sunny day, photorealistic" viene trattato come singolo campo
        """
        wrapped_prompts = []
        
        for prompt in prompts:
            # Rimuovi eventuali quote già presenti per evitare doppie quote
            cleaned_prompt = prompt.strip('"\'')
            
            # Aggiungi quote solo se il prompt non è vuoto
            if cleaned_prompt:
                wrapped_prompt = f'"{cleaned_prompt}"'
                wrapped_prompts.append(wrapped_prompt)
                logger.debug(f"Quote aggiunte: {cleaned_prompt[:50]}...")
        
        logger.info(f"✅ Quote aggiunte a {len(wrapped_prompts)} prompt")
        return wrapped_prompts

    def validate_prompts(self, prompts: List[str]) -> tuple[List[str], List[str]]:
        """
        Valida i prompt e ritorna una tupla (prompt_validi, prompt_problematici).

        Criteri di validazione:
        - Prompt non vuoti
        - Lunghezza ragionevole (minimo 5 caratteri)
        - Non solo spazi o caratteri speciali
        """
        valid_prompts = []
        problematic_prompts = []

        for i, prompt in enumerate(prompts, 1):
            # Controllo base: prompt vuoto
            if not prompt.strip():
                problematic_prompts.append(f"Riga {i}: prompt vuoto")
                continue

            # Controllo lunghezza minima
            if len(prompt.strip()) < 5:
                problematic_prompts.append(f"Riga {i}: troppo corto ('{prompt.strip()}')")
                continue

            # Controllo solo caratteri speciali
            cleaned = ''.join(c for c in prompt if c.isalnum() or c.isspace())
            if len(cleaned.strip()) < 3:
                problematic_prompts.append(f"Riga {i}: solo caratteri speciali ('{prompt[:20]}...')")
                continue

            # Prompt valido
            valid_prompts.append(prompt.strip())

        logger.info(f"✅ Validazione completata: {len(valid_prompts)} validi, {len(problematic_prompts)} problematici")
        return valid_prompts, problematic_prompts

    def detect_and_handle_duplicates(self, prompts: List[str]) -> List[str]:
        """
        Rileva e rimuove i duplicati dai prompt, mantenendo l'ordine di apparizione.
        Confronto case-insensitive per evitare duplicati sottili.
        """
        unique_prompts = []
        seen_prompts = set()

        for prompt in prompts:
            # Normalizza per il confronto (lowercase, strip spazi)
            normalized = prompt.lower().strip()

            if normalized not in seen_prompts:
                seen_prompts.add(normalized)
                unique_prompts.append(prompt)  # Mantieni la versione originale

        duplicates_removed = len(prompts) - len(unique_prompts)
        if duplicates_removed > 0:
            logger.info(f"🧹 Rimossi {duplicates_removed} duplicati")

        return unique_prompts

    def show_preview(self, prompts: List[str], num_images: int, output_file: str) -> bool:
        """
        Mostra un'anteprima dei prompt che verranno processati e chiede conferma.
        Ritorna True se l'utente conferma, False se annulla.
        """
        print(f"\n📋 ANTEPRIMA CONVERSIONE")
        print("=" * 40)
        print(f"📁 File output: {output_file}")
        print(f"📊 Prompt totali: {len(prompts)}")
        print(f"🖼️  Immagini per prompt: {num_images}")
        print(f"🔢 Immagini totali: {len(prompts) * num_images}")

        print(f"\n📝 PRIMI PROMPT (max 5):")
        for i, prompt in enumerate(prompts[:5], 1):
            # Rimuovi le quote per il preview
            clean_prompt = prompt.strip('"')
            # Tronca se troppo lungo
            display_prompt = clean_prompt[:70] + "..." if len(clean_prompt) > 70 else clean_prompt
            print(f"   {i}. {display_prompt}")

        if len(prompts) > 5:
            print(f"   ... e altri {len(prompts) - 5} prompt")

        # Chiedi conferma
        while True:
            choice = input("\n✅ Procedere con la conversione? (s/n): ").strip().lower()
            if choice in ['s', 'si', 'y', 'yes']:
                return True
            elif choice in ['n', 'no']:
                print("⏹️ Conversione annullata dall'utente")
                return False
            else:
                print("⚠️ Rispondere con 's' per confermare o 'n' per annullare")

    def calculate_processing_time(self, num_prompts: int, num_images: int) -> dict:
        """
        Calcola statistiche di tempo stimate per la generazione delle immagini.
        Ritorna un dizionario con statistiche formattate.
        """
        total_images = num_prompts * num_images

        # Stima tempi approssimativi (secondi per immagine)
        # Questi sono tempi indicativi che possono variare molto
        time_per_image_seconds = 30  # Stima conservativa per A1111

        total_seconds = total_images * time_per_image_seconds

        # Conversioni temporali
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        remaining_seconds = total_seconds % 60

        # Formato leggibile
        if hours > 0:
            time_formatted = f"{hours}h {minutes}m {remaining_seconds}s"
        elif minutes > 0:
            time_formatted = f"{minutes}m {remaining_seconds}s"
        else:
            time_formatted = f"{remaining_seconds}s"

        return {
            'total_images': total_images,
            'total_seconds': total_seconds,
            'total_time_formatted': time_formatted,
            'time_per_image': time_per_image_seconds
        }
    
    def create_csv(self, input_file: str, output_file: str, num_images: int) -> bool:
        """
        Funzione principale che gestisce l'intero processo di conversione.
        Ritorna True se successo, False se errore.
        """
        try:
            logger.info(f"🚀 Inizio conversione: {input_file} → {output_file}")
            
            # **FASE 1**: Lettura sicura del file
            raw_prompts = self.read_file_safe(input_file)
            
            if not raw_prompts:
                logger.warning("⚠️ Nessun prompt valido trovato nel file")
                return False
            
            logger.info(f"📂 Caricati {len(raw_prompts)} prompt dal file sorgente")
            
            # **FASE 2**: Validazione prompt (OTTIMIZZAZIONE 1)
            valid_prompts, problematic_prompts = self.validate_prompts(raw_prompts)
            
            # Gestisci prompt problematici se presenti
            if problematic_prompts:
                print(f"\n⚠️ TROVATI {len(problematic_prompts)} PROMPT PROBLEMATICI:")
                for problem in problematic_prompts[:5]:  # Mostra solo i primi 5
                    print(f"   • {problem}")
                
                if len(problematic_prompts) > 5:
                    print(f"   ... e altri {len(problematic_prompts) - 5} prompt con problemi")
                
                print(f"\n📊 Riepilogo validazione:")
                print(f"   • Prompt validi: {len(valid_prompts)}")
                print(f"   • Prompt problematici: {len(problematic_prompts)}")
                
                # Chiedi all'utente come procedere
                while True:
                    choice = input("\n🤔 Come vuoi procedere? (c)ontinua solo con validi / (a)nnulla: ").strip().lower()
                    if choice in ['c', 'continua']:
                        logger.info("👤 Utente sceglie di continuare solo con prompt validi")
                        break
                    elif choice in ['a', 'annulla']:
                        logger.info("👤 Utente annulla per correggere i prompt")
                        print("⏹️ Operazione annullata. Correggi i prompt problematici e riprova.")
                        return False
                    else:
                        print("⚠️ Rispondere con 'c' per continuare o 'a' per annullare")
            
            if not valid_prompts:
                logger.error("❌ Nessun prompt valido rimasto dopo la validazione")
                print("❌ Tutti i prompt hanno problemi di validazione. Controlla il file e riprova.")
                return False
            
            # **FASE 3**: Gestione duplicati (OTTIMIZZAZIONE 4)
            unique_prompts = self.detect_and_handle_duplicates(valid_prompts)
            
            if len(unique_prompts) < len(valid_prompts):
                removed_count = len(valid_prompts) - len(unique_prompts)
                print(f"\n🧹 DUPLICATI RIMOSSI: {removed_count}")
                print(f"   • Prompt originali: {len(valid_prompts)}")
                print(f"   • Prompt unici: {len(unique_prompts)}")
            
            # **FASE 4**: Wrapping con quote per compatibilità A1111
            wrapped_prompts = self.wrap_prompts_with_quotes(unique_prompts)
            
            # **FASE 5**: Preview e conferma (OTTIMIZZAZIONE 3)
            if not self.show_preview(wrapped_prompts, num_images, output_file):
                return False  # Utente ha annullato
            
            # **FASE 6**: Creazione struttura dati per CSV
            logger.info("📝 Creazione struttura dati CSV...")
            data = []
            for prompt in wrapped_prompts:
                data.append({
                    "prompt": prompt,
                    "num_images": num_images
                })
            
            # **FASE 7**: Salvataggio CSV
            logger.info(f"💾 Salvataggio CSV in corso...")
            df = self.pd.DataFrame(data)
            df.to_csv(output_file, index=False, encoding='utf-8')
            
            # **FASE 8**: Report finale con statistiche complete
            print(f"\n🎉 CONVERSIONE COMPLETATA CON SUCCESSO!")
            print("="*50)

            final_stats = self.calculate_processing_time(len(wrapped_prompts), num_images)

            print(f"📊 STATISTICHE FINALI:")
            print(f"   • File input: {input_file}")
            print(f"   • File output: {output_file}")
            print(f"   • Prompt processati: {len(wrapped_prompts)}")
            print(f"   • Immagini totali: {final_stats['total_images']}")
            print(f"   • Tempo stimato generazione: {final_stats['total_time_formatted']}")
            
            # Feedback sui miglioramenti applicati
            improvements = []
            if problematic_prompts:
                improvements.append(f"validazione (scartati {len(problematic_prompts)} prompt problematici)")
            if len(unique_prompts) < len(valid_prompts):
                improvements.append(f"deduplicazione (rimossi {len(valid_prompts) - len(unique_prompts)} duplicati)")
            improvements.append("quote automatiche per parsing sicuro")
            
            if improvements:
                print(f"\n✅ OTTIMIZZAZIONI APPLICATE:")
                for improvement in improvements:
                    print(f"   • {improvement}")
            
            logger.info(f"✅ Conversione completata: {len(wrapped_prompts)} prompt → {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Errore durante conversione: {e}")
            return False

def select_file_with_gui(title: str, file_types: list, mode: str = 'open', default_name: str = None) -> str:
    """
    Apre una finestra di dialogo per selezionare un file.

    Args:
        title: Titolo della finestra di dialogo
        file_types: Lista di tuple (descrizione, estensione) es. [("File di testo", "*.txt")]
        mode: 'open' per aprire file esistente, 'save' per salvare file
        default_name: Nome file di default per il salvataggio

    Returns:
        Percorso del file selezionato o stringa vuota se annullato
    """
    # Crea finestra root nascosta (serve per tkinter ma non la vogliamo vedere)
    root = tk.Tk()
    root.withdraw()  # Nasconde la finestra principale
    root.attributes('-topmost', True)  # Porta la dialog in primo piano

    # Apri dialog appropriato
    if mode == 'open':
        file_path = filedialog.askopenfilename(
            title=title,
            filetypes=file_types
        )
    else:  # mode == 'save'
        file_path = filedialog.asksaveasfilename(
            title=title,
            filetypes=file_types,
            defaultextension=file_types[0][1].replace('*', ''),
            initialfile=default_name or ''
        )

    root.destroy()  # Pulisci la finestra root
    return file_path

def main():
    """Funzione principale con interfaccia utente semplificata"""

    # **CONTROLLO HELP**: Se l'utente chiede aiuto, mostra le opzioni disponibili
    if len(sys.argv) > 1 and sys.argv[1] in ['-h', '--help', 'help']:
        print("🎨 TXT to CSV Converter per SD Batch Generator")
        print("=" * 50)
        print("📋 Utilizzi possibili:")
        print("   python txt2csv.py                    # Modalità GUI (default)")
        print("   python txt2csv.py --cli              # Modalità testuale")
        print("   python txt2csv.py --help             # Mostra questo aiuto")
        print("")
        print("🎯 Funzionalità principali:")
        print("   - Conversione automatica TXT → CSV per A1111")
        print("   - Aggiunta quote automatiche per parsing sicuro")
        print("   - Gestione multi-encoding per file da diverse fonti")
        print("   - Auto-generazione nomi output intelligenti")
        return

    print("🎨 TXT to CSV Converter per SD Batch Generator")
    print("=" * 50)

    converter = SimpleTxtToCsv()

    # Determina se usare CLI o GUI (default è GUI)
    use_cli = len(sys.argv) > 1 and sys.argv[1] in ['--cli', '-c']

    if not use_cli:
        # Modalità GUI (default)
        print("\n📂 Seleziona il file TXT di input...")
        input_file = select_file_with_gui(
            title="Seleziona file TXT di input",
            file_types=[("File di testo", "*.txt"), ("Tutti i file", "*.*")],
            mode='open'
        )

        if not input_file:
            print("⏹️ Selezione file annullata")
            return

        # Genera automaticamente il nome del file di output
        input_path = Path(input_file)
        output_file = str(input_path.parent / f"{input_path.stem}.csv")

        print(f"✅ File input selezionato: {input_file}")
        print(f"💾 File output verrà salvato come: {output_file}")
    else:
        # Modalità CLI
        # Input file - con fallback al nome standard
        input_file = input("📂 File input (default: promptTXT.txt): ").strip()
        if not input_file:
            input_file = "promptTXT.txt"

        # Output file - genera automaticamente il nome se non specificato
        output_file = input("💾 File output (default: prompts.csv): ").strip()
        if not output_file:
            output_file = "prompts.csv"

    # Numero immagini con validazione
    while True:
        try:
            num_images_input = input("🔢 Numero immagini per ogni prompt (default: 1): ").strip()
            num_images = int(num_images_input) if num_images_input else 1

            if num_images <= 0:
                print("⚠️ Il numero deve essere maggiore di 0")
                continue

            break
        except ValueError:
            print("⚠️ Inserire un numero valido")

    # Esecuzione conversione
    success = converter.create_csv(input_file, output_file, num_images)

    if success:
        print("\n🎉 Conversione completata! Il file è pronto per il tuo script A1111.")
        print(f"📁 Verifica il file: {output_file}")
    else:
        print("\n❌ Conversione fallita. Controlla i log sopra per dettagli.")
        sys.exit(1)

if __name__ == "__main__":
    main()