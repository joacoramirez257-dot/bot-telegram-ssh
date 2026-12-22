import os
import random
import string
import telebot
from telebot import types
from datetime import datetime, timedelta
from github import Github
from flask import Flask
from threading import Thread

TOKEN_TELEGRAM = os.environ.get("TOKEN_TELEGRAM", "").strip()
TOKEN_GITHUB = os.environ.get("TOKEN_GITHUB", "").strip()
REPO_NAME = "joacoramirez257-dot/base"
ARCHIVO_KEYS = "keys.txt"
URL_SCRIPT_RAW = f"https://githubusercontent.com{REPO_NAME}/main/instalar.sh"
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

bot = telebot.TeleBot(TOKEN_TELEGRAM)
app = Flask(__name__)

@app.route('/')
def home():
    return "Generador Script y Keys Activo"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def get_repo():
    g = Github(TOKEN_GITHUB)
    return g.get_repo(REPO_NAME)

def es_admin(user_id):
    if ADMIN_ID == 0:
        return True
    return user_id == ADMIN_ID

def generar_key_larga():
    bloques = [
        ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        for _ in range(5)
    ]
    return "JOACO-" + "-".join(bloques)

def leer_base():
    repo = get_repo()
    try:
        archivo = repo.get_contents(ARCHIVO_KEYS)
        lineas = archivo.decoded_content.decode().splitlines()
        return lineas, archivo.sha
    except Exception:
        return [], None

def guardar_base(lineas, sha, mensaje):
    repo = get_repo()
    contenido = "\n".join(lineas) if lineas else "# LISTA DE KEYS ACTIVAS"
    if sha:
        repo.update_file(ARCHIVO_KEYS, mensaje, contenido, sha)
    else:
        repo.create_file(ARCHIVO_KEYS, mensaje, contenido)

def teclado_inline():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_crear = types.InlineKeyboardButton("🔑 Generar Script + Key", callback_data="btn_crear")
    btn_renovar = types.InlineKeyboardButton("🔄 Renovar Key", callback_data="btn_renovar")
    btn_borrar = types.InlineKeyboardButton("🗑️ Eliminar Key", callback_data="btn_borrar")
    btn_lista = types.InlineKeyboardButton("📋 Keys Activas", callback_data="btn_lista")
    markup.add(btn_crear, btn_renovar, btn_borrar, btn_lista)
    return markup

@bot.message_handler(commands=['start', 'help', 'menu'])
def menu_principal(message):
    if not es_admin(message.from_user.id):
        return
    texto = (
        "🛡️ *GENERADOR OFICIAL DE SCRIPT & KEYS*\n\n"
        "Genera el instalador completo y su Key de acceso verificada en GitHub:"
    )
    bot.send_message(message.chat.id, texto, parse_mode="Markdown", reply_markup=teclado_inline())

