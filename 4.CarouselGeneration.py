import os
import sys

# Verifica dipendenze
def check_dependencies():
    missing = []

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        missing.append("Pillow (pip install Pillow)")

    try:
        import numpy as np
    except ImportError:
        missing.append("numpy (pip install numpy)")

    try:
        import tkinter as tk
    except ImportError:
        missing.append("tkinter (già incluso in Python standard)")

    if missing:
        print("❌ Mancano le seguenti dipendenze:\n")
        for lib in missing:
            print(f"  • {lib}")
        print("\nInstalla le dipendenze mancanti con:")
        print("  pip install Pillow numpy")
        sys.exit(1)

check_dependencies()

from PIL import Image, ImageDraw, ImageFont
import numpy as np
import tkinter as tk
from tkinter import messagebox, filedialog

# === CONFIG ===
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.join(SCRIPT_DIR, "input")              # Directory contenente le cartelle con immagini JPG
LOGO_PATH = os.path.join(SCRIPT_DIR, "logo.png")
FONT_PATH = os.path.join(SCRIPT_DIR, "font.ttf")
HANDLE = "@waifulullabies"

def get_dominant_color(img_path):
    """Calcola il colore dominante medio per creare la cornice in tinta."""
    img = Image.open(img_path).convert("RGB")
    img_small = img.resize((50, 50))
    pixels = np.array(img_small).reshape(-1, 3)
    avg_color = np.mean(pixels, axis=0).astype(int)
    # leggermente schiarito per effetto 'soft frame'
    light_color = tuple(min(255, int(c + (255 - c) * 0.3)) for c in avg_color)
    return light_color

def process_reelset(folder_name, output_dir=None):
    input_path = os.path.join(BASE_DIR, folder_name)

    # Determina la cartella di output
    if output_dir is None:
        save_path = input_path
    else:
        save_path = os.path.join(output_dir, folder_name)
        os.makedirs(save_path, exist_ok=True)

    # Prendi colore dominante dal primo crop
    images = sorted([f for f in os.listdir(input_path) if f.lower().endswith(('.jpg', '.jpeg'))])
    if not images:
        return
    dominant_color = get_dominant_color(os.path.join(input_path, images[0]))

    for idx, img_name in enumerate(images):
        img_path = os.path.join(input_path, img_name)
        img = Image.open(img_path).convert("RGB").resize((1080, 1350))

        # Frame colorato in tinta
        frame = Image.new("RGB", (1180, 1450), dominant_color)
        frame.paste(img, (50, 50))

        draw = ImageDraw.Draw(frame)

        # Font (usa default se non disponibile)
        try:
            font = ImageFont.truetype(FONT_PATH, 40) if os.path.exists(FONT_PATH) else ImageFont.load_default()
            page_font = ImageFont.truetype(FONT_PATH, 35) if os.path.exists(FONT_PATH) else ImageFont.load_default()
        except:
            font = ImageFont.load_default()
            page_font = ImageFont.load_default()

        # Logo (solo se disponibile)
        if os.path.exists(LOGO_PATH):
            try:
                logo = Image.open(LOGO_PATH).convert("RGBA")
                logo_size = (160, 160)
                logo = logo.resize(logo_size)
                frame.paste(logo, (frame.width - logo_size[0] - 60, frame.height - logo_size[1] - 60), logo)
            except Exception as e:
                print(f"⚠️  Impossibile caricare il logo: {e}")

        # Handle (solo se il font è disponibile)
        if os.path.exists(FONT_PATH):
            draw.text((60, frame.height - 100), HANDLE, font=font, fill=(40, 40, 40))

        # Numero pagina
        page_text = f"{idx+1}/{len(images)}"
        try:
            bbox = draw.textbbox((0, 0), page_text, font=page_font)
            text_w = bbox[2] - bbox[0]
        except:
            # Fallback per versioni vecchie di Pillow
            try:
                text_w, _ = draw.textsize(page_text, font=page_font)
            except:
                text_w = 50  # Stima approssimativa
        draw.text((frame.width - text_w - 80, 80), page_text, font=page_font, fill=(50, 50, 50))

        out_name = f"{idx+1:02d}_{img_name}"
        frame.save(os.path.join(save_path, out_name), quality=100)

    print(f"✅ Carousel generato: {folder_name} (colore {dominant_color})")

