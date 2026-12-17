# -*- coding: utf-8 -*-
"""Migraciones ligeras e idempotentes del esquema.

Se ejecutan al arrancar la API y antes de la carga inicial. Sirven para bases
de datos ya creadas (PostgreSQL o SQLite) que no tienen las columnas/tablas
nuevas de seguridad (verificación de correo y fundadores).

Uso manual:
    python -m app.migraciones
"""
from __future__ import annotations

import sys

from sqlalchemy import inspect, text

from app.database import Base, engine
from app import models  # noqa: F401  (registra todas las tablas)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")


def _migrar_postgres() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("usuario"):
        return

    # 1) Añadir el valor FUNDADOR al enum de roles existente.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        fila = conn.execute(
            text(
                "SELECT 1 FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid "
                "WHERE t.typname = 'roleenum' AND e.enumlabel = 'FUNDADOR'"
            )
        ).fetchone()
        if not fila:
            existe_tipo = conn.execute(
                text("SELECT 1 FROM pg_type WHERE typname = 'roleenum'")
            ).fetchone()
            if existe_tipo:
                conn.execute(text("ALTER TYPE roleenum ADD VALUE IF NOT EXISTS 'FUNDADOR'"))

        # 2) usuario.email_verificado: las cuentas existentes quedan verificadas.
        cols_usuario = {
            c["name"] for c in inspect(engine).get_columns("usuario")
        }
        if "email_verificado" not in cols_usuario:
            conn.execute(
                text(
                    "ALTER TABLE usuario ADD COLUMN email_verificado BOOLEAN NOT NULL DEFAULT TRUE"
                )
            )
            # Las cuentas nuevas se crean explícitamente con False desde la app.
            conn.execute(text("ALTER TABLE usuario ALTER COLUMN email_verificado SET DEFAULT FALSE"))
        if "email_verificado_at" not in cols_usuario:
            conn.execute(text("ALTER TABLE usuario ADD COLUMN email_verificado_at TIMESTAMP NULL"))

        # 3) cotizaciones.verificada: las cotizaciones existentes quedan verificadas.
        cols_cot = {c["name"] for c in inspect(engine).get_columns("cotizaciones")}
        if "verificada" not in cols_cot:
            conn.execute(
                text(
                    "ALTER TABLE cotizaciones ADD COLUMN verificada BOOLEAN NOT NULL DEFAULT TRUE"
                )
            )


def _migrar_sqlite() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("usuario"):
        return

    with engine.begin() as conn:
        cols_usuario = {c["name"] for c in inspect(engine).get_columns("usuario")}
        if "email_verificado" not in cols_usuario:
            conn.execute(
                text("ALTER TABLE usuario ADD COLUMN email_verificado BOOLEAN NOT NULL DEFAULT 1")
            )
        if "email_verificado_at" not in cols_usuario:
            conn.execute(text("ALTER TABLE usuario ADD COLUMN email_verificado_at DATETIME NULL"))

        cols_cot = {c["name"] for c in inspect(engine).get_columns("cotizaciones")}
        if "verificada" not in cols_cot:
            conn.execute(
                text("ALTER TABLE cotizaciones ADD COLUMN verificada BOOLEAN NOT NULL DEFAULT 1")
            )


def migrar_esquema() -> None:
    """Actualiza una base existente y crea las tablas que falten."""
    dialecto = engine.dialect.name
    try:
        if dialecto == "postgresql":
            _migrar_postgres()
        elif dialecto == "sqlite":
            _migrar_sqlite()
    except Exception as exc:  # noqa: BLE001
        print(f"⚠ No se pudo migrar el esquema automáticamente: {exc}")
        raise

    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    migrar_esquema()
    print("✔ Esquema actualizado.")
