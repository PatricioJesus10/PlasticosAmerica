"""Regenera el catálogo público del frontend a partir de la base de datos.

Uso:
    python scripts/generar_catalogo_frontend.py

Qué hace:
- Lee productos, medidas y categorías vigentes desde PostgreSQL.
- Reescribe `frontend/src/data/catalogo.json` y
  `frontend/src/data/catalogo-meta.json` con la fecha `generado` actual.
- Conserva el campo `generado` como punto de partida: el sitio público pide
  a `/api/catalogo/actualizaciones?desde=<generado>` solo lo editado después,
  de modo que los cambios del panel (imágenes, descripciones, precios, medidas,
  productos nuevos o desactivados) se ven sin recompilar el frontend.

Nota: el respaldo de precios originales no se toca. Si luego necesitas
restaurar precios, usa `scripts/restaurar_precios.py`.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.database import SessionLocal  # noqa: E402
from sqlalchemy.orm import joinedload
from app.models import Category, Product  # noqa: E402

FRONT_DATA = BASE_DIR / "frontend" / "src" / "data" / "catalogo.json"
META_DATA = BASE_DIR / "frontend" / "src" / "data" / "catalogo-meta.json"


def serializar_producto(product: Product) -> dict:
    return {
        "id": product.id,
        "categoriaSlug": product.category.slug if product.category else "",
        "categoriaNombre": product.category.nombre if product.category else "",
        "nombre": product.nombre,
        "descripcion": product.descripcion,
        "imagen": product.imagen_url,
        "etiqueta": product.etiqueta,
        "destacado": bool(product.destacado),
        "activo": bool(product.activo),
        "variantes": [
            {
                "id": v.id,
                "sku": v.sku,
                "medida": v.medida,
                "precio": v.precio or 0,
                "precioAnterior": v.precio_anterior,
                "unidad": v.unidad or "unidad",
                "stock": v.stock or 0,
            }
            for v in product.variantes
            if v.activo
        ],
        "origen": "matriz",
    }


def serializar_categoria(category: Category) -> dict:
    return {
        "id": category.id,
        "slug": category.slug,
        "nombre": category.nombre,
        "nombreCorto": category.nombre_corto,
        "grupo": category.grupo,
        "descripcion": category.descripcion,
        "imagen": category.imagen_url,
        "orden": category.orden or 0,
        "destacada": bool(category.destacada),
    }


def construir_meta(catalog: dict) -> dict:
    products = catalog["productos"]
    counts: dict[str, int] = {}
    for p in products:
        counts[p["categoriaSlug"]] = counts.get(p["categoriaSlug"], 0) + 1
    cats = [
        {**c, "totalProductos": counts.get(c["slug"], 0)}
        for c in catalog["categorias"]
    ]

    destacados = [p for p in products if p.get("destacado")][:8]
    if len(destacados) < 8:
        destacados += [p for p in products if p not in destacados][: 8 - len(destacados)]
    ofertas = [
        p for p in products if any(v.get("precioAnterior") for v in p["variantes"])
    ][:8]
    if len(ofertas) < 8:
        ofertas += [p for p in products if p not in ofertas][: 8 - len(ofertas)]
    nuevos = [p for p in products if p.get("etiqueta") == "Nuevo"][:8]
    if len(nuevos) < 8:
        nuevos += [p for p in products if p not in nuevos][: 8 - len(nuevos)]

    return {
        "generado": catalog["generado"],
        "moneda": catalog["moneda"],
        "totalProductos": len(products),
        "categorias": cats,
        "destacados": destacados,
        "ofertas": ofertas,
        "nuevos": nuevos,
    }


def main() -> None:
    anterior = json.loads(FRONT_DATA.read_text(encoding="utf-8"))
    orden_anterior = {p["id"]: i for i, p in enumerate(anterior.get("productos", []))}

    db = SessionLocal()
    try:
        categorias_db = (
            db.query(Category)
            .filter(Category.activa.is_(True))
            .order_by(Category.orden.asc(), Category.nombre.asc())
            .all()
        )
        productos_db = (
            db.query(Product)
            .options(joinedload(Product.category), joinedload(Product.variantes))
            .filter(Product.activo.is_(True))
            .all()
        )
        # Fecha de corte: todo lo que se edite después de este momento se pide
        # al servidor como actualización (no hace falta recompilar el frontend).
        generado = datetime.utcnow().isoformat(timespec="seconds")
    finally:
        db.close()

    productos_db.sort(
        key=lambda p: (orden_anterior.get(p.id, 10**9), p.nombre.casefold())
    )
    catalog = {
        "generado": generado,
        "moneda": anterior.get("moneda", "CLP"),
        "precios": anterior.get(
            "precios",
            "Precios a cotizar: los valores se informan al responder cada cotización.",
        ),
        "categorias": [serializar_categoria(c) for c in categorias_db],
        "productos": [serializar_producto(p) for p in productos_db],
    }

    FRONT_DATA.write_text(
        json.dumps(catalog, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    META_DATA.write_text(
        json.dumps(construir_meta(catalog), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    activos = sum(1 for p in catalog["productos"] if p["activo"])
    print(f"Catálogo regenerado: {len(catalog['productos'])} productos ({activos} activos), "
          f"{len(catalog['categorias'])} categorías, generado={generado}")
    print(f"  {FRONT_DATA}")
    print(f"  {META_DATA}")


if __name__ == "__main__":
    main()