class FolderSelectorApp:
    def __init__(self, root, folders):
        self.root = root
        self.folders = folders
        self.selected_folders = []
        self.output_dir = None

        root.title("Carousel Generator")
        root.geometry("450x600")
        root.resizable(False, False)

        # Titolo
        title = tk.Label(root, text="Seleziona cartelle da processare",
                        font=("Arial", 14, "bold"), pady=15)
        title.pack()

        # Frame per la lista con scrollbar
        list_frame = tk.Frame(root)
        list_frame.pack(pady=10, padx=20, fill=tk.BOTH, expand=True)

        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.listbox = tk.Listbox(list_frame, selectmode=tk.MULTIPLE,
                                  font=("Arial", 11), yscrollcommand=scrollbar.set)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.listbox.yview)

        # Aggiungi cartelle alla lista
        for folder in folders:
            self.listbox.insert(tk.END, folder)

        # Frame per i bottoni selezione
        button_frame = tk.Frame(root)
        button_frame.pack(pady=15)

        # Bottone "Seleziona tutto"
        select_all_btn = tk.Button(button_frame, text="Seleziona tutto",
                                   command=self.select_all, width=15,
                                   font=("Arial", 10))
        select_all_btn.grid(row=0, column=0, padx=5)

        # Bottone "Deseleziona tutto"
        deselect_all_btn = tk.Button(button_frame, text="Deseleziona tutto",
                                     command=self.deselect_all, width=15,
                                     font=("Arial", 10))
        deselect_all_btn.grid(row=0, column=1, padx=5)

        # Separatore
        separator = tk.Frame(root, height=2, bg="#ccc")
        separator.pack(fill=tk.X, padx=20, pady=10)

        # Sezione output
        output_label = tk.Label(root, text="Dove salvare i file generati?",
                               font=("Arial", 12, "bold"))
        output_label.pack(pady=(10, 5))

        # Frame per opzioni output
        output_frame = tk.Frame(root)
        output_frame.pack(pady=5)

        self.output_choice = tk.StringVar(value="same")

        # Radio button: stessa cartella
        same_radio = tk.Radiobutton(output_frame, text="Nella stessa cartella (sostituisce)",
                                   variable=self.output_choice, value="same",
                                   font=("Arial", 10))
        same_radio.pack(anchor=tk.W, padx=20)

        # Radio button: cartella diversa
        different_radio = tk.Radiobutton(output_frame, text="In una cartella diversa",
                                        variable=self.output_choice, value="different",
                                        font=("Arial", 10))
        different_radio.pack(anchor=tk.W, padx=20)

        # Bottone per scegliere cartella
        choose_folder_btn = tk.Button(root, text="📁 Scegli cartella di destinazione",
                                     command=self.choose_output_folder, width=30,
                                     font=("Arial", 10))
        choose_folder_btn.pack(pady=5)

        # Label per mostrare cartella scelta
        self.output_path_label = tk.Label(root, text="Nessuna cartella selezionata",
                                         font=("Arial", 9), fg="gray")
        self.output_path_label.pack(pady=5)

        # Bottone "Processa"
        process_btn = tk.Button(root, text="Processa selezionati",
                               command=self.process, bg="#4CAF50", fg="white",
                               font=("Arial", 12, "bold"), width=20, height=2)
        process_btn.pack(pady=15)

        # Bottone "Annulla"
        cancel_btn = tk.Button(root, text="Annulla",
                              command=self.cancel, width=20,
                              font=("Arial", 10))
        cancel_btn.pack(pady=5)

    def select_all(self):
        self.listbox.select_set(0, tk.END)

    def deselect_all(self):
        self.listbox.selection_clear(0, tk.END)

    def choose_output_folder(self):
        folder = filedialog.askdirectory(title="Seleziona cartella di destinazione")
        if folder:
            self.output_dir = folder
            # Mostra solo gli ultimi 40 caratteri del path
            display_path = "..." + folder[-40:] if len(folder) > 40 else folder
            self.output_path_label.config(text=display_path, fg="green")
            self.output_choice.set("different")

    def process(self):
        selected_indices = self.listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("Attenzione", "Seleziona almeno una cartella!")
            return

        # Controlla se è selezionata cartella diversa ma non è stata scelta
        if self.output_choice.get() == "different" and not self.output_dir:
            messagebox.showwarning("Attenzione",
                                 "Scegli una cartella di destinazione o seleziona 'Nella stessa cartella'")
            return

        self.selected_folders = [self.folders[i] for i in selected_indices]

        # Se l'utente vuole salvare nella stessa cartella, imposta output_dir a None
        if self.output_choice.get() == "same":
            self.output_dir = None

        self.root.quit()

    def cancel(self):
        self.selected_folders = []
        self.root.quit()