@bot.callback_query_handler(func=lambda call: True)
def manejar_botones(call):
    if not es_admin(call.from_user.id):
        return
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id

    if call.data == "btn_crear":
        msg = bot.send_message(chat_id, "👤 *Paso 1 de 2:* Escribe el **nombre del cliente o servidor**:\n_(Ejemplo: eduardo)_", parse_mode="Markdown")
        bot.register_next_step_handler(msg, paso_dias_crear)

    elif call.data == "btn_renovar":
        msg = bot.send_message(chat_id, "🔄 *Paso 1 de 2:* Escribe el **nombre del cliente** a renovar:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, paso_dias_renovar)

    elif call.data == "btn_borrar":
        msg = bot.send_message(chat_id, "🗑️ Escribe el **nombre del cliente** que quieres eliminar:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, procesar_borrar)

    elif call.data == "btn_lista":
        try:
            lineas, _ = leer_base()
            activas = [l for l in lineas if "|" in l]
            if not activas:
                bot.send_message(chat_id, "📋 No hay Keys registradas todavía.", reply_markup=teclado_inline())
                return
            resumen = []
            for l in activas:
                partes = l.split("|")
                resumen.append(f"👤 *{partes[0]}*\n🔑 `{partes[1]}`\n📅 Vence: `{partes[2]}`")
            texto = "📋 *KEYS ACTIVAS EN GITHUB:*\n\n" + "\n\n".join(resumen)
            bot.send_message(chat_id, texto, parse_mode="Markdown", reply_markup=teclado_inline())
        except Exception as e:
            bot.send_message(chat_id, f"❌ Error leyendo base: {str(e)}", reply_markup=teclado_inline())

def paso_dias_crear(message):
    cliente = message.text.strip().replace("|", "")
    msg = bot.send_message(message.chat.id, f"⏳ *Paso 2 de 2:* ¿Cuántos **días** de duración tendrá `{cliente}`?\n_(Ejemplo: 30)_", parse_mode="Markdown")
    bot.register_next_step_handler(msg, finalizar_crear, cliente)

def finalizar_crear(message, cliente):
    try:
        dias = int(message.text.strip())
        fecha_exp = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")
        nueva_key = generar_key_larga()

        lineas, sha = leer_base()
        lineas = [l for l in lineas if not l.startswith("#")]
        lineas.append(f"{cliente}|{nueva_key}|{fecha_exp}")
        guardar_base(lineas, sha, f"Key generada para {cliente}")

        comando_instalacion = (
            f"apt update -y && apt upgrade -y && "
            f"wget -O instalar.sh {URL_SCRIPT_RAW} && "
            f"chmod +x instalar.sh && ./instalar.sh"
        )

        respuesta = (
            f"✅ *SCRIPT + KEY GENERADOS*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 *Cliente:* `{cliente}`\n"
            f"📅 *Vencimiento:* `{fecha_exp}` ({dias} días)\n\n"
            f"📜 *COMANDO DE INSTALACIÓN (Copia y pega):*\n"
            f"```bash\n{comando_instalacion}\n```\n"
            f"🔑 *TU KEY DE ACCESO:*\n"
            f"`{nueva_key}`\n"
            f"━━━━━━━━━━━━━━━━━━━━━━"
        )
        bot.send_message(message.chat.id, respuesta, parse_mode="Markdown", reply_markup=teclado_inline())
    except ValueError:
        bot.send_message(message.chat.id, "❌ Escribe solo un número de días (ej: `30`).", parse_mode="Markdown", reply_markup=teclado_inline())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

def paso_dias_renovar(message):
    busqueda = message.text.strip()
    msg = bot.send_message(message.chat.id, f"📅 *Paso 2 de 2:* ¿Cuántos **días** nuevos quieres darle a `{busqueda}`?", parse_mode="Markdown")
    bot.register_next_step_handler(msg, finalizar_renovar, busqueda)

def finalizar_renovar(message, busqueda):
    try:
        dias = int(message.text.strip())
        fecha_exp = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")
        lineas, sha = leer_base()
        encontrado = False
        nuevas_lineas = []
        for l in lineas:
            if "|" in l and (l.split("|")[0] == busqueda or l.split("|")[1] == busqueda):
                p = l.split("|")
                nuevas_lineas.append(f"{p[0]}|{p[1]}|{fecha_exp}")
                encontrado = True
            else:
                nuevas_lineas.append(l)

        if not encontrado:
            bot.send_message(message.chat.id, "❌ No se encontró ese cliente o Key.", reply_markup=teclado_inline())
            return

        guardar_base(nuevas_lineas, sha, f"Renovar {busqueda}")
        bot.send_message(message.chat.id, f"✅ Key de `{busqueda}` renovada hasta el *{fecha_exp}*.", parse_mode="Markdown", reply_markup=teclado_inline())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

def procesar_borrar(message):
    try:
        busqueda = message.text.strip()
        lineas, sha = leer_base()
        nuevas_lineas = [l for l in lineas if not ("|" in l and (l.split("|")[0] == busqueda or l.split("|")[1] == busqueda))]
        if len(nuevas_lineas) == len(lineas):
            bot.send_message(message.chat.id, "❌ No se encontró ese cliente o Key.", reply_markup=teclado_inline())
            return
        guardar_base(nuevas_lineas, sha, f"Eliminar {busqueda}")
        bot.send_message(message.chat.id, f"🗑️ Key de `{busqueda}` eliminada correctamente.", parse_mode="Markdown", reply_markup=teclado_inline())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

def iniciar_bot():
    bot.remove_webhook()
    bot.infinity_polling(skip_pending=True)

if __name__ == "__main__":
    Thread(target=iniciar_bot, daemon=True).start()
    run_web()
