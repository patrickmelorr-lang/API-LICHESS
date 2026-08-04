#!/usr/bin/env python3
"""
Crea automaticamente los torneos semanales del Club de Ajedrez Lucyana en Lichess
y envia por Telegram el mensaje listo para copiar y pegar en WhatsApp.

USO
    python crear_torneos.py semana            -> clasicos de lunes a viernes
    python crear_torneos.py finde             -> sabado y domingo
    python crear_torneos.py semana --dry-run  -> simula, NO crea nada

VARIABLES DE ENTORNO
    LICHESS_TOKEN      (obligatoria) token con scope tournament:write
    TELEGRAM_TOKEN     (opcional)    token del bot de BotFather
    TELEGRAM_CHAT_ID   (opcional)    tu chat id
    DRY_RUN            (opcional)    "true" para simular
"""

import os
import sys
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

# =========================================================================
#  CONFIGURACION  --  esto es lo unico que vas a tocar con el tiempo
# =========================================================================

LIMA = ZoneInfo("America/Lima")
TEAM_ID = "ie-lucyana"
API_TORNEOS = "https://lichess.org/api/tournament"

# --- Ancla de la numeracion -------------------------------------------
# El lunes 03/08/2026 fue el torneo N.o 995.
# A partir de esto se calcula CUALQUIER numero, hacia adelante o atras,
# sin guardar nada en ningun lado. Esto se llama "funcion pura".
LUNES_ANCLA = date(2026, 8, 3)
NUMERO_ANCLA = 995
TORNEOS_POR_SEMANA = 9

NOMBRE_BASE = "TORNEO CLUB LUCYANA"   # Lichess le agrega " Arena" solo
LIMITE_NOMBRE = 30                     # limite duro de Lichess

DESCRIPCION = (
    "Les saluda el Profesor Roger Hernan Cucho De La Cruz, Lider del Club de "
    "Ajedrez Lucyana, nuestros torneos: Lunes a viernes 8:00 P.M. (CLASICO). "
    "Los sabados a las 5:00 p.m. (BLITZ) y 7:00 p.m. (AJEDREZ 960). "
    "Los domingos tenemos 2 torneos a las 5:00 p.m. (RAPIDA) y 7:00 p.m. "
    "(BULLET). HORA PERUANA\n"
    "Registrar en el formulario su inscripcion al Torneo\n"
    "https://forms.gle/uuGQBZLHD6vWoYyX6\n"
    "(Opcional y solo se registra una vez)\n"
    "Unirse al Whatsapp: https://chat.whatsapp.com/F3DbRI9phwj33MplEcw137\n"
    "Unirse al equipo: https://lichess.org/team/ie-lucyana"
)

LINK_WHATSAPP = "chat.whatsapp.com/F3DbRI9phwj33MplEcw137"
LINK_EQUIPO = "lichess.org/team/ie-lucyana"

# --- Plantilla de la semana -------------------------------------------
# idx  = posicion dentro de la serie de 9 (define el numero del torneo)
# dow  = dia de la semana (0=lunes ... 6=domingo)
# hora = hora de inicio en Lima (24h)
PLANTILLA = [
    {"idx": 0, "dow": 0, "hora": 20, "dia": "LUNES",     "tipo": "Clasica",
     "clock": 30, "inc": 0, "minutos": 150, "variant": "standard"},
    {"idx": 1, "dow": 1, "hora": 20, "dia": "MARTES",    "tipo": "Clasica",
     "clock": 30, "inc": 0, "minutos": 150, "variant": "standard"},
    {"idx": 2, "dow": 2, "hora": 20, "dia": "MIERCOLES", "tipo": "Clasica",
     "clock": 30, "inc": 0, "minutos": 150, "variant": "standard"},
    {"idx": 3, "dow": 3, "hora": 20, "dia": "JUEVES",    "tipo": "Clasica",
     "clock": 30, "inc": 0, "minutos": 150, "variant": "standard"},
    {"idx": 4, "dow": 4, "hora": 20, "dia": "VIERNES",   "tipo": "Clasica",
     "clock": 30, "inc": 0, "minutos": 150, "variant": "standard"},

    {"idx": 5, "dow": 5, "hora": 17, "dia": "SABADO 5:00 P.M. - BLITZ",
     "tipo": "Blitz", "clock": "ALTERNA", "inc": 0, "minutos": 60,
     "variant": "standard"},
    {"idx": 6, "dow": 5, "hora": 19, "dia": "SABADO 7:00 P.M. - AJEDREZ 960",
     "tipo": "Ajedrez 960", "clock": 4, "inc": 0, "minutos": 45,
     "variant": "chess960"},
    {"idx": 7, "dow": 6, "hora": 17, "dia": "DOMINGO 5:00 P.M. - RAPIDA",
     "tipo": "Rapida", "clock": 10, "inc": 0, "minutos": 60,
     "variant": "standard"},
    {"idx": 8, "dow": 6, "hora": 19, "dia": "DOMINGO 7:00 P.M. - BULLET",
     "tipo": "Bullet", "clock": 1, "inc": 0, "minutos": 45,
     "variant": "standard"},
]

