# HU6 cargar los datos en MySQL y crear la vista con los KPIs
# es lo mismo que el cuaderno h6.ipynb pero en un script para poder llamarlo desde el archivo maestro
# lee el csv de la HU5 y lo mete en la base de datos biodatapharma

# la contraseña ya no se pide con input porque cuando se ejecuta solo no hay nadie para escribirla
# la leemos de una variable de entorno que se llama MYSQL_PASSWORD
# en windows se crea una sola vez con este comando en la terminal
# setx MYSQL_PASSWORD vuestra_clave
# y despues hay que abrir una terminal nueva

import os
from datetime import date
from pathlib import Path

import mysql.connector
import pandas as pd

# sacamos la ruta a partir de la carpeta del proyecto
# asi da igual desde donde se lance el script
RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "data" / "HU5_medicamentos_diabetes_clusters.csv"


# 1 cargamos el csv de la HU5
df = pd.read_csv(ENTRADA, encoding="utf-8-sig")
print("Datos de HU-5:", df.shape)

# añadimos al final la fecha de hoy para saber de que dia es cada carga
# el profesor quiere ver en Power BI cuantos registros se cargan cada dia
hoy = date.today()
df["fecha_carga"] = hoy


# 2 conectamos con MySQL
# la contraseña la sacamos de la variable de entorno
usuario = "root"
clave = os.environ["MYSQL_PASSWORD"]

conexion = mysql.connector.connect(
    host="localhost",
    user=usuario,
    password=clave,
    database="biodatapharma",
)
cursor = conexion.cursor()
print("Conectado:", conexion.is_connected())


# 3 creamos la tabla si todavia no existe
# ya no la borramos porque cada carga se añade a las anteriores
# la clave es el codigo nacional junto con la fecha
# asi el mismo medicamento puede estar una vez por cada dia que se carga
create_sql = """
CREATE TABLE IF NOT EXISTS medicamentos_diabetes (
    nregistro INT,
    nombre VARCHAR(150),
    pactivos VARCHAR(64),
    labtitular VARCHAR(64),
    labcomercializador VARCHAR(64),
    cn INT,
    dosis VARCHAR(64),
    forma_farmaceutica_simplificada VARCHAR(64),
    estado_aut DATETIME,
    comercializado INT,
    generico INT,
    afecta_conduccion INT,
    biosimilar INT,
    num_registros_atc INT,
    num_principios_activos INT,
    num_excipientes INT,
    vias_administracion VARCHAR(64),
    palabras_seccion_4_4 INT,
    numero_tablas INT,
    indicador_riesgo_severo INT,
    estado VARCHAR(64),
    precio_pvp_iva DOUBLE,
    tratamiento_larga_duracion INT,
    tiene_revision INT,
    tiene_foto_materiales INT,
    dosis_por_ml INT,
    dosis_numero_2 DOUBLE,
    dosis_numero DOUBLE,
    cluster INT,
    perfil VARCHAR(64),
    fecha_carga DATE,
    PRIMARY KEY (cn, fecha_carga)
)
"""
cursor.execute(create_sql)
print("Tabla preparada")

# si ya se ha cargado hoy borramos solo las filas de hoy
# asi si se ejecuta dos veces el mismo dia la segunda sustituye a la primera y no da error
cursor.execute("DELETE FROM medicamentos_diabetes WHERE fecha_carga = %s", (hoy,))
print("Filas de hoy borradas antes de cargar:", cursor.rowcount)


# 4 metemos las filas
# ponemos un hueco %s por cada columna y el conector los rellena con los valores
huecos = ", ".join(["%s"] * len(df.columns))
insert_sql = f"INSERT INTO medicamentos_diabetes VALUES ({huecos})"

# pasamos la tabla a una lista de filas con numeros normales de python
filas = df.astype(object).values.tolist()
cursor.executemany(insert_sql, filas)

# sin el commit los datos no se guardan de verdad
conexion.commit()
print("Filas insertadas:", cursor.rowcount)


# 5 vista con los 5 KPIs
# el enunciado usa el precio de referencia en los KPIs 4 y 5
# pero lo quitamos en la HU4 porque era igual que el precio de venta y las formulas darian 0
# por eso los cambiamos por la diferencia con el mas barato del grupo
# y por cuanto se aleja cada precio de la media de su grupo
# KPI 1 suma de principios activos y excipientes
# KPI 2 palabras de la seccion 4.4 entre el numero de tablas
# KPI 3 puesto por precio dentro de su forma farmaceutica, el 1 es el mas caro
# KPI 4 precio menos el precio del mas barato de su grupo
# KPI 5 porcentaje que se aleja el precio de la media de su grupo
# como ahora hay varias cargas los grupos se hacen por fecha y forma farmaceutica
# asi no se mezclan medicamentos de dias distintos y en Power BI se puede filtrar por fecha
vista_sql = """
CREATE OR REPLACE VIEW kpis_medicamentos AS
SELECT
    fecha_carga,
    nregistro,
    nombre,
    forma_farmaceutica_simplificada,
    precio_pvp_iva,
    num_principios_activos,
    num_excipientes,
    num_principios_activos + num_excipientes AS total_componentes,
    palabras_seccion_4_4,
    numero_tablas,
    palabras_seccion_4_4 / numero_tablas AS densidad_ficha_tecnica,
    ROW_NUMBER() OVER (
        PARTITION BY fecha_carga, forma_farmaceutica_simplificada
        ORDER BY precio_pvp_iva DESC
    ) AS ranking_precio_grupo,
    ROUND(precio_pvp_iva - MIN(precio_pvp_iva) OVER (PARTITION BY fecha_carga, forma_farmaceutica_simplificada), 2) AS diferencia_precio_minimo_grupo,
    ROUND(
        (precio_pvp_iva - AVG(precio_pvp_iva) OVER (PARTITION BY fecha_carga, forma_farmaceutica_simplificada))
        / AVG(precio_pvp_iva) OVER (PARTITION BY fecha_carga, forma_farmaceutica_simplificada) * 100,
        2
    ) AS desviacion_precio_grupo
FROM medicamentos_diabetes
"""
cursor.execute(vista_sql)
print("Vista creada")


# 6 comprobamos cuantas filas hay de cada carga
# es la misma consulta que usaremos para el grafico de Power BI
cursor.execute("SELECT fecha_carga, COUNT(*) FROM medicamentos_diabetes GROUP BY fecha_carga ORDER BY fecha_carga")
for fila in cursor.fetchall():
    print("Carga del", fila[0], "con", fila[1], "registros")

cursor.close()
conexion.close()
print("Conexion cerrada")
