from __future__ import annotations

import os
import shutil
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import UploadFile, File

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Category, Product, ProductVariant, RoleEnum, User
from app.schemas import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    MensajeResponse,
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
    VariantCreate,
    VariantResponse,
    VariantUpdate,
)
from app.security import require_roles

router = APIRouter(prefix="/api/productos", tags=["Catálogo"])

StaffDep = require_roles(RoleEnum.ADMIN, RoleEnum.VENDEDOR, RoleEnum.FUNDADOR)

UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------
# Serialización
# --------------------------------------------------------------------------
def serializar_producto(product: Product, solo_activas: bool = True) -> ProductResponse:
    variantes = [v for v in product.variantes if v.activo or not solo_activas]
    precios = [v.precio for v in variantes] or [product.precio_base or 0]
    return ProductResponse(
        id=product.id,
        sku=product.sku,
        nombre=product.nombre,
        descripcion=product.descripcion,
        imagen_url=product.imagen_url,
        unidad=product.unidad or "unidad",
        etiqueta=product.etiqueta,
        destacado=bool(product.destacado),
        category_id=product.category_id,
        precio_base=min(precios),
        stock=sum(v.stock for v in variantes),
        activo=bool(product.activo),
        categoria_slug=product.category.slug if product.category else None,
        categoria_nombre=product.category.nombre if product.category else None,
        variantes=[VariantResponse.model_validate(v) for v in variantes],
        created_at=product.created_at,
    )


_CARACTERES_ACENTUADOS = "áéíóúüñÁÉÍÓÚÜÑ"
_CARACTERES_PLANOS = "aeiouunAEIOUUN"


def _normalizar_busqueda(texto: str) -> str:
    """Quita tildes y diéresis para buscar sin preocuparse por los acentos."""
    descompuesto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def _columna_sin_acentos(columna):
    # `translate()` no existe en SQLite; una cadena de `replace()` funciona
    # igual en SQLite y PostgreSQL y mantiene la búsqueda sin distinguir tildes.
    expresion = columna
    for con_acento, sin_acento in zip(_CARACTERES_ACENTUADOS, _CARACTERES_PLANOS):
        expresion = func.replace(expresion, con_acento, sin_acento)
    return expresion


def _query_productos(db: Session):
    return db.query(Product).options(
        joinedload(Product.category), joinedload(Product.variantes)
    )