GRUPOS = {
    "semana": [0, 1, 2, 3, 4],   # clasicos lunes a viernes
    "finde":  [5, 6, 7, 8],      # sabado y domingo
}

# Opciones fijas de todos los torneos
OPCIONES = {
    "rated": "true",         # por puntos
    "berserkable": "true",   # permitir berserk
    "streakable": "true",    # racha de victorias
    "hasChat": "false",      # sala de chat desactivada
}

PAUSA_ENTRE_TORNEOS = 2      # segundos, para no chocar con el rate limit


# =========================================================================
#  LOGICA DE FECHAS Y NUMERACION
# =========================================================================

def lunes_objetivo(modo: str, hoy: date) -> date:
    """Devuelve el lunes de la semana a la que pertenecen los torneos a crear.

    modo 'semana': corre el domingo -> apunta al lunes SIGUIENTE.
    modo 'finde' : corre el viernes -> apunta al lunes de ESA MISMA semana.
    """
    if modo == "semana":
        dias = (0 - hoy.weekday()) % 7
        if dias == 0:
            dias = 7          # si lo corres un lunes, apunta al siguiente
        return hoy + timedelta(days=dias)
    return hoy - timedelta(days=hoy.weekday())


def semanas_desde_ancla(lunes: date) -> int:
    return (lunes - LUNES_ANCLA).days // 7


def numero_torneo(lunes: date, idx: int) -> int:
    return NUMERO_ANCLA + semanas_desde_ancla(lunes) * TORNEOS_POR_SEMANA + idx


def reloj_blitz(lunes: date) -> int:
    """El blitz alterna 3+0 / 5+0 cada semana.
    Semana ancla (03/08/2026) -> 3+0.  Semana siguiente -> 5+0.
    """
    return 3 if semanas_desde_ancla(lunes) % 2 == 0 else 5


def duracion_legible(minutos: int) -> str:
    h, m = divmod(minutos, 60)
    if h and m:
        return f"{h}h {m}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def construir_torneos(modo: str, lunes: date) -> list:
    """Arma la lista de torneos concretos (numero, fecha exacta, parametros)."""
    torneos = []
    for t in PLANTILLA:
        if t["idx"] not in GRUPOS[modo]:
            continue

        clock = reloj_blitz(lunes) if t["clock"] == "ALTERNA" else t["clock"]
        fecha = lunes + timedelta(days=t["dow"])
        inicio = datetime(fecha.year, fecha.month, fecha.day,
                          t["hora"], 0, tzinfo=LIMA)
        numero = numero_torneo(lunes, t["idx"])
        nombre = f"{numero} {NOMBRE_BASE}"

        if len(nombre) > LIMITE_NOMBRE:
            raise ValueError(
                f"El nombre '{nombre}' tiene {len(nombre)} caracteres y "
                f"Lichess solo permite {LIMITE_NOMBRE}."
            )

        torneos.append({
            "numero": numero,
            "nombre": nombre,
            "dia": t["dia"],
            "tipo": t["tipo"],
            "clock": clock,
            "inc": t["inc"],
            "minutos": t["minutos"],
            "variant": t["variant"],
            "inicio": inicio,
            "start_ms": int(inicio.timestamp() * 1000),
        })
    return torneos


# =========================================================================
#  LLAMADAS A LA API
# =========================================================================

def crear_en_lichess(t: dict, token: str) -> str:
    """Crea un torneo y devuelve su id. Reintenta si hay rate limit (429)."""
    datos = {
        "name": t["nombre"],
        "clockTime": t["clock"],
        "clockIncrement": t["inc"],
        "minutes": t["minutos"],
        "startDate": t["start_ms"],
        "variant": t["variant"],
        "description": DESCRIPCION,
        "conditions.teamMember.teamId": TEAM_ID,
        **OPCIONES,
    }
    cabeceras = {"Authorization": f"Bearer {token}"}

    for intento in range(1, 4):
        r = requests.post(API_TORNEOS, headers=cabeceras, data=datos, timeout=30)

        if r.status_code == 429:
            print(f"    429 rate limit. Esperando 65s (intento {intento}/3)...")
            time.sleep(65)
            continue

        if r.status_code >= 400:
            raise RuntimeError(f"Lichess respondio {r.status_code}: {r.text[:400]}")

        return r.json()["id"]

    raise RuntimeError("Rate limit persistente despues de 3 intentos.")