def has_images(folder_path):
    """Controlla se una cartella contiene almeno un'immagine JPG"""
    try:
        files = os.listdir(folder_path)
        return any(f.lower().endswith(('.jpg', '.jpeg')) for f in files)
    except:
        return False

def process_single_folder(folder_path, output_dir=None):
    """Processa una singola cartella contenente immagini direttamente"""
    print(f"\n🔍 Inizio processamento cartella: {folder_path}")

    # Determina la cartella di output
    if output_dir is None:
        save_path = folder_path
        print(f"💾 Salvataggio nella stessa cartella: {save_path}")
    else:
        save_path = output_dir
        os.makedirs(save_path, exist_ok=True)
        print(f"💾 Salvataggio in cartella diversa: {save_path}")

    # Prendi colore dominante dal primo crop
    images = sorted([f for f in os.listdir(folder_path) if f.lower().endswith(('.jpg', '.jpeg'))])
    print(f"📸 Trovate {len(images)} immagini da processare")

    if not images:
        print("❌ Nessuna immagine trovata!")
        return

    print(f"🎨 Calcolo colore dominante dalla prima immagine...")
    dominant_color = get_dominant_color(os.path.join(folder_path, images[0]))
    print(f"🎨 Colore dominante: RGB{dominant_color}")

    for idx, img_name in enumerate(images):
        print(f"  ⏳ Processo immagine {idx+1}/{len(images)}: {img_name}")
        img_path = os.path.join(folder_path, img_name)
        img = Image.open(img_path).convert("RGB").resize((1080, 1350))

        # Frame colorato in tinta
        frame = Image.new("RGB", (1180, 1450), dominant_color)
        frame.paste(img, (50, 50))

        draw = ImageDraw.Draw(frame)

        # Font (usa default se non disponibile)
        try:
            font = ImageFont.truetype(FONT_PATH, 40) if os.path.exists(FONT_PATH) else ImageFont.load_default()
            page_font = ImageFont.truetype(FONT_PATH, 35) if os.path.exists(FONT_PATH) else ImageFont.load_default()
        except:
            font = ImageFont.load_default()
            page_font = ImageFont.load_default()

        # Logo (solo se disponibile)
        if os.path.exists(LOGO_PATH):
            try:
                logo = Image.open(LOGO_PATH).convert("RGBA")
                logo_size = (160, 160)
                logo = logo.resize(logo_size)
                frame.paste(logo, (frame.width - logo_size[0] - 60, frame.height - logo_size[1] - 60), logo)
            except Exception as e:
                print(f"    ⚠️  Impossibile caricare il logo: {e}")

        # Handle (solo se il font è disponibile)
        if os.path.exists(FONT_PATH):
            draw.text((60, frame.height - 100), HANDLE, font=font, fill=(40, 40, 40))

        # Numero pagina
        page_text = f"{idx+1}/{len(images)}"
        try:
            bbox = draw.textbbox((0, 0), page_text, font=page_font)
            text_w = bbox[2] - bbox[0]
        except:
            # Fallback per versioni vecchie di Pillow
            try:
                text_w, _ = draw.textsize(page_text, font=page_font)
            except:
                text_w = 50  # Stima approssimativa
        draw.text((frame.width - text_w - 80, 80), page_text, font=page_font, fill=(50, 50, 50))

        out_name = f"{idx+1:02d}_{img_name}"
        out_path = os.path.join(save_path, out_name)
        frame.save(out_path, quality=100)
        print(f"    ✅ Salvato: {out_name}")

    print(f"\n✅ Carousel completato: {os.path.basename(folder_path)} (colore {dominant_color})")
    print(f"📁 File salvati in: {save_path}\n")

