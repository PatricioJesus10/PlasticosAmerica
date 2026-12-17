# -*- coding: utf-8 -*-
"""Envío de correos y validación básica de correos electrónicos.

Se usa para dos flujos:
  • REGISTRO   → verificar que quien crea la cuenta es dueño del correo.
  • COTIZACION → verificar el correo de una cotización enviada sin cuenta.

Si SMTP no está configurado:
  • Con DEBUG=true se imprime el código en consola y se devuelve modo "dev"
    (la API incluye `codigo_dev` para poder probar en desarrollo).
  • En producción se rechaza el envío con un error claro.
"""
from __future__ import annotations

import hmac
import hashlib
import re
import secrets
import smtplib
import sys
from email.message import EmailMessage
from functools import lru_cache

from app.config import (
    DEBUG,
    EMPRESA,
    SECRET_KEY,
    SMTP_FROM,
    SMTP_FROM_NOMBRE,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_SSL,
    SMTP_TIMEOUT,
    SMTP_TLS,
    SMTP_USER,
)


class CorreoNoConfigurado(RuntimeError):
    """No hay servidor SMTP configurado y no estamos en modo desarrollo."""


# Dominios desechables / temporales más comunes: se rechazan de entrada.
DOMINIOS_TEMPORALES = {
    "10minutemail.com", "20minutemail.com", "33mail.com", "burnermail.io",
    "correotemporal.com", "discard.email", "dispostable.com", "emailondeck.com",
    "fakemail.net", "getnada.com", "guerrillamail.com", "guerrillamail.net",
    "guerrillamail.org", "mailcatch.com", "maildrop.cc", "mailinator.com",
    "mailnesia.com", "mintemail.com", "mohmal.com", "sharklasers.com",
    "tempmail.com", "tempmail.net", "tempmailo.com", "tempr.email",
    "throwawaymail.com", "trashmail.com", "yopmail.com", "yopmail.fr",
    "correo-temporales.com", "temporal-mail.com", "mailsac.com",
    "moakt.com", "mailtemp.net", "temp-mail.org", "fakeinbox.com",
    "spam4.me", "grr.la", "pokemail.net", "trbvm.com",
}

PROPOSITOS_VALIDOS = {"REGISTRO", "COTIZACION"}