def enviar_telegram(texto: str) -> None:
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Telegram no configurado (faltan secrets). Se omite el envio.")
        return

    # Sin parse_mode a proposito: asi los asteriscos llegan literales
    # y al pegarlos en WhatsApp se convierten en negrita.
    r = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data={
            "chat_id": chat_id,
            "text": texto,
            "disable_web_page_preview": "true",
        },
        timeout=30,
    )
    if r.status_code >= 400:
        print(f"Error enviando a Telegram: {r.status_code} {r.text[:300]}")
    else:
        print("Mensaje enviado a Telegram.")


# =========================================================================
#  MENSAJE PARA WHATSAPP
# =========================================================================

CABECERA_SEMANA = (
    "*COMUNIDAD AJEDRECISTICA SE COMPARTE LOS ENLACES DE LOS TORNEOS DE "
    "AJEDREZ CLASICO DE ESTA SEMANA (LUNES A VIERNES). 8:00 P.M. "
    "(HORA PERUANA). !!ESPERAMOS CONTAR CON SU PARTICIPACION Y SU APOYO EN "
    "LA DIFUSION DEL TORNEO EN SUS REDES SOCIALES!!* \u270d\u265f\u2764\U0001f525"
)

CABECERA_FINDE = (
    "*COMUNIDAD AJEDRECISTICA SE COMPARTE LOS ENLACES DE LOS TORNEOS DE "
    "ESTE FIN DE SEMANA (HORA PERUANA). !!ESPERAMOS CONTAR CON SU "
    "PARTICIPACION Y SU APOYO EN LA DIFUSION DEL TORNEO EN SUS REDES "
    "SOCIALES!!* \u270d\u265f\u2764\U0001f525"
)


def construir_mensaje(modo: str, torneos: list) -> str:
    lineas = [CABECERA_SEMANA if modo == "semana" else CABECERA_FINDE]

    for t in torneos:
        lineas.append(f"*{t['dia']}*")
        lineas.append(
            f"lichess.org/tournament/{t['id']} : {t['nombre']} Arena"
        )

    lineas.append(f"*Unirse al Whatsapp:* {LINK_WHATSAPP}")
    lineas.append(f"*Unirse al equipo:* {LINK_EQUIPO}")

    if modo == "semana":
        t = torneos[0]
        lineas.append(
            f"{t['clock']}+{t['inc']} \u2022 {t['tipo']} \u2022 "
            f"{duracion_legible(t['minutos'])}"
        )
        lineas.append("Por puntos \u2022 Torneo")
    else:
        for t in torneos:
            lineas.append(
                f"{t['tipo']}: {t['clock']}+{t['inc']} \u2022 "
                f"{duracion_legible(t['minutos'])} \u2022 Por puntos"
            )

    return "\n".join(lineas)


# =========================================================================
#  PROGRAMA PRINCIPAL
# =========================================================================

def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in GRUPOS:
        print("Uso: python crear_torneos.py [semana|finde] [--dry-run]")
        return 1

    modo = sys.argv[1]
    dry_run = ("--dry-run" in sys.argv
               or os.environ.get("DRY_RUN", "").lower() == "true")

    hoy = datetime.now(LIMA).date()
    lunes = lunes_objetivo(modo, hoy)
    torneos = construir_torneos(modo, lunes)

    print("=" * 62)
    print(f"Modo: {modo}   |   Hoy en Lima: {hoy}")
    print(f"Semana objetivo: lunes {lunes}  (semana #{semanas_desde_ancla(lunes)})")
    print(f"Torneos a crear: {len(torneos)}   |   DRY RUN: {dry_run}")
    print("=" * 62)

    ahora = datetime.now(LIMA)
    token = os.environ.get("LICHESS_TOKEN")
    if not token and not dry_run:
        print("ERROR: falta la variable de entorno LICHESS_TOKEN")
        return 1

    creados = []
    for t in torneos:
        etiqueta = (f"[{t['numero']}] {t['dia']:34s} "
                    f"{t['inicio']:%d/%m %H:%M}  "
                    f"{t['clock']}+{t['inc']} {t['minutos']}min "
                    f"{t['variant']}")

        if t["inicio"] <= ahora:
            print(f"  SALTADO (fecha pasada)  {etiqueta}")
            continue

        if dry_run:
            t["id"] = "XXXXXXXX"
            print(f"  SIMULADO  {etiqueta}")
        else:
            t["id"] = crear_en_lichess(t, token)
            print(f"  CREADO    {etiqueta}  -> {t['id']}")
            time.sleep(PAUSA_ENTRE_TORNEOS)

        creados.append(t)

    if not creados:
        print("\nNo se creo ningun torneo.")
        return 0

    mensaje = construir_mensaje(modo, creados)
    print("\n" + "-" * 62)
    print(mensaje)
    print("-" * 62 + "\n")

    if dry_run:
        print("DRY RUN: no se envio nada a Telegram.")
    else:
        enviar_telegram(mensaje)

    return 0


if __name__ == "__main__":
    sys.exit(main())
