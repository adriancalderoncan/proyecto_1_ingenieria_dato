# HU1, HU2 y HU3 en un solo script para poder llamarlo desde el archivo maestro
# junta lo que hacian h1.py, h2webscraping.py y h3.py, que se quedan como estaban
# HU1 saca los medicamentos de la API de CIMA
# HU2 hace web scraping de las fichas tecnicas
# HU3 añade los precios del Nomenclator

import json
import math
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

# sacamos las rutas a partir de la carpeta del proyecto
# asi da igual desde donde se lance el script
RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
SALIDA_HU1 = DATA / "HU1_medicamentos_diabetes.xlsx"
SALIDA_HU2 = DATA / "HU2_medicamentos_diabetes.xlsx"
SALIDA_HU3 = DATA / "HU3_medicamentos_diabetes.xlsx"
NOMENCLATOR = DATA / "nomenclator.xls"

# la sesion usa la misma conexion para todas las peticiones y asi va mucho mas rapido
sesion = requests.Session()

headers = {
    "Content-Type": "application/json"
}


# el servidor de CIMA a veces corta la conexion y eso paraba todo el proceso
# esta funcion hace la peticion y si falla lo vuelve a intentar hasta 3 veces
# si le pasamos datos hace un POST y si no hace un GET
# si a la tercera sigue fallando deja que salte el error para que se vea en el log
def pedir(url, datos=None):
    for intento in range(1, 4):
        try:
            if datos is None:
                response = sesion.get(url, timeout=60)
            else:
                response = sesion.post(url, headers=headers, data=datos, timeout=60)
            return response
        except requests.RequestException:
            print("Intento", intento, "fallido para", url)
            if intento == 3:
                raise
            # esperamos 10 segundos antes de volver a probar
            time.sleep(10)


# HU1
# medicamentos de la enfermedad sacados de la API de CIMA
print("HU-1 API de CIMA")

url_1 = "https://cima.aemps.es/cima/rest/buscarEnFichaTecnica?pagina="
url_2 = "https://cima.aemps.es/cima/rest/medicamento?nregistro="

payload = json.dumps([
    {
        "seccion": "4.1",
        "texto": "diabetes",
        "contiene": 1
    }
])

# pedimos la primera pagina para saber cuantos registros hay en total y cuantos vienen por pagina
# asi calculamos cuantas paginas hay que pedir en vez de poner un numero fijo
response = pedir(url_1 + "1", payload)
primera = json.loads(response.text)
total_filas = primera["totalFilas"]
tamanio_pagina = primera["tamanioPagina"]

# ceil redondea hacia arriba, por ejemplo 1582 entre 200 da 7,9 y nos quedamos con 8
num_paginas = math.ceil(total_filas / tamanio_pagina)
print("Total de registros", total_filas, "paginas", num_paginas)

medicamentos = []
medicamentos.extend(primera.get("resultados", []))

# la primera pagina ya la tenemos asi que empezamos por la segunda
for i in range(2, num_paginas + 1):
    print("Obteniendo medicamentos de la pagina", i)
    response = pedir(url_1 + str(i), payload)
    pagina_medicamentos = json.loads(response.text)
    medicamentos.extend(pagina_medicamentos.get("resultados", []))

nregistros = []
for dat in medicamentos:
    nregistros.append(dat.get("nregistro"))
print("Numeros de registro obtenidos", len(nregistros))

# hacemos un GET por cada nregistro para sacar la ficha completa del medicamento
infomedslis = []
for i in nregistros:
    try:
        response = pedir(url_2 + i)
        infomedslis.append(json.loads(response.text))
    except Exception:
        print("Error al obtener el medicamento", i)
print("Medicamentos descargados", len(infomedslis))

filas = []
for med in infomedslis:
    # el codigo nacional lo cogemos de la primera presentacion
    presentaciones = med.get("presentaciones", [])
    if len(presentaciones) > 0:
        cn = presentaciones[0].get("cn")
    else:
        cn = None

    forma = med.get("formaFarmaceuticaSimplificada")
    if forma:
        forma_farmaceutica_simplificada = forma.get("nombre")
    else:
        forma_farmaceutica_simplificada = None

    estado = med.get("estado", {})
    estado_aut = estado.get("aut")
    estado_rev = estado.get("rev")

    # en docs el tipo 1 es la ficha tecnica y urlHtml es su version en html
    url_ficha = None
    for doc in med.get("docs", []):
        if doc.get("tipo") == 1 and doc.get("urlHtml", "").endswith(".html"):
            url_ficha = doc.get("urlHtml")

    url_foto = None
    for foto in med.get("fotos", []):
        if "material" in foto.get("tipo", "") and foto.get("url", "").endswith(".jpg"):
            url_foto = foto.get("url")

    vias = []
    for via in med.get("viasAdministracion", []):
        vias.append(via.get("nombre"))

    fila = {
        "nregistro": med.get("nregistro"),
        "nombre": med.get("nombre"),
        "pactivos": med.get("pactivos"),
        "labtitular": med.get("labtitular"),
        "labcomercializador": med.get("labcomercializador"),
        "cn": cn,
        "dosis": med.get("dosis"),
        "forma_farmaceutica_simplificada": forma_farmaceutica_simplificada,
        "estado_aut": estado_aut,
        "estado_rev": estado_rev,
        "comercializado": int(med.get("comerc", False)),
        "requiere_receta": int(med.get("receta", False)),
        "generico": int(med.get("generico", False)),
        "afecta_conduccion": int(med.get("conduc", False)),
        "triangulo_negro": int(med.get("triangulo", False)),
        "medicamento_huerfano": int(med.get("huerfano", False)),
        "biosimilar": int(med.get("biosimilar", False)),
        "url_html_ficha_tecnica": url_ficha,
        "url_foto_materiales": url_foto,
        "num_registros_atc": len(med.get("atcs", [])),
        "num_principios_activos": len(med.get("principiosActivos", [])),
        "num_excipientes": len(med.get("excipientes", [])),
        "vias_administracion": ", ".join(vias),
    }
    filas.append(fila)

