from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Category, Product

router = APIRouter(prefix="/api/catalogo", tags=["Catálogo"])


def _serializar_categoria(category: Category) -> dict:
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


def _serializar_producto(product: Product) -> dict:
    variantes = [
        {
            "id": variante.id,
            "sku": variante.sku,
            "medida": variante.medida,
            "precio": variante.precio or 0,
            "precioAnterior": variante.precio_anterior,
            "unidad": variante.unidad or "unidad",
            "stock": variante.stock or 0,
        }
        for variante in product.variantes
        if variante.activo
    ]
    return {
        "id": product.id,
        "sku": product.sku,
        "categoriaSlug": product.category.slug if product.category else "",
        "categoriaNombre": product.category.nombre if product.category else "",
        "nombre": product.nombre,
        "descripcion": product.descripcion,
        "imagen": product.imagen_url,
        "etiqueta": product.etiqueta,
        "destacado": bool(product.destacado),
        "activo": bool(product.activo),
        "variantes": variantes,
        "origen": "matriz",
    }


@router.get("/actualizaciones")
def actualizaciones_catalogo(
    desde: Optional[str] = Query(
        None,
        description="Fecha ISO del catálogo que ya tiene el navegador. Sin ella se devuelve todo.",
    ),
    db: Session = Depends(get_db),
):
    """Productos y categorías modificados después de la fecha indicada.

    El sitio público parte con el catálogo incluido en la compilación y luego
    aplica estos cambios, de modo que las ediciones del panel (imágenes,
    descripciones, precios, medidas, productos nuevos o desactivados) se vean
    sin tener que volver a compilar el frontend.
    """
    desde_dt: Optional[datetime] = None
    if desde:
        try:
            desde_dt = datetime.fromisoformat(desde.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            desde_dt = None

    consulta = (
        db.query(Product)
        .options(joinedload(Product.category), joinedload(Product.variantes))
        .order_by(Product.nombre.asc())
    )
    if desde_dt is not None:
        consulta = consulta.filter(Product.updated_at > desde_dt)
    productos = consulta.all()

    categorias = (
        db.query(Category)
        .filter(Category.activa.is_(True))
        .order_by(Category.orden.asc(), Category.nombre.asc())
        .all()
    )

    return {
        "ahora": datetime.utcnow().isoformat(timespec="seconds"),
        "categorias": [_serializar_categoria(c) for c in categorias],
        "productos": [_serializar_producto(p) for p in productos],
    }
