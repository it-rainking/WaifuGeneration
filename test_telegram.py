#!/usr/bin/env python3
"""
Test rapido connessione Bot Telegram
"""
import sys
import subprocess
import asyncio

# Installa libreria se necessaria
try:
    from telegram import Bot
    from telegram.error import TelegramError
except ImportError:
    print("📦 Installazione python-telegram-bot...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-telegram-bot"])
    from telegram import Bot
    from telegram.error import TelegramError

async def test_bot():
    # Leggi token
    try:
        with open('TELEGRAM_BOT_TOKEN.txt', 'r') as f:
            token = f.read().strip()
        print(f"✅ Token caricato: {token[:10]}...{token[-10:]}")
    except FileNotFoundError:
        print("❌ File TELEGRAM_BOT_TOKEN.txt non trovato!")
        sys.exit(1)

    # Test connessione
    print("\n🔍 Test connessione al bot...")
    try:
        async with Bot(token=token) as bot:
            bot_info = await bot.get_me()

            print("\n" + "="*60)
            print("✅ BOT TELEGRAM CONNESSO CON SUCCESSO!")
            print("="*60)
            print(f"📱 Nome bot: {bot_info.first_name}")
            print(f"🔗 Username: @{bot_info.username}")
            print(f"🆔 ID: {bot_info.id}")
            print("="*60)

            print("\n📋 PROSSIMI PASSI:")
            print("="*60)
            print("1. Apri Telegram e cerca il tuo bot: @" + bot_info.username)
            print("2. Clicca su 'START' o invia /start al bot")
            print("3. Il bot rileverà automaticamente il tuo Chat ID")
            print("4. Torna qui e avvia lo script principale per testare!")
            print("="*60)

            # Prova a rilevare Chat ID se già presente
            print("\n🔍 Controllo messaggi ricevuti...")
            try:
                updates = await bot.get_updates(limit=1)
                if updates:
                    chat_id = updates[0].effective_chat.id
                    print(f"✅ Chat ID rilevato: {chat_id}")

                    # Salva Chat ID
                    with open('TELEGRAM_CHAT_ID.txt', 'w') as f:
                        f.write(str(chat_id))
                    print("✅ Chat ID salvato in TELEGRAM_CHAT_ID.txt")

                    # Invia messaggio di test
                    print("\n📤 Invio messaggio di test...")
                    await bot.send_message(
                        chat_id=chat_id,
                        text="🎉 *Bot Telegram Configurato!*\n\n✅ Il tuo bot è ora connesso e funzionante.\n\n_Riceverai notifiche quando avvii la generazione._",
                        parse_mode='Markdown'
                    )
                    print("✅ Messaggio di test inviato! Controlla Telegram!")

                else:
                    print("⚠️  Nessun messaggio ricevuto ancora.")
                    print("   Apri Telegram e invia /start al bot: @" + bot_info.username)
            except Exception as e:
                print(f"⚠️  Non riesco a leggere messaggi: {e}")
                print("   Questo è normale se non hai ancora avviato il bot.")

    except TelegramError as e:
        print("\n❌ ERRORE CONNESSIONE BOT:")
        print(f"   {e}")
        print("\n🔍 Possibili cause:")
        print("   - Token non valido o scaduto")
        print("   - Problemi di connessione internet")
        print("\n💡 Soluzione:")
        print("   Verifica il token su @BotFather")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERRORE GENERICO: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    print("\n✅ Test completato con successo!")

if __name__ == "__main__":
    asyncio.run(test_bot())
