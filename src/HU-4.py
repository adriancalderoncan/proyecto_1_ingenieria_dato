# HU4 limpieza de datos y graficas
# es lo mismo que el cuaderno h4.ipynb pero en un script para poder llamarlo desde el archivo maestro
# lee el excel de la HU3 y guarda el csv limpio y las graficas

from pathlib import Path

import matplotlib
# asi las graficas se guardan sin abrir ninguna ventana
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# sacamos las rutas a partir de la carpeta del proyecto
# asi da igual desde donde se lance el script
RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "data" / "HU3_medicamentos_diabetes.xlsx"
SALIDA = RAIZ / "data" / "HU4_medicamentos_diabetes_limpio.csv"
FIGURAS = RAIZ / "reportes" / "figuras"


# 1 cargamos los datos
df = pd.read_excel(ENTRADA)
print("Datos de HU-3:", df.shape)


# 2 filas y columnas que quitamos
# quitamos los medicamentos que no cruzan con el Nomenclator porque no tienen precio
df_clean = df.copy()
df_clean = df_clean.dropna(subset=["Código Nacional"])
print("Tras quitar los que no tienen precio:", df_clean.shape)

# el precio de referencia cuando existe es igual al de venta asi que lo quitamos
df_clean = df_clean.drop(columns=["Precio de referencia"])

# cambiamos los nombres de las columnas del Nomenclator
df_clean = df_clean.rename(columns={
    "Código Nacional": "codigo_nacional_nomenclator",
    "Estado": "estado",
    "Precio de venta al público con IVA": "precio_pvp_iva",
    "Tratamiento de larga duración": "tratamiento_larga_duracion",
    "Especial control médico": "especial_control_medico",
})

# el codigo nacional del Nomenclator es igual que cn asi que nos quedamos solo con cn
print("cn igual al codigo del Nomenclator:", (df_clean["cn"] == df_clean["codigo_nacional_nomenclator"]).all())
df_clean = df_clean.drop(columns=["codigo_nacional_nomenclator"])

# estas columnas tienen siempre el mismo valor despues de limpiar asi que no aportan nada
df_clean = df_clean.drop(columns=[
    "requiere_receta", "medicamento_huerfano", "triangulo_negro", "especial_control_medico",
])


# 3 nulos
# estado_rev esta casi todo vacio asi que solo guardamos si tiene revision con un 1 o no con un 0
df_clean["tiene_revision"] = 0
df_clean.loc[df_clean["estado_rev"].notna(), "tiene_revision"] = 1

# con la foto de materiales hacemos lo mismo, solo nos interesa saber si la tiene
df_clean["tiene_foto_materiales"] = 0
df_clean.loc[df_clean["url_foto_materiales"].notna(), "tiene_foto_materiales"] = 1

df_clean = df_clean.drop(columns=["estado_rev", "url_foto_materiales"])

# la url de la ficha tecnica la tienen todos y no aporta nada
df_clean = df_clean.drop(columns=["url_html_ficha_tecnica"])


# 4 tipos de datos
# los codigos los pasamos a texto
# cn viene con decimales asi que primero lo pasamos a entero para quitar el punto cero
df_clean["nregistro"] = df_clean["nregistro"].astype(str)
df_clean["cn"] = df_clean["cn"].astype(int).astype(str)

# estado_aut viene en milisegundos desde 1970 y lo pasamos a fecha
df_clean["estado_aut"] = pd.to_datetime(df_clean["estado_aut"], unit="ms")

# hay 3 medicamentos sin seccion 4.4 que tienen un texto en vez de un numero
# los pasamos a nulo y luego les ponemos 0 palabras
df_clean["palabras_seccion_4_4"] = pd.to_numeric(df_clean["palabras_seccion_4_4"], errors="coerce")
print("Filas sin seccion 4.4:", df_clean["palabras_seccion_4_4"].isna().sum())
df_clean["palabras_seccion_4_4"] = df_clean["palabras_seccion_4_4"].fillna(0)
df_clean["palabras_seccion_4_4"] = df_clean["palabras_seccion_4_4"].astype(int)


# 5 limpieza de la columna dosis
# queremos que todas las dosis queden como un numero, un espacio y mg
# y al final nos quedamos solo con el numero

