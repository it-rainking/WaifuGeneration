#!/usr/bin/env python3
"""
Test finale con API sincrona (versione 20.x)
"""
from telegram import Bot
from telegram.error import TelegramError

# Leggi configurazione
with open('TELEGRAM_BOT_TOKEN.txt', 'r') as f:
    token = f.read().strip()

with open('TELEGRAM_CHAT_ID.txt', 'r') as f:
    chat_id = f.read().strip()

print(f"📱 Token: {token[:15]}...")
print(f"🆔 Chat ID: {chat_id}")

# Test invio messaggio
try:
    bot = Bot(token=token)

    # Test 1: Get bot info
    print("\n🔍 Test 1: Info bot...")
    bot_info = bot.get_me()
    print(f"✅ Bot: @{bot_info.username}")

    # Test 2: Invio messaggio semplice
    print("\n📤 Test 2: Invio messaggio semplice...")
    bot.send_message(
        chat_id=chat_id,
        text="✅ Test messaggio semplice"
    )
    print("✅ Messaggio semplice inviato!")

    # Test 3: Invio messaggio con Markdown
    print("\n📤 Test 3: Invio messaggio con Markdown...")
    bot.send_message(
        chat_id=chat_id,
        text="🎉 *Test Markdown*\n\n✅ _Funziona!_\n\n• Punto 1\n• Punto 2",
        parse_mode='Markdown'
    )
    print("✅ Messaggio Markdown inviato!")

    # Test 4: Simula notifica progress
    print("\n📤 Test 4: Simula notifica progress...")
    message = f"""🎨 *Progresso: 50%*

📊 15/30 immagini complete
⏱️ ETA: 12m
💰 €0.234 spesi

_Generazione in corso..._"""

    bot.send_message(
        chat_id=chat_id,
        text=message,
        parse_mode='Markdown'
    )
    print("✅ Notifica progress inviata!")

    # Test 5: Simula completamento
    print("\n📤 Test 5: Simula completamento...")
    completion_message = f"""✅ *Generazione Social Media Completata!*

*📊 STATISTICHE:*
• Prompt: 25/25
• Immagini: 250/250
• Successo: 98.5%
• Tempo totale: 1h 23m
• File ZIP: 25
• Errori: 3

*💰 COSTI STIMATI:*
• Totale: €0.820
• Tempo: 83 minuti
• Tariffa: €0.59/ora
• Per immagine: €0.0033

⚠️ *IMPORTANTE:* Puoi ora fermare il pod RunPod per evitare costi aggiuntivi!

_2025-10-31 18:40:15_"""

    bot.send_message(
        chat_id=chat_id,
        text=completion_message,
        parse_mode='Markdown'
    )
    print("✅ Notifica completamento inviata!")

    print("\n" + "="*60)
    print("✅ TUTTI I TEST COMPLETATI CON SUCCESSO!")
    print("="*60)
    print("\n📱 Controlla Telegram - dovresti aver ricevuto 5 messaggi!")
    print("\n🎯 Il bot è pronto per essere usato con lo script principale!")

except TelegramError as e:
    print(f"\n❌ Errore Telegram: {e}")
except Exception as e:
    print(f"\n❌ Errore: {e}")
    import traceback
    traceback.print_exc()
