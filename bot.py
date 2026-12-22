import os
import telebot
import paramiko
from datetime import datetime, timedelta
from github import Github
from flask import Flask
from threading import Thread

TOKEN_TELEGRAM = os.environ.get("TOKEN_TELEGRAM")
TOKEN_GITHUB = os.environ.get("TOKEN_GITHUB")
REPO_NAME = "joacoramirez257-dot/base"

# --- CONFIGURACIÓN DE TU SERVIDOR VPS (POR IP) ---
VPS_IP = os.environ.get("VPS_IP", "SIN_IP")
VPS_USER = "root"
VPS_PASS = os.environ.get("VPS_PASS", "SIN_CLAVE")

# Seguridad: Pon aquí tu ID numérico de Telegram si quieres que solo tú uses el bot (0 = todos)
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

bot = telebot.TeleBot(TOKEN_TELEGRAM)
g = Github(TOKEN_GITHUB)
repo = g.get_repo(REPO_NAME)

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot SSH Activo"

def run_web():
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

def es_admin(message):
    if ADMIN_ID == 0:
        return True
    return message.from_user.id == ADMIN_ID

def ejecutar_ssh(comando):
    if VPS_IP == "SIN_IP" or VPS_PASS == "SIN_CLAVE":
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
    if not es_admin(message):
        return
    texto = (
        "🛡️ *PANEL DE CONTROL SSH - VPS*\n\n"
        "📌 *Comandos disponibles:*\n"
        "➕ `/crear usuario clave dias` — Crea cuenta SSH real\n"
        "🔄 `/renovar usuario dias` — Extiende días de un usuario\n"
        "🗑️ `/borrar usuario` — Elimina usuario del VPS y GitHub\n"
        "📋 `/lista` — Muestra usuarios creados y vencimientos\n"
        "📊 `/estado` — Verifica conexión y consumo del VPS\n"
        "🛠️ `/instalar_puertos` — Abre puertos 80 y 443 en tu VPS\n\n"
        "💡 *Ejemplo:* `/crear juan 1234 30`"
    )
    bot.reply_to(message, texto, parse_mode="Markdown")

@bot.message_handler(commands=['crear'])
def crear_ssh(message):
    if not es_admin(message):
        return
    try:
        datos = message.text.split()
        if len(datos) != 4:
            bot.reply_to(message, "❌ Uso: `/crear usuario clave dias`\nEj: `/crear juan 1234 30`", parse_mode="Markdown")
            return

        usuario, password, dias = datos[1], datos[2], int(datos[3])
        fecha_exp = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")

        # 1. Crear o actualizar usuario real en el VPS
        cmd = (
            f"id -u {usuario} &>/dev/null && "
            f"(usermod -e {fecha_exp} {usuario} && echo '{usuario}:{password}' | chpasswd) || "
            f"(useradd -M -s /bin/false -e {fecha_exp} {usuario} && echo '{usuario}:{password}' | chpasswd)"
        )
        _, error = ejecutar_ssh(cmd)
        if error and "warning" not in error.lower():
            raise Exception(error)

        # 2. Guardar respaldo en GitHub sin error 'sha'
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
        bot.reply_to(message, respuesta, parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")

@bot.message_handler(commands=['renovar'])
def renovar_ssh(message):
    if not es_admin(message):
        return
    try:
        datos = message.text.split()
        if len(datos) != 3:
            bot.reply_to(message, "❌ Uso: `/renovar usuario dias`\nEj: `/renovar juan 30`", parse_mode="Markdown")
            return

        usuario, dias = datos[1], int(datos[2])
        fecha_exp = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")

        _, error = ejecutar_ssh(f"usermod -e {fecha_exp} {usuario}")
        if error:
            raise Exception(error)

        bot.reply_to(message, f"🔄 Usuario `{usuario}` renovado hasta el *{fecha_exp}*.", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")

@bot.message_handler(commands=['borrar'])
def borrar_ssh(message):
    if not es_admin(message):
        return
    try:
        datos = message.text.split()
        if len(datos) != 2:
            bot.reply_to(message, "❌ Uso: `/borrar usuario`", parse_mode="Markdown")
            return

        usuario = datos[1]
        ejecutar_ssh(f"pkill -u {usuario}; userdel -f {usuario}")

        try:
            archivo = repo.get_contents(f"usuarios/{usuario}.txt")
            repo.delete_file(f"usuarios/{usuario}.txt", f"Borrar {usuario}", archivo.sha)
        except:
            pass

        bot.reply_to(message, f"🗑️ Usuario `{usuario}` eliminado del VPS y de GitHub.", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")

@bot.message_handler(commands=['lista'])
def listar_ssh(message):
    if not es_admin(message):
        return
    try:
        salida, _ = ejecutar_ssh("awk -F: '$3 >= 1000 && $1 != \"nobody\" {print $1}' /etc/passwd")
        if not salida:
            bot.reply_to(message, "📋 No hay usuarios SSH creados en el VPS.")
            return
        usuarios = salida.splitlines()
        lista_txt = "\n".join([f"• `{u}`" for u in usuarios])
        bot.reply_to(message, f"📋 *Usuarios en VPS ({len(usuarios)}):*\n\n{lista_txt}", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")

@bot.message_handler(commands=['estado'])
def estado_vps(message):
    if not es_admin(message):
        return
    try:
        salida, _ = ejecutar_ssh("uptime -p && free -m | awk 'NR==2{printf \"RAM: %s/%sMB\", $3,$2}'")
        bot.reply_to(message, f"📊 *Estado del VPS ({VPS_IP}):*\n\n🟢 En línea\n⏱️ {salida}", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"🔴 Sin conexión al VPS: {str(e)}")

@bot.message_handler(commands=['instalar_puertos'])
def instalar_puertos(message):
    if not es_admin(message):
        return
    try:
        bot.reply_to(message, "⏳ Configurando Dropbear en puertos 80 y 443 en tu VPS...")
        cmd = (
            "apt-get update -y && apt-get install -y dropbear && "
            "sed -i 's/NO_START=1/NO_START=0/g' /etc/default/dropbear && "
            "sed -i 's/DROPBEAR_PORT=22/DROPBEAR_PORT=443/g' /etc/default/dropbear && "
            "sed -i 's/DROPBEAR_EXTRA_ARGS=/DROPBEAR_EXTRA_ARGS=\"-p 80\"/g' /etc/default/dropbear && "
            "service dropbear restart"
        )
        ejecutar_ssh(cmd)
        bot.reply_to(message, "✅ *Puertos 80 y 443 activos* en tu VPS. Ya puedes conectar tu app VPN con la IP.", parse_mode="Markdown")
    except Exception as e:
        bot.reply_to(message, f"❌ Error instalando puertos: {str(e)}")

if __name__ == "__main__":
    Thread(target=run_web).start()
    bot.infinity_polling()
