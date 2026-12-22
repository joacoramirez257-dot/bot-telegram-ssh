import os
import telebot
from telebot import types
import paramiko
from datetime import datetime, timedelta
from github import Github
from flask import Flask
from threading import Thread

TOKEN_TELEGRAM = os.environ.get("TOKEN_TELEGRAM", "").strip()
TOKEN_GITHUB = os.environ.get("TOKEN_GITHUB", "").strip()
REPO_NAME = "joacoramirez257-dot/base"

VPS_IP = os.environ.get("VPS_IP", "SIN_IP").strip()
VPS_USER = "root"
VPS_PASS = os.environ.get("VPS_PASS", "SIN_CLAVE").strip()
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

bot = telebot.TeleBot(TOKEN_TELEGRAM)
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot SSH Activo"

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

def teclado_inline():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_crear = types.InlineKeyboardButton("➕ Crear SSH", callback_data="btn_crear")
    btn_renovar = types.InlineKeyboardButton("🔄 Renovar Usuario", callback_data="btn_renovar")
    btn_borrar = types.InlineKeyboardButton("🗑️ Eliminar Usuario", callback_data="btn_borrar")
    btn_lista = types.InlineKeyboardButton("📋 Lista Usuarios", callback_data="btn_lista")
    btn_estado = types.InlineKeyboardButton("📊 Estado VPS", callback_data="btn_estado")
    btn_puertos = types.InlineKeyboardButton("🛠️ Instalar Puertos", callback_data="btn_puertos")
    markup.add(btn_crear, btn_renovar, btn_borrar, btn_lista, btn_estado, btn_puertos)
    return markup

def ejecutar_ssh(comando):
    if VPS_IP == "SIN_IP" or VPS_PASS == "SIN_CLAVE" or not VPS_IP:
        raise Exception("Falta configurar VPS_IP y VPS_PASS en Render.")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(VPS_IP, username=VPS_USER, password=VPS_PASS, timeout=12)
    stdin, stdout, stderr = ssh.exec_command(comando)
    salida = stdout.read().decode().strip()
    error = stderr.read().decode().strip()
    ssh.close()
    return salida, error

@bot.message_handler(commands=['start', 'help', 'menu'])
def menu_principal(message):
    if not es_admin(message.from_user.id):
        return
    # Limpia el teclado de abajo si había quedado abierto antes
    msg_temp = bot.send_message(message.chat.id, "⏳ Cargando panel...", reply_markup=types.ReplyKeyboardRemove())
    bot.delete_message(message.chat.id, msg_temp.message_id)

    texto = (
        "🛡️ *PANEL DE CONTROL SSH - VPS*\n\n"
        "Selecciona una opción para administrar tu servidor:"
    )
    bot.send_message(message.chat.id, texto, parse_mode="Markdown", reply_markup=teclado_inline())

