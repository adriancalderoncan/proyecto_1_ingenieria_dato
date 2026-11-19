# HU5 agrupar los medicamentos con K Means
# es lo mismo que el cuaderno h5.ipynb pero en un script para poder llamarlo desde el archivo maestro
# lee el csv limpio de la HU4 y guarda otro csv con el grupo de cada medicamento

from pathlib import Path

import matplotlib
# asi las graficas se guardan sin abrir ninguna ventana
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

# sacamos las rutas a partir de la carpeta del proyecto
# asi da igual desde donde se lance el script
RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "data" / "HU4_medicamentos_diabetes_limpio.csv"
SALIDA = RAIZ / "data" / "HU5_medicamentos_diabetes_clusters.csv"
FIGURAS = RAIZ / "reportes" / "figuras"
FIGURAS.mkdir(parents=True, exist_ok=True)


# 1 cargamos los datos
# nregistro y cn los leemos como texto porque son codigos
df = pd.read_csv(ENTRADA, dtype={"nregistro": str, "cn": str})

# al leer el csv la fecha llega como texto y la volvemos a pasar a fecha
df["estado_aut"] = pd.to_datetime(df["estado_aut"])

print("Datos de HU-4:", df.shape)
print("Nulos:", df.isna().sum().sum())


# 2 preparamos las columnas numericas
# los años que han pasado desde la autorizacion
df["antiguedad_anios"] = 2026 - df["estado_aut"].dt.year

# un 1 si es inyectable y un 0 si no
df["es_inyectable"] = 0
df.loc[df["forma_farmaceutica_simplificada"] == "INYECTABLE", "es_inyectable"] = 1

columnas_modelo = [
    "precio_pvp_iva",
    "palabras_seccion_4_4",
    "numero_tablas",
    "indicador_riesgo_severo",
    "num_excipientes",
    "dosis_numero",
    "num_principios_activos",
    "antiguedad_anios",
    "generico",
    "comercializado",
    "afecta_conduccion",
    "tratamiento_larga_duracion",
    "es_inyectable",
]
X = df[columnas_modelo]
print("Tabla del modelo:", X.shape, "nulos", X.isna().sum().sum())


# 3 escalamos los datos
# asi todas las columnas pesan lo mismo al calcular distancias
escalador = StandardScaler()
X_escalado = escalador.fit_transform(X)


# 4 elegimos el numero de grupos
# probamos de 2 a 10 grupos y miramos la inercia y el silhouette
valores_k = [2, 3, 4, 5, 6, 7, 8, 9, 10]
inercias = []
silhouettes = []
for k in valores_k:
    modelo_prueba = KMeans(n_clusters=k, random_state=42, n_init=50)
    grupos = modelo_prueba.fit_predict(X_escalado)
    inercia = modelo_prueba.inertia_
    silhouette = silhouette_score(X_escalado, grupos)
    inercias.append(inercia)
    silhouettes.append(silhouette)
    print("K =", k, "inercia", round(inercia), "silhouette", round(silhouette, 3))

# grafica del codo
plt.figure(figsize=(8, 4))
plt.plot(valores_k, inercias, marker="o", color="steelblue")
plt.axvline(6, color="black", linestyle="--", label="K elegido: 6")
plt.title("Método del codo")
plt.xlabel("Número de grupos (K)")
plt.ylabel("Inercia")
plt.legend()
plt.savefig(FIGURAS / "h5_codo.png", dpi=150, bbox_inches="tight")
plt.close()

# grafica del silhouette
plt.figure(figsize=(8, 4))
plt.plot(valores_k, silhouettes, marker="o", color="steelblue")
plt.axvline(6, color="black", linestyle="--", label="K elegido: 6")
plt.title("Silhouette según el número de grupos")
plt.xlabel("Número de grupos (K)")
plt.ylabel("Silhouette")
plt.legend()
plt.savefig(FIGURAS / "h5_silhouette.png", dpi=150, bbox_inches="tight")
plt.close()


# 5 modelo final con 6 grupos
modelo = KMeans(n_clusters=6, random_state=42, n_init=50)
df["cluster"] = modelo.fit_predict(X_escalado)
print("Silhouette final:", round(silhouette_score(X_escalado, df["cluster"]), 3))


