# -*- coding: utf-8 -*-
"""Emisión y validación de códigos de verificación por correo.

Los códigos:
  • son de 6 dígitos y se guardan hasheados (nunca en texto plano);
  • vencen a los CODIGO_EXPIRA_MINUTOS minutos;
  • permiten como máximo CODIGO_MAX_INTENTOS intentos;
  • son de un solo uso;
  • tienen un tiempo mínimo entre envíos (CODIGO_ESPERA_SEGUNDOS).
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import (
    CODIGO_ESPERA_SEGUNDOS,
    CODIGO_EXPIRA_MINUTOS,
    CODIGO_MAX_INTENTOS,
)
from app.emailer import (
    CorreoNoConfigurado,
    comparar_hash,
    enviar_codigo_verificacion,
    generar_codigo,
    hash_codigo,
)
from app.models import CodigoVerificacion

PROP_REGISTRO = "REGISTRO"
PROP_COTIZACION = "COTIZACION"


def _ahora() -> datetime:
    return datetime.utcnow()


def emitir_codigo(
    db: Session,
    email: str,
    proposito: str,
    *,
    user_id: str | None = None,
    referencia_id: str | None = None,
    nombre: str | None = None,
) -> str | None:
    """Genera, guarda y envía un código.

    Devuelve el código en texto plano SOLO en modo desarrollo sin SMTP
    (para mostrarlo en pantalla); en producción devuelve None.
    """
    email = (email or "").strip().lower()
    ahora = _ahora()

    ultimo = (
        db.query(CodigoVerificacion)
        .filter(CodigoVerificacion.email == email, CodigoVerificacion.proposito == proposito)
        .order_by(CodigoVerificacion.creado_at.desc())
        .first()
    )
    if ultimo and ultimo.creado_at:
        espera = int(CODIGO_ESPERA_SEGUNDOS - (ahora - ultimo.creado_at).total_seconds())
        if espera > 0:
            raise HTTPException(
                status_code=429,
                detail=f"Espera {espera} segundo(s) antes de solicitar otro código.",
            )

    # Invalidar códigos anteriores sin usar.
    db.query(CodigoVerificacion).filter(
        CodigoVerificacion.email == email,
        CodigoVerificacion.proposito == proposito,
        CodigoVerificacion.usado.is_(False),
    ).update({CodigoVerificacion.usado: True}, synchronize_session=False)

    codigo = generar_codigo()
    registro = CodigoVerificacion(
        id=str(uuid.uuid4()),
        email=email,
        user_id=user_id,
        referencia_id=referencia_id,
        proposito=proposito,
        codigo_hash=hash_codigo(codigo, email, proposito),
        expira_at=ahora + timedelta(minutes=CODIGO_EXPIRA_MINUTOS),
        usado=False,
        intentos=0,
        creado_at=ahora,
    )
    db.add(registro)
    db.commit()

    try:
        modo = enviar_codigo_verificacion(email, codigo, proposito, nombre)
    except CorreoNoConfigurado as exc:
        registro.usado = True
        db.commit()
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        registro.usado = True
        db.commit()
        raise HTTPException(
            status_code=503,
            detail="No pudimos enviar el correo de verificación. Inténtalo nuevamente en unos minutos.",
        ) from exc

    return codigo if modo == "dev" else None


def consumir_codigo(db: Session, email: str, proposito: str, codigo: str) -> CodigoVerificacion:
    """Valida el código vigente y lo marca como usado. Lanza HTTPException si no corresponde."""
    email = (email or "").strip().lower()
    codigo = (codigo or "").strip()

    if not re.fullmatch(r"\d{6}", codigo):
        raise HTTPException(status_code=400, detail="Ingresa el código de 6 dígitos que enviamos a tu correo.")

    registro = (
        db.query(CodigoVerificacion)
        .filter(
            CodigoVerificacion.email == email,
            CodigoVerificacion.proposito == proposito,
            CodigoVerificacion.usado.is_(False),
        )
        .order_by(CodigoVerificacion.creado_at.desc())
        .first()
    )
    if not registro:
        raise HTTPException(status_code=400, detail="No hay un código vigente. Solicita uno nuevo.")

    ahora = _ahora()
    if registro.expira_at and registro.expira_at < ahora:
        registro.usado = True
        db.commit()
        raise HTTPException(status_code=400, detail="El código expiró. Solicita uno nuevo.")

    if (registro.intentos or 0) >= CODIGO_MAX_INTENTOS:
        registro.usado = True
        db.commit()
        raise HTTPException(status_code=429, detail="Demasiados intentos fallidos. Solicita un nuevo código.")

    esperado = hash_codigo(codigo, email, proposito)
    if not comparar_hash(registro.codigo_hash, esperado):
        registro.intentos = (registro.intentos or 0) + 1
        if registro.intentos >= CODIGO_MAX_INTENTOS:
            registro.usado = True
            db.commit()
            raise HTTPException(
                status_code=429,
                detail="Código incorrecto. Alcanzaste el máximo de intentos; solicita un nuevo código.",
            )
        db.commit()
        restantes = CODIGO_MAX_INTENTOS - registro.intentos
        raise HTTPException(
            status_code=400,
            detail=f"Código incorrecto. Te quedan {restantes} intento(s).",
        )

    registro.usado = True
    registro.intentos = (registro.intentos or 0) + 1
    db.commit()
    return registro
