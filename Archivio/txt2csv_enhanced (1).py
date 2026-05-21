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
    
    def create_csv(self, input_file: str, output_file: str, num_images: int) -> bool:
        """
        Funzione principale che gestisce l'intero processo di conversione.
        Ritorna True se successo, False se errore.
        """
        try:
            logger.info(f"🚀 Inizio conversione: {input_file} → {output_file}")
            
            # Fase 1: Lettura sicura del file
            prompts = self.read_file_safe(input_file)
            
            if not prompts:
                logger.warning("⚠️ Nessun prompt valido trovato nel file")
                return False
            
            # Fase 2: Wrapping con quote per compatibilità A1111
            wrapped_prompts = self.wrap_prompts_with_quotes(prompts)
            
            # Fase 3: Creazione struttura dati per CSV
            # Formato richiesto da A1111: prompt, num_images
            data = []
            for prompt in wrapped_prompts:
                data.append({
                    "prompt": prompt,
                    "num_images": num_images
                })
            
            # Fase 4: Salvataggio CSV
            df = self.pd.DataFrame(data)
            
            # Parametri CSV ottimizzati per A1111:
            # - index=False: non aggiunge colonna numerica
            # - quoting=csv.QUOTE_MINIMAL: quote solo quando necessario
            # - encoding='utf-8': standard universale
            df.to_csv(output_file, index=False, encoding='utf-8')
            
            # Report finale
            total_images = len(wrapped_prompts) * num_images
            logger.info(f"✅ Conversione completata con successo!")
            logger.info(f"📊 Statistiche finali:")
            logger.info(f"   - Prompt processati: {len(wrapped_prompts)}")
            logger.info(f"   - Immagini per prompt: {num_images}")
            logger.info(f"   - Totale immagini: {total_images}")
            logger.info(f"   - File salvato: {output_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Errore durante conversione: {e}")
            return False

def main():
    """Funzione principale con interfaccia utente semplificata"""
    print("🎨 TXT to CSV Converter per SD Batch Generator")
    print("=" * 50)
    
    converter = SimpleTxtToCsv()
    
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