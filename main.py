from fastapi import FastAPI, HTTPException
from pymongo import MongoClient
from dotenv import load_dotenv
import os

load_dotenv()

app = FastAPI(title="API Premios Nobel")

# Conexión a MongoDB
try:
    mongo_uri = os.getenv("MONGO_URI")
    db_name = os.getenv("DB_NAME", "Nobel_Prize")

    client = MongoClient(mongo_uri)
    db = client[db_name]
    collection = db["prize"]

    client.admin.command('ping')
    print(" Conexión a MongoDB exitosa")

except Exception as e:
    print(f"❌ Error de conexión: {e}")
    client = None
    collection = None

#  Endpoint para obtener TODOS los premios con laureados


@app.get("/premios")
def obtener_premios(limite: int = 100, skip: int = 0):
    if collection is None:
        raise HTTPException(
            status_code=500, detail="Base de datos no disponible")

    try:
        pipeline = [
            {"$unwind": "$prizes"},
            {"$skip": skip},
            {"$limit": limite},
            {"$project": {
                "_id": 0,
                "year": "$prizes.year",
                "category": "$prizes.category",
                "overallMotivation": "$prizes.overallMotivation",
                "laureates": "$prizes.laureates"
            }}
        ]

        premios = list(collection.aggregate(pipeline))

        if not premios:
            return {"mensaje": "No se encontraron premios"}

        return {"cantidad": len(premios), "premios": premios}

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error al obtener premios: {e}")

#  Endpoint para buscar por APELLIDO (surname)


@app.get("/premios/apellido/{apellido}")
def obtener_por_apellido(apellido: str):
    if collection is None:
        raise HTTPException(
            status_code=500, detail="Base de datos no disponible")

    try:
        pipeline = [
            {"$unwind": "$prizes"},
            {"$unwind": "$prizes.laureates"},
            {"$match": {
                "prizes.laureates.surname": {"$regex": apellido, "$options": "i"}
            }},
            {"$project": {
                "_id": 0,
                "year": "$prizes.year",
                "category": "$prizes.category",
                "laureado": {
                    "id": "$prizes.laureates.id",
                    "firstname": "$prizes.laureates.firstname",
                    "surname": "$prizes.laureates.surname",
                    "motivation": "$prizes.laureates.motivation",
                    "share": "$prizes.laureates.share"
                }
            }}
        ]

        resultados = list(collection.aggregate(pipeline))

        if not resultados:
            return {"mensaje": f"No se encontraron premios para el apellido '{apellido}'"}

        return {"apellido": apellido, "cantidad": len(resultados), "resultados": resultados}

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error al buscar por apellido: {e}")

# Endpoint para buscar por MOTIVACIÓN (contiene texto)


@app.get("/premios/motivacion/{texto}")
def obtener_por_motivacion(texto: str):
    if collection is None:
        raise HTTPException(
            status_code=500, detail="Base de datos no disponible")

    try:
        pipeline = [
            {"$unwind": "$prizes"},
            {"$unwind": "$prizes.laureates"},
            {"$match": {
                "$or": [
                    {"prizes.laureates.motivation": {
                        "$regex": texto, "$options": "i"}},
                    {"prizes.overallMotivation": {"$regex": texto, "$options": "i"}}
                ]
            }},
            {"$project": {
                "_id": 0,
                "year": "$prizes.year",
                "category": "$prizes.category",
                "overallMotivation": "$prizes.overallMotivation",
                "laureado": {
                    "firstname": "$prizes.laureates.firstname",
                    "surname": "$prizes.laureates.surname",
                    "motivation": "$prizes.laureates.motivation",
                    "share": "$prizes.laureates.share"
                }
            }}
        ]

        resultados = list(collection.aggregate(pipeline))

        if not resultados:
            return {"mensaje": f"No se encontraron premios con la motivación que contenga '{texto}'"}

        return {"texto_buscado": texto, "cantidad": len(resultados), "resultados": resultados}

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error al buscar por motivación: {e}")

#  Endpoint para obtener premios por AÑO y CATEGORÍA


@app.get("/premios/{anio}/{categoria}")
def obtener_por_anio_categoria(anio: str, categoria: str):
    if collection is None:
        raise HTTPException(
            status_code=500, detail="Base de datos no disponible")

    try:
        pipeline = [
            {"$unwind": "$prizes"},
            {"$match": {
                "prizes.year": anio,
                "prizes.category": {"$regex": f"^{categoria}$", "$options": "i"}
            }},
            {"$project": {
                "_id": 0,
                "year": "$prizes.year",
                "category": "$prizes.category",
                "overallMotivation": "$prizes.overallMotivation",
                "laureates": "$prizes.laureates"
            }}
        ]

        premios = list(collection.aggregate(pipeline))

        if not premios:
            return {"mensaje": f"No se encontraron premios para el año {anio} en la categoría {categoria}"}

        return {
            "anio": anio,
            "categoria": categoria,
            "premios": premios
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al buscar: {e}")

#  Endpoint para obtener categorías disponibles


@app.get("/categorias")
def obtener_categorias():
    if collection is None:
        raise HTTPException(
            status_code=500, detail="Base de datos no disponible")

    try:
        pipeline = [
            {"$unwind": "$prizes"},
            {"$group": {"_id": "$prizes.category"}},
            {"$sort": {"_id": 1}}
        ]

        categorias = list(collection.aggregate(pipeline))

        return {"categorias": [cat["_id"] for cat in categorias if cat["_id"]]}

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error al obtener categorías: {e}")


@app.get("/estadisticas")
def estadisticas_ganadores():
    """
    Obtener estadísticas generales de los ganadores
    """
    if collection is None:
        raise HTTPException(
            status_code=500, detail="Base de datos no disponible")

    try:
        pipeline = [
            {"$unwind": "$prizes"},
            {"$unwind": "$prizes.laureates"},
            {"$group": {
                "_id": None,
                "total_ganadores": {"$sum": 1},
                "paises_unicos": {"$addToSet": "$prizes.laureates.bornCountry"},
                "categorias_unicas": {"$addToSet": "$prizes.category"},
                "rango_anios": {
                    "$push": {"$toInt": "$prizes.year"}
                }
            }},
            {"$project": {
                "_id": 0,
                "total_ganadores": 1,
                "total_paises": {"$size": "$paises_unicos"},
                "categorias": "$categorias_unicas",
                "año_mas_antiguo": {"$min": "$rango_anios"},
                "año_mas_reciente": {"$max": "$rango_anios"}
            }}
        ]

        stats = list(collection.aggregate(pipeline))

        return {"estadisticas": stats[0] if stats else {}}

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error al obtener estadísticas: {e}")


@app.get("/")
def root():
    return {
        "mensaje": "API de Premios Nobel - Base de datos Nobel_Prize",
        "endpoints_disponibles": {
            "todos_los_premios": "/premios - Obtener todos los premios",
            "buscar_por_apellido": "/premios/apellido/{apellido} - Buscar por apellido del laureado",
            "buscar_por_motivacion": "/premios/motivacion/{texto} - Buscar por texto en motivación",
            "buscar_por_año_categoria": "/premios/{año}/{categoria} - Buscar por año y categoría",
            "categorias": "/categorias - Lista de categorías disponibles",
            "estadisticas": "/estadisticas - Obtener estadísticas generales de los ganadores",
            "por_año": "/premios/{año} - Buscar por año (ya existente)",
            "por_categoria": "/premios/categoria/{categoria} - Buscar por categoría (ya existente)"
        }
    }