def generar_codigo() -> str:
    """Código numérico de 6 dígitos criptográficamente seguro."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_codigo(codigo: str, email: str, proposito: str) -> str:
    mensaje = f"{proposito}:{email.lower()}:{codigo}:{SECRET_KEY}".encode("utf-8")
    return hmac.new(SECRET_KEY.encode("utf-8"), mensaje, hashlib.sha256).hexdigest()


def comparar_hash(hash_a: str, hash_b: str) -> bool:
    return hmac.compare_digest(hash_a or "", hash_b or "")


@lru_cache(maxsize=512)
def _dominio_tiene_mx(dominio: str) -> bool | None:
    """Comprueba si el dominio tiene registros MX (capaz de recibir correo).

    Devuelve None si no se pudo consultar el DNS (para no bloquear por un corte).
    """
    try:
        import dns.resolver
    except Exception:  # pragma: no cover
        return None
    try:
        resolver = dns.resolver.Resolver()
        resolver.lifetime = 4
        resolver.timeout = 4
        answers = resolver.resolve(dominio, "MX")
        return len(answers) > 0
    except Exception as exc:  # noqa: BLE001
        nombre = exc.__class__.__name__
        if nombre in {"NXDOMAIN", "NoAnswer"}:
            return False
        return None


def correo_valido(email: str) -> str | None:
    """Valida formato, dominio temporal y existencia de MX.

    Devuelve un mensaje de error o None si el correo es aceptable.
    """
    email = (email or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", email):
        return "El correo electrónico no tiene un formato válido."
    dominio = email.rsplit("@", 1)[1]
    if dominio in DOMINIOS_TEMPORALES or any(dominio.endswith("." + d) for d in DOMINIOS_TEMPORALES):
        return "No aceptamos correos temporales o desechables. Usa tu correo personal o de empresa."
    mx = _dominio_tiene_mx(dominio)
    if mx is False:
        return "El dominio del correo no existe o no puede recibir correo. Revisa que esté bien escrito."
    return None


def _cuerpo_html(codigo: str, proposito: str, nombre: str | None) -> str:
    saludo = f"Hola, {nombre}." if nombre else "Hola."
    if proposito == "REGISTRO":
        titulo = "Verifica tu correo para activar tu cuenta"
        detalle = "Ingresa este código en la página de registro para confirmar que este correo es tuyo."
    else:
        titulo = "Confirma el correo de tu cotización"
        detalle = "Ingresa este código para confirmar tu correo y enviar la cotización a nuestros ejecutivos."
    return f"""
    <div style="font-family:Arial,Helvetica,sans-serif;background:#f6f4f0;padding:28px">
      <div style="max-width:520px;margin:0 auto;background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #e5e1d8">
        <div style="background:#0f1c33;padding:22px 26px;color:#ffffff">
          <div style="font-size:12px;letter-spacing:2px;color:#f3c1c1">PLÁSTICOS AMÉRICA</div>
          <div style="font-size:20px;font-weight:800;margin-top:4px">{titulo}</div>
        </div>
        <div style="padding:26px">
          <p style="margin:0 0 12px;color:#334155;font-size:14px">{saludo}</p>
          <p style="margin:0 0 18px;color:#334155;font-size:14px;line-height:1.55">{detalle}</p>
          <div style="text-align:center;margin:22px 0">
            <span style="display:inline-block;font-size:34px;letter-spacing:10px;font-weight:800;
              color:#8b0000;background:#faf6f0;border:1px dashed #d9b3b3;border-radius:12px;padding:14px 22px">
              {codigo}
            </span>
          </div>
          <p style="margin:0 0 8px;color:#64748b;font-size:12px;line-height:1.5">
            El código vence en 15 minutos y se puede usar una sola vez.
            Si no solicitaste este código, ignora este mensaje.
          </p>
        </div>
        <div style="background:#faf8f4;padding:14px 26px;color:#94a3b8;font-size:11px">
          {EMPRESA['nombre']} · {EMPRESA['telefono']} · {EMPRESA['email']}
        </div>
      </div>
    </div>
    """


def _cuerpo_texto(codigo: str, proposito: str, nombre: str | None) -> str:
    saludo = f"Hola, {nombre}." if nombre else "Hola."
    if proposito == "REGISTRO":
        detalle = "Ingresa este código en la página de registro para activar tu cuenta."
    else:
        detalle = "Ingresa este código para confirmar tu correo y enviar tu cotización."
    return (
        f"{saludo}\n\n{detalle}\n\nCódigo: {codigo}\n\n"
        "Vence en 15 minutos y se puede usar una sola vez.\n"
        "Si no solicitaste este código, ignora este mensaje.\n\n"
        f"{EMPRESA['nombre']} · {EMPRESA['telefono']}\n"
    )


def smtp_configurado() -> bool:
    return bool(SMTP_HOST and SMTP_FROM)


def enviar_codigo_verificacion(
    destinatario: str, codigo: str, proposito: str, nombre: str | None = None
) -> str:
    """Envía el código por correo. Devuelve "smtp" o "dev".

    Lanza CorreoNoConfigurado si no hay SMTP y no estamos en modo DEBUG.
    """
    if proposito not in PROPOSITOS_VALIDOS:
        raise ValueError(f"Propósito de verificación desconocido: {proposito}")

    if not smtp_configurado():
        if DEBUG:
            print(
                f"[correo:dev] Código {proposito} para {destinatario}: {codigo}",
                file=sys.stdout,
            )
            return "dev"
        raise CorreoNoConfigurado(
            "El servicio de correo no está configurado (SMTP_HOST / SMTP_FROM). "
            "Configúralo en el archivo .env antes de usar la verificación."
        )

    asunto = (
        f"Tu código de verificación es {codigo}"
        if proposito == "REGISTRO"
        else f"Código para confirmar tu cotización: {codigo}"
    )
    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = f"{SMTP_FROM_NOMBRE} <{SMTP_FROM}>"
    msg["To"] = destinatario
    msg.set_content(_cuerpo_texto(codigo, proposito, nombre))
    msg.add_alternative(_cuerpo_html(codigo, proposito, nombre), subtype="html")

    if SMTP_SSL:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as smtp:
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as smtp:
            if SMTP_TLS:
                smtp.starttls()
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(msg)
    return "smtp"
