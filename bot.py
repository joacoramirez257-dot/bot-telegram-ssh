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

# --- DATOS DE TU SERVIDOR VPS ---
VPS_IP = os.environ.get("VPS_IP", "TU_IP_AQUI")
VPS_USER = "root"
VPS_PASS = os.environ.get("VPS_PASS", "TU_CLAVE_ROOT_AQUI")

bot = telebot.TeleBot(TOKEN_TELEGRAM)
g = Github(TOKEN_GITHUB)
repo = g.get_repo(REPO_NAME)

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot activo"

def run_web():
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

def crear_en_vps(usuario, password, dias):
    fecha_exp = (datetime.now() + timedelta(days=int(dias))).strftime("%Y-%m-%d")
    comando = f"useradd -M -s /bin/false -e {fecha_exp} {usuario} && echo '{usuario}:{password}' | chpasswd"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(VPS_IP, username=VPS_USER, password=VPS_PASS, timeout=10)
    stdin, stdout, stderr = ssh.exec_command(comando)
    error = stderr.read().decode()
    ssh.close()
    if error and "already exists" not in error:
        raise Exception(error)

@bot.message_handler(commands=['start', 'help'])
def bienvenida(message):
    bot.reply_to(message, "🤖 Bot SSH activo.\nUsa: /crear usuario clave dias\nEjemplo: /crear juan 1234 30")

@bot.message_handler(commands=['crear'])
def crear_ssh(message):
    try:
        datos = message.text.split()
        if len(datos) != 4:
            bot.reply_to(message, "❌ Uso correcto:\n/crear usuario clave dias\nEjemplo: /crear juan 1234 30")
            return

        usuario, password, dias = datos[1], datos[2], datos[3]
        
        # 1. Crear en el VPS real (si ya pusiste la IP)
        if VPS_IP != "TU_IP_AQUI":
            crear_en_vps(usuario, password, dias)

        # 2. Guardar o actualizar en GitHub (evita el error 'sha')
        contenido = f"USUARIO={usuario}\nPASSWORD={password}\nDIAS={dias}\nIP={VPS_IP}"
        ruta_archivo = f"usuarios/{usuario}.txt"
        
        try:
            archivo_existente = repo.get_contents(ruta_archivo)
            repo.update_file(ruta_archivo, f"Actualizar {usuario}", contenido, archivo_existente.sha)
        except:
            repo.create_file(ruta_archivo, f"Crear {usuario}", contenido)

        respuesta = (
            f"✅ *Cuenta SSH Creada*\n\n"
            f"🌐 *IP / Host:* `{VPS_IP}`\n"
            f"👤 *Usuario:* `{usuario}`\n"
            f"🔑 *Contraseña:* `{password}`\n"
            f"⏳ *Duración:* {dias} días\n"
            f"🔌 *Puertos:* 80 / 443"
        )
        bot.reply_to(message, respuesta, parse_mode="Markdown")

    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")

if __name__ == "__main__":
    Thread(target=run_web).start()
    bot.infinity_polling()