# paso 1
# arreglamos a mano las filas que tenian la dosis mal o desconocida
# la dosis buena la sacamos del nombre del medicamento
correcciones_por_fila = {
    "150001": "15 mg",
    "150009": "15 mg",
    "150004": "30 mg",
    "150010": "30 mg",
    "98070001": "75 mg",
    "134006": "100 UI/ml",
    "1181265011": "2,5 mg/1000 mg",
    "1181265025": "7,5 mg/1000 mg",
    "86341": "50 mg/1000 mg",
    "86283": "50 mg/1000 mg",
    "86284": "50 mg/850 mg",
    "9529002": "6 mg/ml",
    "1161146005": "10 mg/5 mg",
    "6362003": "0,01 mg",
    "6362001": "0,005 mg",
    "10621014": "100 mg",
    "10621015": "100 mg",
}
for nregistro, dosis_correcta in correcciones_por_fila.items():
    df_clean.loc[df_clean["nregistro"] == nregistro, "dosis"] = dosis_correcta

# paso 2
# todo en minusculas y quitamos los espacios que sobran
df_clean["dosis"] = df_clean["dosis"].str.lower()
df_clean["dosis"] = df_clean["dosis"].str.split().str.join(" ")

# paso 3
# quitamos los nombres de los principios activos y otros textos que sobran
# ponemos primero los textos largos para que no se queden trozos sueltos
# algunos nombres vienen mal escritos en los datos y por eso estan dos veces
quitar = [
    "como hidrogenosulfato",
    "metformina hidrocloruro",
    "glucagón hidrocloruro",
    "losartan potasico",
    "losartan potasio",
    "losartan",
    "lisinopril dihidrato",
    "lisinopril",
    "simvastatina",
    "irbesartan",
    "telmisartan",
    "rivaroxaban",
    "pioglitazona",
    "glimepirida",
    "captopril",
    "clopidogrel",
    "clopidrogel",
    "clortalidona",
    "ramipril,",
    "ramipril",
    "acarbosa",
    "sitagliptina",
    "linagliptina",
    "linagiptina",
    "saxagliptina",
    "(empagliflozin/linagliptin) mg/mg",
    "/ comprimido",
    "/comprimido",
    "comprimidos",
    " de ",
]
for texto in quitar:
    df_clean["dosis"] = df_clean["dosis"].str.replace(texto, " ", regex=False)
df_clean["dosis"] = df_clean["dosis"].str.split().str.join(" ")

# paso 4
# casos sueltos con erratas, dosis al reves o sin unidad
casos_concretos = {
    "75 mh": "75 mg",
    "30 gm + 2 mg": "30 mg/2 mg",
    "1000/50 mg/mg": "50 mg/1000 mg",
    "850/50 mg/mg": "50 mg/850 mg",
    "50/1000 mg": "50 mg/1000 mg",
    "50/850 mg": "50 mg/850 mg",
    "15": "15 mg",
    "20": "20 mg",
    "0,5 mg desmopresina acetato/ 0,5 ml": "0,1 mg/ml",
    "10 microgramos": "0,01 mg",
    "20 microgramos": "0,02 mg",
    "120 microgramos": "0,12 mg",
    "4 µg/ml": "0,004 mg/ml",
}
df_clean["dosis"] = df_clean["dosis"].replace(casos_concretos)

# paso 5
# ponemos un espacio entre el numero y mg
for numero in "0123456789":
    df_clean["dosis"] = df_clean["dosis"].str.replace(numero + "mg", numero + " mg", regex=False)

# paso 6
# en los medicamentos con dos principios activos usamos siempre la barra para separar las dosis
separadores = {
    " + ": "/",
    " y ": "/",
    "-": "/",
    " / ": "/",
    "/ ": "/",
    " /": "/",
}
for viejo, nuevo in separadores.items():
    df_clean["dosis"] = df_clean["dosis"].str.replace(viejo, nuevo, regex=False)

# paso 7
# usamos el punto para los decimales que es lo que entiende python
# antes quitamos el punto de 1.000 porque es mil y no uno
df_clean["dosis"] = df_clean["dosis"].str.replace("1.000", "1000", regex=False)
df_clean["dosis"] = df_clean["dosis"].str.replace(",", ".", regex=False)
df_clean["dosis"] = df_clean["dosis"].str.replace("0.50 mg", "0.5 mg", regex=False)

