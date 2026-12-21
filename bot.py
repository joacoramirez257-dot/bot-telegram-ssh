import os
import telebot
from github import Github
from flask import Flask
from threading import Thread

# Configuración desde variables de entorno
TOKEN_TELEGRAM = os.environ.get("TOKEN_TELEGRAM")
TOKEN_GITHUB = os.environ.get("TOKEN_GITHUB")
REPO_NAME = "tu_usuario/base-ssh" # Cambia esto por tu usuario y repo

bot = telebot.TeleBot(TOKEN_TELEGRAM)
g = Github(TOKEN_GITHUB)
repo = g.get_repo(REPO_NAME)

# Servidor web mínimo para mantener el bot activo en hosting gratuito
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot activo"

def run_web():
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

# Comando para crear usuario/clave en GitHub
@bot.message_handler(commands=['crear'])
def crear_ssh(message):
    try:
        # Formato esperado: /crear usuario contraseña dias
        datos = message.text.split()
        if len(datos) != 4:
            bot.reply_to(message, "Uso correcto: `/crear usuario contraseña dias`", parse_mode="Markdown")
            return

        usuario, password, dias = datos[1], datos[2], datos[3]
        contenido = f"USUARIO={usuario}\nPASS={password}\nDIAS={dias}"
        ruta_archivo = f"usuarios/{usuario}.txt"

        # Crea el archivo en GitHub
        repo.create_file(ruta_archivo, f"Crear usuario {usuario}", contenido)
        bot.reply_to(message, f"✅ Cuenta registrada:\n👤 User: `{usuario}`\n🔑 Pass: `{password}`\n⏳ Días: {dias}", parse_mode="Markdown")
    
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {str(e)}")

if __name__ == "__main__":
    Thread(target=run_web).start()
    bot.infinity_polling()
