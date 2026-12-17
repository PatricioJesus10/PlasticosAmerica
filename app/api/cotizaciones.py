from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.emailer import correo_valido
from app.models import (
    AuditLog,
    Cotizacion,
    CotizacionItem,
    Product,
    ProductVariant,
    RoleEnum,
    StatusCotizacionEnum,
    User,
)
from app.rut_validador import normalizar_rut, validar_rut_chileno
from app.schemas import (
    CotizacionCreate,
    CotizacionListResponse,
    CotizacionPendienteResponse,
    CotizacionResponse,
    CotizacionStatusUpdate,
    MensajeCodigoResponse,
    MensajeResponse,
    ReenviarCotizacionRequest,
    VerificarCotizacionRequest,
)
from app.security import get_current_user, get_optional_user, require_roles
from app.verificacion import PROP_COTIZACION, consumir_codigo, emitir_codigo

router = APIRouter(prefix="/api/cotizaciones", tags=["Cotizaciones"])

IVA = 0.19
StaffDep = require_roles(RoleEnum.ADMIN, RoleEnum.VENDEDOR, RoleEnum.FUNDADOR)
STAFF_ROLES = (RoleEnum.ADMIN, RoleEnum.VENDEDOR, RoleEnum.FUNDADOR)


def _serializar(cot: Cotizacion) -> CotizacionResponse:
    return CotizacionResponse(
        id=cot.id,
        folio=cot.folio,
        user_id=cot.user_id,
        rut=cot.rut,
        nombre_contacto=cot.nombre_contacto,
        email=cot.email,
        telefono=cot.telefono,
        empresa=cot.empresa,
        direccion=cot.direccion,
        comentarios=cot.comentarios,
        total_neto=cot.total_neto,
        iva=cot.iva,
        total_total=cot.total_total,
        estado=cot.estado,
        created_at=cot.created_at,
        items=cot.items,
    )