@bot.callback_query_handler(func=lambda call: True)
def manejar_botones(call):
    if not es_admin(call.from_user.id):
        return
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id

    if call.data == "btn_crear":
        msg = bot.send_message(chat_id, "👤 Escribe los datos separados por espacio:\n`usuario clave dias`\n\nEjemplo: `juan 1234 30`", parse_mode="Markdown")
        bot.register_next_step_handler(msg, procesar_crear)

    elif call.data == "btn_renovar":
        msg = bot.send_message(chat_id, "🔄 Escribe el usuario y los días a renovar:\n`usuario dias`\n\nEjemplo: `juan 30`", parse_mode="Markdown")
        bot.register_next_step_handler(msg, procesar_renovar)

    elif call.data == "btn_borrar":
        msg = bot.send_message(chat_id, "🗑️ Escribe el nombre del usuario que quieres eliminar:\n\nEjemplo: `juan`", parse_mode="Markdown")
        bot.register_next_step_handler(msg, procesar_borrar)

    elif call.data == "btn_lista":
        try:
            salida, _ = ejecutar_ssh("awk -F: '$3 >= 1000 && $1 != \"nobody\" {print $1}' /etc/passwd")
            if not salida:
                bot.send_message(chat_id, "📋 No hay usuarios SSH creados en el VPS.", reply_markup=teclado_inline())
                return
            usuarios = salida.splitlines()
            lista_txt = "\n".join([f"• `{u}`" for u in usuarios])
            bot.send_message(chat_id, f"📋 *Usuarios en VPS ({len(usuarios)}):*\n\n{lista_txt}", parse_mode="Markdown", reply_markup=teclado_inline())
        except Exception as e:
            bot.send_message(chat_id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

    elif call.data == "btn_estado":
        try:
            salida, _ = ejecutar_ssh("uptime -p && free -m | awk 'NR==2{printf \"RAM: %s/%sMB\", $3,$2}'")
            bot.send_message(chat_id, f"📊 *Estado del VPS ({VPS_IP}):*\n\n🟢 En línea\n⏱️ {salida}", parse_mode="Markdown", reply_markup=teclado_inline())
        except Exception as e:
            bot.send_message(chat_id, f"🔴 Sin conexión al VPS: {str(e)}", reply_markup=teclado_inline())

    elif call.data == "btn_puertos":
        try:
            bot.send_message(chat_id, "⏳ Configurando Dropbear en puertos 80 y 443 en tu VPS...")
            cmd = (
                "apt-get update -y && apt-get install -y dropbear && "
                "sed -i 's/NO_START=1/NO_START=0/g' /etc/default/dropbear && "
                "sed -i 's/DROPBEAR_PORT=22/DROPBEAR_PORT=443/g' /etc/default/dropbear && "
                "sed -i 's/DROPBEAR_EXTRA_ARGS=/DROPBEAR_EXTRA_ARGS=\"-p 80\"/g' /etc/default/dropbear && "
                "service dropbear restart"
            )
            ejecutar_ssh(cmd)
            bot.send_message(chat_id, "✅ *Puertos 80 y 443 activos* en tu VPS. Ya puedes conectar tu app VPN con la IP.", parse_mode="Markdown", reply_markup=teclado_inline())
        except Exception as e:
            bot.send_message(chat_id, f"❌ Error instalando puertos: {str(e)}", reply_markup=teclado_inline())

def procesar_crear(message):
    try:
        datos = message.text.split()
        if len(datos) != 3:
            bot.send_message(message.chat.id, "❌ Formato incorrecto. Toca *➕ Crear SSH* e intenta así:\n`juan 1234 30`", parse_mode="Markdown", reply_markup=teclado_inline())
            return

        usuario, password, dias = datos[0], datos[1], int(datos[2])
        fecha_exp = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")

        cmd = (
            f"id -u {usuario} &>/dev/null && "
            f"(usermod -e {fecha_exp} {usuario} && echo '{usuario}:{password}' | chpasswd) || "
            f"(useradd -M -s /bin/false -e {fecha_exp} {usuario} && echo '{usuario}:{password}' | chpasswd)"
        )
        _, error = ejecutar_ssh(cmd)
        if error and "warning" not in error.lower():
            raise Exception(error)

        repo = get_repo()
        contenido = f"USUARIO={usuario}\nPASSWORD={password}\nVENCE={fecha_exp}\nIP={VPS_IP}\nPUERTOS=80,443"
        ruta = f"usuarios/{usuario}.txt"
        try:
            archivo = repo.get_contents(ruta)
            repo.update_file(ruta, f"Actualizar {usuario}", contenido, archivo.sha)
        except:
            repo.create_file(ruta, f"Crear {usuario}", contenido)

        respuesta = (
            f"✅ *CUENTA SSH ACTIVA*\n\n"
            f"🌐 *IP / Host:* `{VPS_IP}`\n"
            f"👤 *Usuario:* `{usuario}`\n"
            f"🔑 *Contraseña:* `{password}`\n"
            f"📅 *Vence:* `{fecha_exp}` ({dias} días)\n"
            f"🔌 *Puertos:* `22, 80, 443`"
        )
        bot.send_message(message.chat.id, respuesta, parse_mode="Markdown", reply_markup=teclado_inline())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

def procesar_renovar(message):
    try:
        datos = message.text.split()
        if len(datos) != 2:
            bot.send_message(message.chat.id, "❌ Formato incorrecto. Usa: `juan 30`", parse_mode="Markdown", reply_markup=teclado_inline())
            return

        usuario, dias = datos[0], int(datos[1])
        fecha_exp = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")
        _, error = ejecutar_ssh(f"usermod -e {fecha_exp} {usuario}")
        if error:
            raise Exception(error)
        bot.send_message(message.chat.id, f"✅ Usuario `{usuario}` renovado hasta el *{fecha_exp}*.", parse_mode="Markdown", reply_markup=teclado_inline())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

def procesar_borrar(message):
    try:
        usuario = message.text.strip()
        ejecutar_ssh(f"pkill -u {usuario}; userdel -f {usuario}")
        try:
            repo = get_repo()
            archivo = repo.get_contents(f"usuarios/{usuario}.txt")
            repo.delete_file(f"usuarios/{usuario}.txt", f"Borrar {usuario}", archivo.sha)
        except:
            pass
        bot.send_message(message.chat.id, f"🗑️ Usuario `{usuario}` eliminado del VPS y de GitHub.", parse_mode="Markdown", reply_markup=teclado_inline())
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}", reply_markup=teclado_inline())

def iniciar_bot():
    bot.remove_webhook()
    bot.infinity_polling(skip_pending=True)

if __name__ == "__main__":
    Thread(target=iniciar_bot, daemon=True).start()
    run_web()