# paso 8
# en las insulinas hay varias formas de escribir las unidades por ml y las dejamos todas iguales
df_clean["dosis"] = df_clean["dosis"].str.replace("unidades/ml", "UI/ml", regex=False)
df_clean["dosis"] = df_clean["dosis"].str.replace("ui/ml", "UI/ml", regex=False)
df_clean["dosis"] = df_clean["dosis"].str.replace("u/ml", "UI/ml", regex=False)

# paso 9
# columna con un 1 si la dosis es por ml y un 0 si no
# la hacemos ahora porque en el paso 11 quitamos lo de por ml
df_clean["dosis_por_ml"] = 0
df_clean.loc[df_clean["dosis"].str.contains("/ml"), "dosis_por_ml"] = 1

# paso 10
# pasamos las insulinas de unidades a mg
# en este diccionario esta cuantos mg hay en 100 unidades de cada insulina
# lo sacamos de la seccion 2 de cada ficha tecnica
mg_por_100_ui = {
    "INSULINA ASPARTA": 3.5,
    "INSULINA ASPARTA, INSULINA ASPARTA PROTAMINA+": 3.5,
    "INSULINA DEGLUDEC": 3.66,
    "INSULINA DETEMIR": 14.2,
    "INSULINA GLARGINA": 3.64,
    "INSULINA GLULISINA": 3.49,
    "INSULINA LISPRO": 3.5,
    "INSULINA LISPRO, INSULINA LISPRO PROTAMINA": 3.5,
    "INSULINA HUMANA": 3.5,
    "INSULINA HUMANA ISOFANA": 3.5,
    "INSULINA ISOFANA HUMANA PRB": 3.5,
    "INSULINA SOLUBLE NEUTRA": 3.5,
    "INSULINA SOLUBLE NEUTRA HUMANA PRB, INSULINA ISOFANA HUMANA PRB": 3.5,
}
es_insulina = df_clean["dosis"].str.contains("UI/ml")
ui_por_ml = df_clean.loc[es_insulina, "dosis"].str.split(" ").str[0].astype(float)
factor = df_clean.loc[es_insulina, "pactivos"].map(mg_por_100_ui)
# esto tiene que salir 0
print("Insulinas sin equivalencia en el diccionario:", factor.isna().sum())

# regla de tres para pasar las unidades a mg
mg_por_ml = (ui_por_ml * factor / 100).round(2)
df_clean.loc[es_insulina, "dosis"] = mg_por_ml.astype(str) + " mg/ml"
df_clean["dosis"] = df_clean["dosis"].str.replace(".0 mg/ml", " mg/ml", regex=False)

# paso 11
# quitamos lo de por ml para que todas acaben en mg
df_clean["dosis"] = df_clean["dosis"].str.replace("mg/ml", "mg", regex=False)

# paso 12
# en los que tienen dos dosis guardamos el segundo numero en otra columna
segunda_parte = df_clean["dosis"].str.split("/").str[1]
segundo_numero = segunda_parte.str.split(" ").str[0]
df_clean["dosis_numero_2"] = pd.to_numeric(segundo_numero, errors="coerce").fillna(0)

# paso 13
# en la columna dosis dejamos solo la primera dosis
df_clean["dosis"] = df_clean["dosis"].str.split("/").str[0]

# comprobamos que todo ha ido bien
# estos dos numeros tienen que salir 0
print("Filas que no acaban en mg:", (~df_clean["dosis"].str.endswith(" mg")).sum())
print("Filas que todavia tienen una barra:", df_clean["dosis"].str.contains("/").sum())

# paso 14
# nos quedamos con el numero de la dosis
df_clean["dosis_numero"] = df_clean["dosis"].str.split(" ").str[0].astype(float)


# 6 categorias
# tratamiento de larga duracion pasa de SI y NO a 1 y 0
df_clean["tratamiento_larga_duracion"] = df_clean["tratamiento_larga_duracion"].map({"SI": 1, "NO": 0})

