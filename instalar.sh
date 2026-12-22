#!/bin/bash
URL_KEYS="https://githubusercontent.com"

clear
echo "=================================================="
echo "       SCRIPT ADMINISTRADOR SSH - BY JOACO        "
echo "=================================================="
read -p "🔑 Ingresa tu Key de acceso: " MI_KEY

DATOS=$(curl -s "$URL_KEYS" | grep "|$MI_KEY|")

if [ -z "$DATOS" ]; then
    echo "❌ KEY INVALIDA O ELIMINADA."
    rm -f instalar.sh
    exit 1
fi

CLIENTE=$(echo "$DATOS" | cut -d'|' -f1)
FECHA_VENCE=$(echo "$DATOS" | cut -d'|' -f3)
HOY=$(date +%Y-%m-%d)

if [[ "$HOY" > "$FECHA_VENCE" ]]; then
    echo "⏳ TU KEY VENCIO EL $FECHA_VENCE. CONTACTA A JOACO."
    rm -f instalar.sh
    exit 1
fi

echo "✅ BIENVENIDO $CLIENTE | KEY VALIDA HASTA: $FECHA_VENCE"
sleep 2

while true; do
    clear
    echo "=================================================="
    echo "     MENU PRINCIPAL SSH - CREDITO: JOACO          "
    echo "     Cliente: $CLIENTE | Vence: $FECHA_VENCE      "
    echo "=================================================="
    echo " [1] Crear Usuario SSH"
    echo " [2] Eliminar Usuario SSH"
    echo " [3] Activar Puertos 80 y 443 (Dropbear)"
    echo " [4] Ver Usuarios Conectados / Creados"
    echo " [0] Salir"
    echo "=================================================="
    read -p "Selecciona una opcion: " OPC

    case $OPC in
        1)
            read -p "Usuario: " USR
            read -p "Contraseña: " PWD
            read -p "Dias: " DIAS
            EXP=$(date -d "+$DIAS days" +%Y-%m-%d)
            useradd -M -s /bin/false -e $EXP $USR && echo "$USR:$PWD" | chpasswd
            echo "✅ Usuario $USR creado (Vence: $EXP)"
            read -p "Presiona Enter..."
            ;;
        2)
            read -p "Usuario a eliminar: " USR
            pkill -u $USR; userdel -f $USR
            echo "🗑️ Usuario $USR eliminado."
            read -p "Presiona Enter..."
            ;;
        3)
            apt-get update -y && apt-get install -y dropbear
            sed -i 's/NO_START=1/NO_START=0/g' /etc/default/dropbear
            sed -i 's/DROPBEAR_PORT=22/DROPBEAR_PORT=443/g' /etc/default/dropbear
            sed -i 's/DROPBEAR_EXTRA_ARGS=/DROPBEAR_EXTRA_ARGS="-p 80"/g' /etc/default/dropbear
            service dropbear restart
            echo "✅ Puertos 80 y 443 activados."
            read -p "Presiona Enter..."
            ;;
        4)
            awk -F: '$3 >= 1000 && $1 != "nobody" {print "• " $1}' /etc/passwd
            read -p "Presiona Enter..."
            ;;
        0)
            exit 0
            ;;
    esac
done