def select_input_directory():
    """Chiede all'utente di selezionare la directory contenente le cartelle da processare"""
    # Mostra messaggio nella CLI
    print("\n" + "="*60)
    print("📁 SELEZIONA CARTELLA INPUT")
    print("="*60)
    print("Puoi selezionare:")
    print("  • Una cartella con sottocartelle contenenti immagini JPG")
    print("  • Oppure una cartella con immagini JPG direttamente")
    print("="*60 + "\n")

    root = tk.Tk()
    root.withdraw()

    input_dir = filedialog.askdirectory(title="Seleziona cartella con le immagini")
    root.destroy()

    return input_dir if input_dir else None

def main():
    global BASE_DIR

    print("\n🎨 CAROUSEL GENERATOR")
    print("=" * 60)

    # Verifica risorse opzionali
    if not os.path.exists(FONT_PATH):
        print("ℹ️  Font personalizzato non trovato, uso font di sistema")
    if not os.path.exists(LOGO_PATH):
        print("ℹ️  Logo non trovato, verrà omesso")
    print()

    # Se la directory BASE_DIR non esiste, chiedi all'utente di selezionarla
    if not os.path.exists(BASE_DIR):
        selected_dir = select_input_directory()
        if not selected_dir:
            print("❌ Nessuna cartella selezionata. Operazione annullata.")
            return
        BASE_DIR = selected_dir

    # Trova le cartelle (tutte le sottocartelle, non solo quelle che iniziano con "reelset_")
    try:
        all_items = os.listdir(BASE_DIR)
        folders = sorted([f for f in all_items
                         if os.path.isdir(os.path.join(BASE_DIR, f))
                         and not f.startswith('.')  # Escludi cartelle nascoste come .DS_Store
                         and has_images(os.path.join(BASE_DIR, f))])  # Solo cartelle con immagini

        # Se non ci sono sottocartelle ma ci sono immagini direttamente nella cartella principale
        if not folders and has_images(BASE_DIR):
            # Crea una pseudo-cartella che rappresenta la directory corrente
            folder_name = os.path.basename(BASE_DIR)

            root = tk.Tk()
            root.withdraw()
            result = messagebox.askyesno(
                "Immagini trovate",
                f"Trovate immagini JPG direttamente nella cartella:\n'{folder_name}'\n\nVuoi processare questa cartella?"
            )

            if result:
                # Processa direttamente la cartella BASE_DIR
                choose_output = messagebox.askyesno(
                    "Destinazione",
                    "Vuoi salvare i file generati in una cartella diversa?\n\n(No = salva nella stessa cartella)"
                )

                output_dir = None
                if choose_output:
                    output_dir = filedialog.askdirectory(title="Seleziona cartella di destinazione")
                    if not output_dir:
                        print("❌ Nessuna cartella di output selezionata.")
                        return

                print(f"\n🔄 Processo cartella: {folder_name}\n")
                process_single_folder(BASE_DIR, output_dir)

                messagebox.showinfo("Completato", "✅ Carousel generato con successo!")
            else:
                print("❌ Operazione annullata.")

            return

    except Exception as e:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Errore", f"Errore durante la lettura della cartella:\n{str(e)}")
        return

    if not folders:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Errore",
                           f"Nessuna cartella con immagini JPG trovata in:\n{BASE_DIR}")
        return

    # Mostra la GUI
    root = tk.Tk()
    app = FolderSelectorApp(root, folders)
    root.mainloop()
    root.destroy()

    # Processa le cartelle selezionate
    if app.selected_folders:
        print(f"\n🔄 Processo {len(app.selected_folders)} cartella/e...\n")
        for folder in app.selected_folders:
            process_reelset(folder, app.output_dir)

        # Mostra messaggio di completamento
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("Completato",
                           f"✅ Processate {len(app.selected_folders)} cartelle con successo!")
    else:
        print("❌ Operazione annullata.")

if __name__ == "__main__":
    main()