# 6 miramos como es cada grupo
# lo sacamos por pantalla para que quede en el log
for numero in range(6):
    filas_grupo = df[df["cluster"] == numero]
    print("Grupo", numero, "medicamentos", len(filas_grupo),
          "mediana del precio", filas_grupo["precio_pvp_iva"].median())
    print(filas_grupo["pactivos"].value_counts().head(5))


# 7 nombre de cada grupo
# en el cuaderno pusimos los nombres segun el numero de cada grupo
# pero si la API trae medicamentos nuevos los grupos pueden salir con otro numero
# y entonces los nombres se cambiarian de sitio
# por eso aqui reconocemos cada grupo por lo que le hace diferente
# calculamos la media de cada columna en cada grupo
medias = df.groupby("cluster")[columnas_modelo].mean()

# cada regla dice la columna en la que mas destaca un grupo y el nombre que le damos
# el orden importa porque cada grupo que ya tiene nombre se quita de la tabla
reglas = [
    ["es_inyectable", "Inyectables no genéricos"],
    ["num_principios_activos", "Combinaciones de dos principios activos"],
    ["dosis_numero", "Metformina barata de dosis alta"],
    ["numero_tablas", "Anticoagulantes con ficha compleja"],
    ["tratamiento_larga_duracion", "Baratos de larga duración"],
]
nombres_grupos = {}
for regla in reglas:
    columna = regla[0]
    nombre = regla[1]
    # idxmax nos da el grupo que tiene la media mas alta en esa columna
    grupo = int(medias[columna].idxmax())
    nombres_grupos[grupo] = nombre
    # lo quitamos para que no se pueda elegir otra vez
    medias = medias.drop(index=grupo)

# el grupo que queda es el de los comprimidos normales
nombres_grupos[int(medias.index[0])] = "Comprimidos genéricos de uso general"
print("Nombres asignados:", nombres_grupos)

df["perfil"] = df["cluster"].map(nombres_grupos)
print(df["perfil"].value_counts())

# grafica con cuantos medicamentos hay en cada grupo
conteo_perfiles = df["perfil"].value_counts().sort_values()
plt.figure(figsize=(9, 4))
barras = plt.barh(conteo_perfiles.index, conteo_perfiles.values, color="steelblue")
plt.bar_label(barras)
plt.title("Medicamentos en cada perfil")
plt.xlabel("Número de medicamentos")
plt.savefig(FIGURAS / "h5_tamano_perfiles.png", dpi=150, bbox_inches="tight")
plt.close()


# 8 dibujo de los grupos con PCA
# resumimos las 13 columnas en 2 para poder dibujarlas
pca = PCA(n_components=2)
puntos = pca.fit_transform(X_escalado)
df["pca_1"] = puntos[:, 0]
df["pca_2"] = puntos[:, 1]
informacion = pca.explained_variance_ratio_.sum() * 100
print("Informacion que conserva el dibujo:", round(informacion, 1), "%")

colores = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
marcadores = ["o", "s", "^", "D", "v", "P"]
plt.figure(figsize=(10, 6))
for numero in range(6):
    filas_grupo = df[df["cluster"] == numero]
    plt.scatter(
        filas_grupo["pca_1"],
        filas_grupo["pca_2"],
        color=colores[numero],
        marker=marcadores[numero],
        alpha=0.6,
        label=nombres_grupos[numero],
    )
plt.title("Perfiles de medicamentos resumidos en 2 dimensiones con PCA")
plt.xlabel("pca_1")
plt.ylabel("pca_2")
plt.legend(loc="center left", bbox_to_anchor=(1, 0.5))
plt.savefig(FIGURAS / "h5_pca.png", dpi=150, bbox_inches="tight")
plt.close()


# 9 guardamos el csv
# quitamos las columnas que solo usamos dentro de este script
df_salida = df.drop(columns=["antiguedad_anios", "es_inyectable", "pca_1", "pca_2"])
df_salida.to_csv(SALIDA, index=False, encoding="utf-8-sig")
print("CSV de HU-5 guardado en", SALIDA, df_salida.shape)