df = pd.DataFrame(filas)
df.to_excel(SALIDA_HU1, index=False)
print("Dataset de HU-1 guardado", df.shape)

# volvemos a leer el excel como hacia h2webscraping.py
# asi las columnas tienen los mismos tipos que con los scripts de antes
df = pd.read_excel(SALIDA_HU1)


# HU2
# web scraping de las fichas tecnicas
print("HU-2 web scraping de las fichas tecnicas")
# contamos las palabras de la seccion 4.4
# contamos cuantas tablas hay en todo el html
# contamos cuantas veces aparece grave o graves en todo el texto

palabras_seccion_4_4 = []
numero_tablas_medicamentos = []
indicador_riesgo_severo = []

for i in range(0, len(df["url_html_ficha_tecnica"])):
    url = df["url_html_ficha_tecnica"].iloc[i]
    response = pedir(url)
    html_parseado = BeautifulSoup(response.text, "html.parser")

    # palabras de la seccion 4.4
    # si no tiene seccion 4.4 find devuelve None y salta un AttributeError
    apartado_4_4 = html_parseado.find(id="4.4")
    try:
        contenido_4_4 = apartado_4_4.find_next_sibling()
        texto_4_4 = contenido_4_4.get_text(" ", strip=True)
        numero_palabras = len(texto_4_4.split())
    except AttributeError:
        print("El medicamento", i, "no tiene seccion 4.4")
        numero_palabras = "no tiene sección 4.4"
    palabras_seccion_4_4.append(numero_palabras)

    # numero de tablas
    # find_all nos da todas las tablas y len las cuenta
    numero_tablas_medicamentos.append(len(html_parseado.find_all("table")))

    # veces que sale grave o graves
    # quitamos los signos de puntuacion que se quedan pegados a las palabras
    contador_graves = 0
    texto_completo_html = html_parseado.get_text(" ", strip=True)
    for palabra in texto_completo_html.lower().split():
        palabra_limpia = palabra.strip(".,;:()")
        if palabra_limpia == "grave" or palabra_limpia == "graves":
            contador_graves += 1
    indicador_riesgo_severo.append(contador_graves)

df["palabras_seccion_4_4"] = palabras_seccion_4_4
df["numero_tablas"] = numero_tablas_medicamentos
df["indicador_riesgo_severo"] = indicador_riesgo_severo

df.to_excel(SALIDA_HU2, index=False)
print("Dataset de HU-2 guardado", df.shape)

# igual que en h3.py partimos del excel de la HU2
df_hu2 = pd.read_excel(SALIDA_HU2)


# HU3
# precios del Nomenclator del Ministerio de Sanidad
print("HU-3 Nomenclator")

# es el enlace que descarga el excel directamente
url = "https://www.sanidad.gob.es/profesionales/nomenclator.do?metodo=nomenclatorExcel"
response = pedir(url)

# wb es para escribir los bytes tal cual vienen
with open(NOMENCLATOR, "wb") as archivo:
    archivo.write(response.content)

df_precios = pd.read_excel(NOMENCLATOR)
print("Nomenclator descargado", df_precios.shape)

# nos quedamos con las columnas que pide el enunciado
# el copy es para tener una tabla nueva y que pandas no saque un aviso
df_precios_columnas_añadir = df_precios[[
    "Código Nacional",
    "Estado",
    "Precio de venta al público con IVA",
    "Precio de referencia",
    "Tratamiento de larga duración",
    "Especial control médico",
]].copy()

# cn en nuestro excel tiene decimales asi que pasamos el codigo nacional a decimal para poder cruzarlos
df_precios_columnas_añadir["Código Nacional"] = df_precios_columnas_añadir["Código Nacional"].astype("float64")

# con how left nos quedamos con todos los medicamentos aunque no esten en el Nomenclator
df_hu3 = df_hu2.merge(df_precios_columnas_añadir, left_on="cn", right_on="Código Nacional", how="left")
print("Medicamentos con precio", df_hu3["Código Nacional"].notna().sum(), "de", len(df_hu3))

df_hu3.to_excel(SALIDA_HU3, index=False)
print("Dataset de HU-3 guardado", df_hu3.shape)