@router.post(
    "",
    response_model=CotizacionResponse | CotizacionPendienteResponse,
    status_code=201,
)
def crear_cotizacion(
    data: CotizacionCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    """Crea una solicitud de cotización. Funciona con o sin sesión iniciada.

    Si no hay sesión iniciada (cotización de invitado), la solicitud queda
    pendiente hasta que el contacto confirme el código enviado a su correo.
    """
    if data.rut and not validar_rut_chileno(data.rut):
        raise HTTPException(status_code=400, detail="El RUT ingresado no es válido para Chile.")

    email = str(data.email).lower().strip()
    requiere_codigo = user is None or not user.email_verificado
    if requiere_codigo:
        error = correo_valido(email)
        if error:
            raise HTTPException(status_code=400, detail=error)

    total_neto = 0
    items: list[CotizacionItem] = []

    for item in data.items:
        producto: Product | None = None
        variante: ProductVariant | None = None

        if item.variant_id:
            variante = (
                db.query(ProductVariant)
                .options(joinedload(ProductVariant.product))
                .filter(ProductVariant.id == item.variant_id, ProductVariant.activo.is_(True))
                .first()
            )
            if not variante:
                raise HTTPException(status_code=404, detail="Una de las medidas seleccionadas ya no está disponible.")
            producto = variante.product
        elif item.product_id:
            producto = db.query(Product).filter(Product.id == item.product_id).first()
            if not producto:
                raise HTTPException(status_code=404, detail="Uno de los productos ya no está disponible.")
            variante = next((v for v in producto.variantes if v.activo), None)

        if not producto:
            raise HTTPException(status_code=400, detail="Cada ítem debe indicar product_id o variant_id.")

        precio = variante.precio if variante else producto.precio_base
        subtotal = precio * item.cantidad
        total_neto += subtotal

        items.append(
            CotizacionItem(
                id=str(uuid.uuid4()),
                product_id=producto.id,
                variant_id=variante.id if variante else None,
                nombre_producto=producto.nombre,
                medida=variante.medida if variante else None,
                unidad=variante.unidad if variante else producto.unidad,
                cantidad=item.cantidad,
                precio_unitario=precio,
                subtotal=subtotal,
            )
        )

    iva = int(round(total_neto * IVA))
    folio = None
    if not requiere_codigo:
        ultimo_folio = db.query(func.max(Cotizacion.folio)).scalar() or 1000
        folio = ultimo_folio + 1

    cotizacion = Cotizacion(
        id=str(uuid.uuid4()),
        folio=folio,
        user_id=user.id if user else None,
        rut=normalizar_rut(data.rut) if data.rut else None,
        nombre_contacto=data.nombre.strip(),
        email=email,
        telefono=data.telefono,
        empresa=data.empresa,
        direccion=data.direccion,
        comentarios=data.comentarios,
        total_neto=total_neto,
        iva=iva,
        total_total=total_neto + iva,
        estado=StatusCotizacionEnum.PENDIENTE,
        verificada=not requiere_codigo,
    )
    cotizacion.items = items
    db.add(cotizacion)

    estado_folio = f"Folio {folio}" if folio is not None else "Pendiente de verificar correo"
    monto_total = f"Total {cotizacion.total_total}" if cotizacion.total_total > 0 else "Total a cotizar"
    db.add(
        AuditLog(
            id=str(uuid.uuid4()),
            user_id=user.id if user else None,
            accion="CREAR_COTIZACION",
            detalles=f"{estado_folio} · {len(items)} ítem(s) · {monto_total}",
            ip_address=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    db.refresh(cotizacion)

    if requiere_codigo:
        try:
            codigo_dev = emitir_codigo(
                db,
                email,
                PROP_COTIZACION,
                user_id=user.id if user else None,
                referencia_id=cotizacion.id,
                nombre=cotizacion.nombre_contacto,
            )
        except HTTPException:
            # Si no se pudo enviar el código, no dejamos una cotización huérfana.
            db.delete(cotizacion)
            db.commit()
            raise
        return CotizacionPendienteResponse(
            cotizacion_id=cotizacion.id,
            email=email,
            mensaje=(
                "Te enviamos un código de 6 dígitos a tu correo. "
                "Ingrésalo para confirmar y enviar tu cotización."
            ),
            codigo_dev=codigo_dev,
        )

    return _serializar(cotizacion)


@router.post("/verificar-codigo", response_model=CotizacionResponse)
def verificar_codigo_cotizacion(
    data: VerificarCotizacionRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Confirma el código enviado al correo y activa la cotización del invitado."""
    cot = (
        db.query(Cotizacion)
        .options(joinedload(Cotizacion.items))
        .filter(Cotizacion.id == data.cotizacion_id)
        .first()
    )
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada.")
    if cot.verificada:
        raise HTTPException(status_code=400, detail="Esta cotización ya fue verificada.")

    consumir_codigo(db, cot.email, PROP_COTIZACION, data.codigo)

    ultimo_folio = db.query(func.max(Cotizacion.folio)).scalar() or 1000
    cot.verificada = True
    cot.folio = ultimo_folio + 1
    db.add(
        AuditLog(
            id=str(uuid.uuid4()),
            user_id=cot.user_id,
            accion="COTIZACION_VERIFICADA",
            detalles=f"Folio {cot.folio} · Correo confirmado: {cot.email}",
            ip_address=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    db.refresh(cot)
    return _serializar(cot)


@router.post("/reenviar-codigo", response_model=MensajeCodigoResponse)
def reenviar_codigo_cotizacion(
    data: ReenviarCotizacionRequest,
    db: Session = Depends(get_db),
):
    cot = db.query(Cotizacion).filter(Cotizacion.id == data.cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada.")
    if cot.verificada:
        return MensajeCodigoResponse(mensaje="Esta cotización ya está verificada.")

    codigo_dev = emitir_codigo(
        db,
        cot.email,
        PROP_COTIZACION,
        user_id=cot.user_id,
        referencia_id=cot.id,
        nombre=cot.nombre_contacto,
    )
    return MensajeCodigoResponse(
        mensaje="Te enviamos un nuevo código de 6 dígitos. Revisa tu bandeja de entrada y spam.",
        codigo_dev=codigo_dev,
    )


@router.get("/mias", response_model=CotizacionListResponse)
def mis_cotizaciones(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cotizaciones = (
        db.query(Cotizacion)
        .options(joinedload(Cotizacion.items))
        .filter(Cotizacion.user_id == user.id, Cotizacion.verificada.is_(True))
        .order_by(Cotizacion.created_at.desc())
        .all()
    )
    return CotizacionListResponse(total=len(cotizaciones), items=[_serializar(c) for c in cotizaciones])


@router.get("", response_model=CotizacionListResponse)
def listar_cotizaciones(
    estado: Optional[StatusCotizacionEnum] = None,
    q: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    query = db.query(Cotizacion).options(joinedload(Cotizacion.items)).filter(
        Cotizacion.verificada.is_(True)
    )
    if estado:
        query = query.filter(Cotizacion.estado == estado)
    if q:
        texto = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Cotizacion.nombre_contacto.ilike(texto),
                Cotizacion.email.ilike(texto),
                Cotizacion.empresa.ilike(texto),
                Cotizacion.rut.ilike(texto),
            )
        )

    total = query.count()
    cotizaciones = query.order_by(Cotizacion.created_at.desc()).offset(offset).limit(limit).all()
    return CotizacionListResponse(total=total, items=[_serializar(c) for c in cotizaciones])


@router.get("/{cotizacion_id}", response_model=CotizacionResponse)
def obtener_cotizacion(
    cotizacion_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cot = (
        db.query(Cotizacion)
        .options(joinedload(Cotizacion.items))
        .filter(Cotizacion.id == cotizacion_id)
        .first()
    )
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada.")
    if not cot.verificada and not (user and cot.user_id == user.id):
        raise HTTPException(status_code=404, detail="Cotización no encontrada.")
    if user.role not in STAFF_ROLES and cot.user_id != user.id:
        raise HTTPException(status_code=403, detail="No tienes acceso a esta cotización.")
    return _serializar(cot)


@router.patch("/{cotizacion_id}/estado", response_model=CotizacionResponse)
def actualizar_estado(
    cotizacion_id: str,
    data: CotizacionStatusUpdate,
    _: User = Depends(StaffDep),
    db: Session = Depends(get_db),
):
    cot = (
        db.query(Cotizacion)
        .options(joinedload(Cotizacion.items))
        .filter(Cotizacion.id == cotizacion_id)
        .first()
    )
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada.")
    cot.estado = data.estado
    db.commit()
    db.refresh(cot)
    return _serializar(cot)


@router.delete("/{cotizacion_id}", response_model=MensajeResponse)
def eliminar_cotizacion(
    cotizacion_id: str,
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.FUNDADOR)),
    db: Session = Depends(get_db),
):
    cot = db.query(Cotizacion).filter(Cotizacion.id == cotizacion_id).first()
    if not cot:
        raise HTTPException(status_code=404, detail="Cotización no encontrada.")
    db.delete(cot)
    db.commit()
    return MensajeResponse(mensaje="Cotización eliminada.")