# juntamos las formas farmaceuticas en 4 grupos
grupos_forma = {
    "COMPRIMIDO": "COMPRIMIDO",
    "COMPRIMIDO LIBERACION MODIFICADA": "COMPRIMIDO",
    "COMPRIMIDO SUBLINGUAL": "COMPRIMIDO",
    "CAPSULA": "CAPSULA",
    "INYECTABLE": "INYECTABLE",
    "PRODUCTO USO NASAL": "OTRA",
    "SOLUCIÓN/SUSPENSIÓN ORAL": "OTRA",
}
df_clean["forma_farmaceutica_simplificada"] = df_clean["forma_farmaceutica_simplificada"].map(grupos_forma)

# juntamos las vias de administracion en 3 grupos
grupos_via = {
    "VÍA ORAL": "ORAL",
    "VÍA SUBLINGUAL": "ORAL",
    "VÍA SUBCUTÁNEA": "INYECTABLE",
    "VÍA INTRAVENOSA, VÍA SUBCUTÁNEA": "INYECTABLE",
    "VÍA INTRAMUSCULAR, VÍA SUBCUTÁNEA": "INYECTABLE",
    "VÍA INTRAMUSCULAR, VÍA INTRAVENOSA, VÍA SUBCUTÁNEA": "INYECTABLE",
    "VÍA NASAL": "NASAL",
}
df_clean["vias_administracion"] = df_clean["vias_administracion"].map(grupos_via)

df_clean = df_clean.reset_index(drop=True)
print("Dataset limpio:", df_clean.shape)
print("Nulos totales:", df_clean.isna().sum().sum())


# 7 outliers
# los contamos con el metodo del rango intercuartilico
# no quitamos ninguno porque los valores altos que revisamos son reales
columnas_numericas = [
    "precio_pvp_iva",
    "palabras_seccion_4_4",
    "numero_tablas",
    "indicador_riesgo_severo",
    "num_excipientes",
    "dosis_numero",
]
for columna in columnas_numericas:
    q1 = df_clean[columna].quantile(0.25)
    q3 = df_clean[columna].quantile(0.75)
    iqr = q3 - q1
    limite_inferior = q1 - 1.5 * iqr
    limite_superior = q3 + 1.5 * iqr
    outliers = df_clean[(df_clean[columna] < limite_inferior) | (df_clean[columna] > limite_superior)]
    print(columna, "limite superior", limite_superior, "outliers", len(outliers))


# 8 graficas
# las guardamos en la carpeta reportes figuras
FIGURAS.mkdir(parents=True, exist_ok=True)

# histograma del precio
mediana_precio = df_clean["precio_pvp_iva"].median()
plt.figure(figsize=(8, 4))
plt.hist(df_clean["precio_pvp_iva"], bins=30, color="steelblue", edgecolor="white")
plt.axvline(mediana_precio, color="black", linestyle="--", label="Mediana: " + str(mediana_precio) + " €")
plt.title("Distribución del precio de venta al público con IVA")
plt.xlabel("Precio (€)")
plt.ylabel("Número de medicamentos")
plt.legend()
plt.savefig(FIGURAS / "01_distribucion_precio.png", dpi=150, bbox_inches="tight")
# cerramos la grafica para que no se queden abiertas en memoria
plt.close()

# el mismo histograma para las columnas de la ficha tecnica
columnas_ficha = ["palabras_seccion_4_4", "numero_tablas", "indicador_riesgo_severo", "num_excipientes"]
for columna in columnas_ficha:
    mediana = df_clean[columna].median()
    plt.figure(figsize=(8, 3))
    plt.hist(df_clean[columna], bins=30, color="steelblue", edgecolor="white")
    plt.axvline(mediana, color="black", linestyle="--", label="Mediana: " + str(mediana))
    plt.title("Distribución de " + columna)
    plt.xlabel(columna)
    plt.ylabel("Número de medicamentos")
    plt.legend()
    plt.savefig(FIGURAS / ("hist_" + columna + ".png"), dpi=150, bbox_inches="tight")
    plt.close()


# 9 guardamos el csv limpio
df_clean.to_csv(SALIDA, index=False, encoding="utf-8-sig")
print("CSV de HU-4 guardado en", SALIDA)
