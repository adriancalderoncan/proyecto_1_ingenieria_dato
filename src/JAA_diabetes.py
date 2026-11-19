# archivo maestro del proyecto
# esta hecho a partir del codigo del orquestador que nos dieron en clase
# llama uno detras de otro a los scripts de cada historia y lo apunta todo en un log

import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# carpeta donde esta este archivo, que es la carpeta src con todos los scripts
CARPETA = Path(__file__).resolve().parent

# el nombre del log lleva la fecha de hoy como pide el enunciado
# lo guardamos en la carpeta principal del proyecto
fecha = datetime.now().strftime("%Y-%m-%d")
LOG_FILE = CARPETA.parent / f"JAA_diabetes_{fecha}.log"

# cada linea del log lleva la hora, el tipo de mensaje y el texto
logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s - %(levelname)s - %(message)s")


def ejecutar_proceso(script_name):
    logging.info(f"Iniciando ejecución de: {script_name}")
    ruta_script = CARPETA / script_name

    # lanzamos el script con el mismo python que esta ejecutando este archivo
    # el X utf8 es para que no haya problemas con las tildes
    result = subprocess.run([sys.executable, "-X", "utf8", str(ruta_script)],
                            capture_output=True, text=True, encoding="utf-8")

    # pasamos al log todo lo que ha escrito el script con sus print
    for linea in result.stdout.splitlines():
        logging.info(f"{script_name} {linea}")

    # returncode vale 0 si el script ha terminado bien
    if result.returncode == 0:
        logging.info(f"ÉXITO al ejecutar {script_name}")
    else:
        logging.error(f"ERROR en {script_name}: {result.stderr}")
        raise Exception(f"Fallo crítico en {script_name}")


if __name__ == "__main__":
    logging.info("Empieza el flujo del proyecto")

    # los scripts van en este orden porque cada uno usa lo que guarda el anterior
    scripts = ["HU1_HU3.py", "HU-4.py", "HU-5.py", "HU-6.py"]
    for script in scripts:
        try:
            ejecutar_proceso(script)
        except Exception as e:
            # si un script falla paramos porque los siguientes no tendrian sus datos
            logging.critical("Flujo interrumpido.")
            sys.exit(1)

    logging.info("Flujo terminado sin errores")
