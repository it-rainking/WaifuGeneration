# WaifuGeneration - Batch Generation Pipeline

## Panoramica

Pipeline completa per generazione batch di contenuti social media: generazione immagini AI, cropping intelligente, frame Instagram, rendering video TikTok.

## Workflow Completo

```
TXT prompts
    |
[0.txt2csv.py] -> CSV prompts
    |
[1.GeneratoreSocial_ottimizzato.py] -> Immagini AI (Dropbox)
    |
[2.Cropping_esteso.py] -> 6 varianti crop Instagram
    |
[4.CarouselGeneration.py] -> Frame con watermark
    |
[6.autorender.py] -> Video TikTok + Carousel final
    |
[reorganize_folders.py] -> Pulizia cartelle
```

## Script Principali

### Pipeline di Lavoro

| # | Script | Funzione | Note |
|---|--------|----------|------|
| 0 | txt2csv.py | Converte TXT prompts in CSV per A1111 | Multi-encoding, validazione, dedup |
| 1 | GeneratoreSocial_ottimizzato.py | Generazione AI batch via RunPod API | Telegram + email notifiche, pre-flight check, dashboard stats |
| 2 | Cropping_esteso.py | Crop AI con MediaPipe (pose + face + saliency) | 6 varianti per carousel |
| 3 | Cropping_rapido.py | Crop geometrico veloce (no AI) | 5 varianti, ~0.5s/img |
| 4 | CarouselGeneration.py | Frame colorato + watermark + numerazione | Logo PNG + handle |
| 5 | Split-txt.py | Divisione file TXT in chunk | Shuffle + CSV log |
| 6 | autorender.py | Video TikTok 9:16 con transizioni | MoviePy, audio random |
| 7 | testmodelli_api.py | Test modelli SD su RunPod | Report funzionanti/falliti |
| - | reorganize_folders.py | Pulizia post-generazione | Elimina PNG/, sposta JPG/ |
| - | CarouselMaster.py | Script unificato crop + frame (~820 righe) | Integra script 2, 3, 4 |

### Utility e Test
- **test_telegram.py** / **test_telegram_sync.py** - Test bot Telegram

## Configurazioni Necessarie

- `RUNPOD_API_URL.txt` - URL API RunPod
- `DROPBOX_ACCESS_TOKEN.txt` - Token Dropbox
- `EMAIL_CREDENTIALS.txt` - SMTP credentials (Gmail)
- `TELEGRAM_BOT_TOKEN.txt` - Token bot Telegram
- `TELEGRAM_CHAT_ID.txt` - Chat ID Telegram (auto-rilevato)

## Dipendenze

- **GUI**: Tkinter
- **Image Processing**: Pillow
- **AI/ML**: MediaPipe, OpenCV, scikit-image (solo cropping AI)
- **Video**: MoviePy (solo autorender)
- **Cloud**: Dropbox SDK
- **Data**: Pandas, NumPy
- **UI Terminal**: Rich
- **Network**: Requests

## Note Tecniche

### GeneratoreSocial v4.0+
- Sistema notifiche Telegram con fallback email
- Pre-flight check con stima costi e tempo
- Dashboard stats real-time (ETA, velocita, GPU, costi)
- Timeout detection e alert automatici (soglia 5 timeout)
- Retry automatico con backoff esponenziale (3 tentativi)
- Costante `RUNPOD_COST_PER_HOUR = 0.59` (personalizzabile)
- Pod ID: `RUNPOD_POD_ID = "5e4580i13jalfk"` (verificare)

### CarouselMaster.py (Script Unificato)
- Modalita AI (MediaPipe) o Fast (geometrico)
- 6 varianti crop + frame + logo + numerazione in-memory
- ~30% piu veloce della pipeline separata (no I/O intermedio)
- Configurazione interattiva all'avvio

### Upgrade v4.1 (Pianificato, Non Implementato)
- API RunPod per costi precisi
- GPU monitoring con stats aggregate
- Email HTML con thumbnails grid
- Dashboard real-time con pod status
- Documento di riferimento disponibile con 13 gruppi di modifiche