def _recalcular_resumen_producto(db: Session, product_id: str) -> None:
    """Mantiene sincronizados precio_base y stock del producto con sus variantes activas."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        return
    variantes = (
        db.query(ProductVariant)
        .filter(ProductVariant.product_id == product_id, ProductVariant.activo.is_(True))
        .all()
    )
    product.precio_base = min((v.precio for v in variantes), default=0)
    product.stock = sum(v.stock for v in variantes)
    # Fuerza la marca de actualización aunque solo haya cambiado una medida:
    # así el catálogo público recibe el cambio en la próxima visita.
    product.updated_at = datetime.utcnow()


def listar_productos_admin(
    db: Session,
    *,
    q: Optional[str] = None,
    categoria: Optional[str] = None,
    estado: str = "todos",
    orden: str = "nombre",
    limit: int = 100,
    offset: int = 0,
) -> tuple[int, list[Product]]:
    """Listado del panel: incluye productos activos e inactivos y busca en todas las medidas."""
    query = _query_productos(db)

    if estado == "activos":
        query = query.filter(Product.activo.is_(True))
    elif estado == "inactivos":
        query = query.filter(Product.activo.is_(False))

    categoria_unida = False
    if categoria:
        query = query.join(Category, Product.category_id == Category.id).filter(Category.slug == categoria)
        categoria_unida = True

    if q:
        texto = f"%{_normalizar_busqueda(q.strip())}%"
        if not categoria_unida:
            query = query.outerjoin(Category, Product.category_id == Category.id)
        query = (
            query.outerjoin(ProductVariant, ProductVariant.product_id == Product.id)
            .filter(
                or_(
                    _columna_sin_acentos(Product.nombre).ilike(texto),
                    Product.sku.ilike(texto),
                    _columna_sin_acentos(Product.descripcion).ilike(texto),
                    _columna_sin_acentos(Product.etiqueta).ilike(texto),
                    _columna_sin_acentos(Category.nombre).ilike(texto),
                    ProductVariant.sku.ilike(texto),
                    _columna_sin_acentos(ProductVariant.medida).ilike(texto),
                )
            )
            .distinct()
        )

    total = query.count()

    if orden == "recientes":
        query = query.order_by(Product.created_at.desc(), Product.nombre.asc())
    elif orden == "sku":
        query = query.order_by(Product.sku.asc())
    else:
        query = query.order_by(Product.nombre.asc(), Product.sku.asc())

    productos = query.offset(offset).limit(limit).all()
    return total, productos


# --------------------------------------------------------------------------
# Endpoints públicos
# --------------------------------------------------------------------------
@router.get("/categorias", response_model=list[CategoryResponse])
def listar_categorias(db: Session = Depends(get_db)):
    conteos = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.activo.is_(True))
        .group_by(Product.category_id)
        .all()
    )
    categorias = (
        db.query(Category)
        .filter(Category.activa.is_(True))
        .order_by(Category.orden.asc(), Category.nombre.asc())
        .all()
    )
    return [
        CategoryResponse(
            id=c.id,
            nombre=c.nombre,
            slug=c.slug,
            nombre_corto=c.nombre_corto,
            grupo=c.grupo,
            descripcion=c.descripcion,
            imagen_url=c.imagen_url,
            orden=c.orden or 0,
            destacada=bool(c.destacada),
            total_productos=conteos.get(c.id, 0),
        )
        for c in categorias
    ]


@router.get("", response_model=ProductListResponse)
def listar_productos(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="Búsqueda por nombre, SKU, medida o categoría"),
    categoria: Optional[str] = Query(None, description="Slug de la categoría"),
    destacados: bool = False,
    ofertas: bool = False,
    limit: int = Query(60, ge=1, le=300),
    offset: int = Query(0, ge=0),
    orden: str = Query("relevancia", pattern="^(relevancia|precio_asc|precio_desc|nombre|nuevos)$"),
):
    query = _query_productos(db).filter(Product.activo.is_(True))

    categoria_unida = False
    if categoria:
        query = query.join(Category, Product.category_id == Category.id).filter(Category.slug == categoria)
        categoria_unida = True
    if destacados:
        query = query.filter(Product.destacado.is_(True))
    if ofertas:
        query = query.join(Product.variantes).filter(ProductVariant.precio_anterior.isnot(None)).distinct()

    if q:
        texto = f"%{_normalizar_busqueda(q.strip())}%"
        if not categoria_unida:
            query = query.outerjoin(Category, Product.category_id == Category.id)
        query = (
            query.outerjoin(ProductVariant, ProductVariant.product_id == Product.id)
            .filter(
                or_(
                    _columna_sin_acentos(Product.nombre).ilike(texto),
                    Product.sku.ilike(texto),
                    _columna_sin_acentos(Product.descripcion).ilike(texto),
                    _columna_sin_acentos(Product.etiqueta).ilike(texto),
                    _columna_sin_acentos(Category.nombre).ilike(texto),
                    ProductVariant.sku.ilike(texto),
                    _columna_sin_acentos(ProductVariant.medida).ilike(texto),
                )
            )
            .distinct()
        )

    total = query.count()

    if orden == "precio_asc":
        query = query.order_by(Product.precio_base.asc())
    elif orden == "precio_desc":
        query = query.order_by(Product.precio_base.desc())
    elif orden == "nombre":
        query = query.order_by(Product.nombre.asc())
    elif orden == "nuevos":
        query = query.order_by(Product.created_at.desc())
    else:
        query = query.order_by(Product.destacado.desc(), Product.nombre.asc())

    productos = query.offset(offset).limit(limit).all()
    return ProductListResponse(total=total, items=[serializar_producto(p) for p in productos])


@router.get("/{product_id}", response_model=ProductResponse)
def obtener_producto(product_id: str, db: Session = Depends(get_db)):
    product = _query_productos(db).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado.")
    return serializar_producto(product)


@router.get("/slug/{slug}", response_model=ProductResponse)
def obtener_producto_por_slug(slug: str, db: Session = Depends(get_db)):
    """Permite resolver un producto por su SKU principal."""
    product = _query_productos(db).filter(Product.sku == slug).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado.")
    return serializar_producto(product)


# --------------------------------------------------------------------------
# Administración de productos
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# Subida de imagenes (panel de trabajadores)
# --------------------------------------------------------------------------
@router.post("/upload-imagen", status_code=201)
def subir_imagen(
    archivo: UploadFile = File(...),
    _: User = Depends(StaffDep),
):
    if not archivo.content_type or not archivo.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="El archivo debe ser una imagen (JPG, PNG, WebP).")
    ext = Path(archivo.filename or "imagen").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        ext = ".jpg"
    nombre = f"{uuid.uuid4().hex}{ext}"
    destino = UPLOADS_DIR / nombre
    try:
        with destino.open("wb") as buffer:
            shutil.copyfileobj(archivo.file, buffer)
    finally:
        archivo.file.close()
    return {"url": f"/static/{nombre}"}


@router.post("", response_model=ProductResponse, status_code=201)
def crear_producto(
    data: ProductCreate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    if db.query(Product).filter(Product.sku == data.sku).first():
        raise HTTPException(status_code=409, detail="Ya existe un producto con ese SKU.")
    if data.category_id and not db.query(Category).filter(Category.id == data.category_id).first():
        raise HTTPException(status_code=404, detail="Categoría no encontrada.")

    variantes = data.variantes or []
    precios = [v.precio for v in variantes] or [0]

    product = Product(
        id=str(uuid.uuid4()),
        sku=data.sku,
        nombre=data.nombre,
        descripcion=data.descripcion,
        imagen_url=data.imagen_url,
        unidad=data.unidad,
        etiqueta=data.etiqueta,
        destacado=data.destacado,
        category_id=data.category_id,
        precio_base=min(precios),
        stock=sum(v.stock for v in variantes),
        activo=True,
    )
    db.add(product)
    for v in variantes:
        db.add(
            ProductVariant(
                id=str(uuid.uuid4()),
                product_id=product.id,
                sku=v.sku,
                medida=v.medida,
                precio=v.precio,
                precio_anterior=v.precio_anterior,
                unidad=v.unidad,
                stock=v.stock,
            )
        )
    db.commit()
    db.refresh(product)
    return serializar_producto(product)


@router.put("/{product_id}", response_model=ProductResponse)
def actualizar_producto(
    product_id: str,
    data: ProductUpdate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado.")

    cambios = data.model_dump(exclude_unset=True)

    if cambios.get("sku") and cambios["sku"] != product.sku:
        if db.query(Product).filter(Product.sku == cambios["sku"], Product.id != product.id).first():
            raise HTTPException(status_code=409, detail="Ya existe un producto con ese SKU.")
        product.sku = cambios["sku"]

    if "category_id" in cambios:
        categoria_id = cambios["category_id"] or None
        if categoria_id and not db.query(Category).filter(Category.id == categoria_id).first():
            raise HTTPException(status_code=404, detail="Categoría no encontrada.")
        cambios["category_id"] = categoria_id

    for campo in ["nombre", "unidad", "destacado", "activo"]:
        if cambios.get(campo) is not None:
            setattr(product, campo, cambios[campo])

    # Campos opcionales: permitir explícitamente vaciarlos (None).
    for campo in ["descripcion", "imagen_url", "etiqueta", "category_id"]:
        if campo in cambios:
            setattr(product, campo, cambios[campo])

    product.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(product)
    return serializar_producto(product)


@router.delete("/{product_id}", response_model=MensajeResponse)
def eliminar_producto(
    product_id: str,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado.")
    product.activo = False
    product.updated_at = datetime.utcnow()
    db.commit()
    return MensajeResponse(mensaje="Producto desactivado del catálogo.")


# --------------------------------------------------------------------------
# Variantes / medidas
# --------------------------------------------------------------------------
@router.post("/{product_id}/variantes", response_model=VariantResponse, status_code=201)
def crear_variante(
    product_id: str,
    data: VariantCreate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado.")
    if db.query(ProductVariant).filter(ProductVariant.sku == data.sku).first():
        raise HTTPException(status_code=409, detail="Ya existe una medida con ese SKU.")

    variante = ProductVariant(
        id=str(uuid.uuid4()),
        product_id=product.id,
        sku=data.sku,
        medida=data.medida,
        precio=data.precio,
        precio_anterior=data.precio_anterior,
        unidad=data.unidad,
        stock=data.stock,
    )
    db.add(variante)
    db.flush()
    _recalcular_resumen_producto(db, product.id)
    db.commit()
    db.refresh(variante)
    return variante


@router.put("/variantes/{variant_id}", response_model=VariantResponse)
def actualizar_variante(
    variant_id: str,
    data: VariantUpdate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    variante = db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
    if not variante:
        raise HTTPException(status_code=404, detail="Medida no encontrada.")
    cambios = data.model_dump(exclude_unset=True)
    if cambios.get("sku") and cambios["sku"] != variante.sku:
        if db.query(ProductVariant).filter(ProductVariant.sku == cambios["sku"], ProductVariant.id != variante.id).first():
            raise HTTPException(status_code=409, detail="Ya existe una medida con ese SKU.")
        variante.sku = cambios["sku"]

    for campo in ["medida", "precio", "unidad", "stock", "activo"]:
        if cambios.get(campo) is not None:
            setattr(variante, campo, cambios[campo])
    if "precio_anterior" in cambios:
        # None explícito limpia el precio anterior (por ejemplo, al quitar una oferta).
        variante.precio_anterior = cambios["precio_anterior"]

    _recalcular_resumen_producto(db, variante.product_id)
    db.commit()
    db.refresh(variante)
    return variante


@router.delete("/variantes/{variant_id}", response_model=MensajeResponse)
def eliminar_variante(
    variant_id: str,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    variante = db.query(ProductVariant).filter(ProductVariant.id == variant_id).first()
    if not variante:
        raise HTTPException(status_code=404, detail="Medida no encontrada.")
    product_id = variante.product_id
    db.delete(variante)
    db.flush()
    _recalcular_resumen_producto(db, product_id)
    db.commit()
    return MensajeResponse(mensaje="Medida eliminada.")


# --------------------------------------------------------------------------
# Administración de categorías
# --------------------------------------------------------------------------
@router.post("/categorias", response_model=CategoryResponse, status_code=201)
def crear_categoria(
    data: CategoryCreate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    if db.query(Category).filter(Category.slug == data.slug).first():
        raise HTTPException(status_code=409, detail="Ya existe una categoría con ese slug.")
    cat = Category(id=str(uuid.uuid4()), **data.model_dump())
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryResponse(id=cat.id, **data.model_dump(), total_productos=0)


@router.put("/categorias/{category_id}", response_model=CategoryResponse)
def actualizar_categoria(
    category_id: str,
    data: CategoryUpdate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Categoría no encontrada.")
    for campo, valor in data.model_dump(exclude_unset=True).items():
        setattr(cat, campo, valor)
    db.commit()
    db.refresh(cat)
    total = db.query(Product).filter(Product.category_id == cat.id, Product.activo.is_(True)).count()
    return CategoryResponse(
        id=cat.id,
        nombre=cat.nombre,
        slug=cat.slug,
        nombre_corto=cat.nombre_corto,
        grupo=cat.grupo,
        descripcion=cat.descripcion,
        imagen_url=cat.imagen_url,
        orden=cat.orden or 0,
        destacada=bool(cat.destacada),
        total_productos=total,
    )
