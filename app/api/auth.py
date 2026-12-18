from __future__ import annotations

import json
import uuid
from datetime import datetime
from urllib.parse import quote
from urllib.request import urlopen

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import DEBUG, GOOGLE_CLIENT_ID
from app.emailer import correo_valido, smtp_configurado
from app.database import get_db
from app.models import AuditLog, AuthProviderEnum, CodigoVerificacion, Cotizacion, RoleEnum, User
from app.rut_validador import formatear_rut, normalizar_rut, validar_rut_chileno
from app.schemas import (
    GoogleLoginRequest,
    LoginRequest,
    MensajeCodigoResponse,
    MensajeResponse,
    PasswordChange,
    ReenviarCodigoRequest,
    RegistroPendienteResponse,
    TokenResponse,
    UserAdminCreate,
    UserAdminUpdate,
    UserCreate,
    UserResponse,
    UserUpdate,
    VerificarCodigoRequest,
)
from app.verificacion import PROP_REGISTRO, consumir_codigo, emitir_codigo
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _buscar_por_identificador(db: Session, identificador: str) -> User | None:
    identificador = (identificador or "").strip()
    correo = identificador.lower()
    user = db.query(User).filter(User.email == correo).first()
    if user:
        return user
    rut_normal = normalizar_rut(identificador)
    if rut_normal and len(rut_normal) >= 9:
        user = db.query(User).filter(User.rut == rut_normal).first()
        if user:
            return user
        user = db.query(User).filter(User.rut == formatear_rut(identificador)).first()
    return user


def _registrar_auditoria(db: Session, user: User | None, accion: str, detalles: str, request: Request | None = None):
    db.add(
        AuditLog(
            id=str(uuid.uuid4()),
            user_id=user.id if user else None,
            accion=accion,
            detalles=detalles,
            ip_address=(request.client.host if request and request.client else "127.0.0.1"),
        )
    )


def _validar_unicos(db: Session, email: str, rut: str | None, excluir_id: str | None = None):
    q_email = db.query(User).filter(User.email == email.lower())
    if excluir_id:
        q_email = q_email.filter(User.id != excluir_id)
    if q_email.first():
        raise HTTPException(status_code=409, detail="Ya existe una cuenta registrada con ese correo.")

    if rut:
        rut_normal = normalizar_rut(rut)
        q_rut = db.query(User).filter(User.rut == rut_normal)
        if excluir_id:
            q_rut = q_rut.filter(User.id != excluir_id)
        if q_rut.first():
            raise HTTPException(status_code=409, detail="Ya existe una cuenta registrada con ese RUT.")


# --------------------------------------------------------------------------
# Registro e inicio de sesión
# --------------------------------------------------------------------------
@router.post("/registro", response_model=RegistroPendienteResponse, status_code=status.HTTP_201_CREATED)
def registrar_usuario(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Crea la cuenta SIN iniciar sesión: primero hay que verificar el correo."""
    email = str(data.email).lower().strip()
    rut = formatear_rut(data.rut) if data.rut else None

    if rut and not validar_rut_chileno(rut):
        raise HTTPException(status_code=400, detail="El RUT ingresado no es válido para Chile.")

    existente = db.query(User).filter(User.email == email).first()
    if existente:
        if existente.email_verificado:
            raise HTTPException(status_code=409, detail="Ya existe una cuenta registrada con ese correo.")
        if not existente.is_active:
            raise HTTPException(status_code=403, detail="Tu cuenta está deshabilitada. Contacta a un administrador.")
        # Cuenta sin verificar: se actualizan los datos con el último registro y
        # se reenvía el código. Así quien controle el correo es quien define la
        # contraseña definitiva al verificar.
        rut_nuevo = normalizar_rut(rut) if rut else None
        _validar_unicos(db, email, rut_nuevo, excluir_id=existente.id)
        existente.nombre = data.nombre.strip()
        existente.telefono = (data.telefono or "").strip() or None
        existente.rut = rut_nuevo
        existente.hashed_password = hash_password(data.password)
        # emitir_codigo confirma los cambios junto con el nuevo código; si el
        # reenvío está en espera (429) no se modifica nada.
        codigo_dev = emitir_codigo(
            db, email, PROP_REGISTRO, user_id=existente.id, nombre=existente.nombre
        )
        return RegistroPendienteResponse(
            email=email,
            mensaje="Esta cuenta ya estaba creada pero falta verificar el correo. Te enviamos un nuevo código.",
            codigo_dev=codigo_dev,
        )

    error_correo = correo_valido(email)
    if error_correo:
        raise HTTPException(status_code=400, detail=error_correo)

    _validar_unicos(db, email, normalizar_rut(rut) if rut else None)

    user = User(
        id=str(uuid.uuid4()),
        rut=normalizar_rut(rut) if rut else None,
        nombre=data.nombre.strip(),
        email=email,
        telefono=(data.telefono or "").strip() or None,
        hashed_password=hash_password(data.password),
        role=RoleEnum.CLIENTE,
        auth_provider=AuthProviderEnum.LOCAL,
        is_active=True,
        email_verificado=False,
        created_at=datetime.utcnow(),
    )
    db.add(user)
    _registrar_auditoria(db, user, "REGISTRO_USUARIO", f"Cuenta creada (pendiente de verificar correo): {email}", request)
    db.commit()
    db.refresh(user)

    codigo_dev = emitir_codigo(db, email, PROP_REGISTRO, user_id=user.id, nombre=user.nombre)
    return RegistroPendienteResponse(
        email=email,
        mensaje="Te enviamos un código de 6 dígitos a tu correo. Ingrésalo para activar tu cuenta.",
        codigo_dev=codigo_dev,
    )


@router.post("/verificar-codigo", response_model=TokenResponse)
def verificar_correo_registro(
    data: VerificarCodigoRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Valida el código enviado al correo y deja la sesión iniciada."""
    email = str(data.email).lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="No encontramos una cuenta con ese correo.")
    if user.email_verificado:
        raise HTTPException(
            status_code=400,
            detail="Este correo ya está verificado. Inicia sesión con tu contraseña.",
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tu cuenta está deshabilitada. Contacta a un administrador.")

    consumir_codigo(db, email, PROP_REGISTRO, data.codigo)

    ahora = datetime.utcnow()
    user.email_verificado = True
    user.email_verificado_at = ahora
    user.last_login = ahora
    _registrar_auditoria(db, user, "VERIFICAR_CORREO", f"Correo verificado: {email}", request)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user), user=UserResponse.model_validate(user))


@router.post("/reenviar-codigo", response_model=MensajeCodigoResponse)
def reenviar_codigo_registro(
    data: ReenviarCodigoRequest,
    db: Session = Depends(get_db),
):
    email = str(data.email).lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or user.email_verificado or not user.is_active:
        return MensajeCodigoResponse(
            mensaje="Si el correo está registrado y pendiente de verificación, recibirás un nuevo código."
        )
    codigo_dev = emitir_codigo(db, email, PROP_REGISTRO, user_id=user.id, nombre=user.nombre)
    return MensajeCodigoResponse(
        mensaje="Te enviamos un nuevo código de 6 dígitos. Revisa tu bandeja de entrada y spam.",
        codigo_dev=codigo_dev,
    )


@router.post("/login", response_model=TokenResponse)
def iniciar_sesion(data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = _buscar_por_identificador(db, data.email)

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Correo/RUT o contraseña incorrectos.")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tu cuenta está deshabilitada. Contacta a un administrador.")

    if not user.email_verificado:
        raise HTTPException(
            status_code=403,
            detail=(
                "Debes verificar tu correo electrónico antes de iniciar sesión. "
                "Ingresa el código que te enviamos o solicita uno nuevo."
            ),
        )

    user.last_login = datetime.utcnow()
    _registrar_auditoria(db, user, "LOGIN", f"Inicio de sesión: {user.email}", request)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=create_access_token(user, remember=data.remember),
        user=UserResponse.model_validate(user),
    )


@router.post("/google", response_model=TokenResponse)
def iniciar_sesion_google(data: GoogleLoginRequest, request: Request, db: Session = Depends(get_db)):
    """Valida el ID token de Google Identity Services y crea/inicia la cuenta."""
    try:
        with urlopen(
            "https://oauth2.googleapis.com/tokeninfo?id_token=" + quote(data.credential),
            timeout=10,
        ) as response:
            info = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="No se pudo validar la cuenta de Google.") from exc

    if GOOGLE_CLIENT_ID and info.get("aud") != GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=401, detail="La credencial de Google no corresponde a esta aplicación.")

    if str(info.get("email_verified", "false")).lower() != "true":
        raise HTTPException(status_code=401, detail="Google no ha verificado este correo.")

    email = (info.get("email") or "").lower()
    google_id = info.get("sub")
    if not email or not google_id:
        raise HTTPException(status_code=401, detail="La cuenta de Google no entregó los datos necesarios.")

    user = db.query(User).filter(User.google_id == google_id).first()
    if not user:
        user = db.query(User).filter(User.email == email).first()
    ahora = datetime.utcnow()
    if user:
        user.google_id = google_id
        user.auth_provider = AuthProviderEnum.GOOGLE
        user.avatar_url = info.get("picture") or user.avatar_url
        user.last_login = ahora
        if not user.nombre and info.get("name"):
            user.nombre = info["name"]
        # Google ya confirmó el correo: la cuenta queda verificada.
        if not user.email_verificado:
            user.email_verificado = True
            user.email_verificado_at = ahora
    else:
        user = User(
            id=str(uuid.uuid4()),
            rut=None,
            nombre=info.get("name") or email.split("@")[0],
            email=email,
            telefono=None,
            hashed_password=None,
            role=RoleEnum.CLIENTE,
            auth_provider=AuthProviderEnum.GOOGLE,
            google_id=google_id,
            avatar_url=info.get("picture"),
            is_active=True,
            email_verificado=True,
            email_verificado_at=ahora,
            created_at=ahora,
            last_login=ahora,
        )
        db.add(user)

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tu cuenta está deshabilitada. Contacta a un administrador.")

    _registrar_auditoria(db, user, "LOGIN_GOOGLE", f"Inicio de sesión con Google: {email}", request)
    db.commit()
    db.refresh(user)

    return TokenResponse(access_token=create_access_token(user, remember=True), user=UserResponse.model_validate(user))


# --------------------------------------------------------------------------
# Perfil propio
# --------------------------------------------------------------------------
@router.get("/me", response_model=UserResponse)
def mi_perfil(user: User = Depends(get_current_user)):
    return user


@router.put("/me", response_model=UserResponse)
def actualizar_perfil(
    data: UserUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email_cambiado = False
    if data.email and data.email.lower() != user.email:
        nuevo_email = str(data.email).lower().strip()
        error = correo_valido(nuevo_email)
        if error:
            raise HTTPException(status_code=400, detail=error)
        _validar_unicos(db, nuevo_email, None, excluir_id=user.id)
        if not (smtp_configurado() or DEBUG):
            raise HTTPException(
                status_code=503,
                detail="El servicio de correo no está configurado para verificar el nuevo email.",
            )
        user.email = nuevo_email
        user.email_verificado = False
        user.email_verificado_at = None
        email_cambiado = True

    if data.nombre is not None:
        user.nombre = data.nombre.strip()
    if data.telefono is not None:
        user.telefono = data.telefono.strip() or None
    if data.rut is not None:
        if not validar_rut_chileno(data.rut):
            raise HTTPException(status_code=400, detail="El RUT ingresado no es válido para Chile.")
        rut_normal = normalizar_rut(data.rut)
        _validar_unicos(db, user.email, rut_normal, excluir_id=user.id)
        user.rut = rut_normal

    db.commit()
    db.refresh(user)

    if email_cambiado:
        emitir_codigo(db, user.email, PROP_REGISTRO, user_id=user.id, nombre=user.nombre)
        db.refresh(user)
    return user


@router.post("/me/password", status_code=204)
def cambiar_password(
    data: PasswordChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.hashed_password and not verify_password(data.password_actual, user.hashed_password):
        raise HTTPException(status_code=400, detail="La contraseña actual no es correcta.")
    user.hashed_password = hash_password(data.password_nueva)
    db.commit()
    return None


# --------------------------------------------------------------------------
# Administración de usuarios
# --------------------------------------------------------------------------
ROLES_PANEL = (RoleEnum.ADMIN, RoleEnum.FUNDADOR)
ROLES_GESTIONABLES_POR_ADMIN = {RoleEnum.CLIENTE, RoleEnum.MAYORISTA, RoleEnum.VENDEDOR}


def _validar_jerarquia(actor: User, objetivo: User) -> None:
    """Impide modificar/eliminar cuentas de mayor jerarquía.

    • FUNDADOR: puede gestionar a cualquiera, salvo otras cuentas FUNDADOR.
    • ADMIN: solo puede gestionar CLIENTE, MAYORISTA y VENDEDOR.
    """
    if objetivo.role == RoleEnum.FUNDADOR:
        raise HTTPException(
            status_code=403,
            detail="Las cuentas de fundador no se pueden modificar ni eliminar.",
        )
    if actor.role == RoleEnum.FUNDADOR:
        return
    if actor.role == RoleEnum.ADMIN and objetivo.role in ROLES_GESTIONABLES_POR_ADMIN:
        return
    raise HTTPException(
        status_code=403,
        detail="No tienes permisos para gestionar a este usuario.",
    )


@router.get("/usuarios", response_model=list[UserResponse])
def listar_usuarios(
    q: str | None = None,
    _: User = Depends(require_roles(*ROLES_PANEL)),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.filter(
            (User.nombre.ilike(like)) | (User.email.ilike(like)) | (User.rut.ilike(like))
        )
    return query.order_by(User.created_at.desc()).all()


@router.post("/usuarios", response_model=UserResponse, status_code=201)
def crear_usuario_interno(
    data: UserAdminCreate,
    request: Request,
    admin: User = Depends(require_roles(*ROLES_PANEL)),
    db: Session = Depends(get_db),
):
    if data.role == RoleEnum.FUNDADOR:
        raise HTTPException(
            status_code=400,
            detail="El rol FUNDADOR solo se configura desde el archivo .env.",
        )
    if data.role == RoleEnum.ADMIN and admin.role != RoleEnum.FUNDADOR:
        raise HTTPException(
            status_code=403,
            detail="Solo un fundador puede crear cuentas de administrador.",
        )

    email = str(data.email).lower().strip()
    rut = formatear_rut(data.rut) if data.rut else None
    if rut and not validar_rut_chileno(rut):
        raise HTTPException(status_code=400, detail="El RUT ingresado no es válido para Chile.")
    _validar_unicos(db, email, normalizar_rut(rut) if rut else None)

    ahora = datetime.utcnow()
    user = User(
        id=str(uuid.uuid4()),
        rut=normalizar_rut(rut) if rut else None,
        nombre=data.nombre.strip(),
        email=email,
        telefono=(data.telefono or "").strip() or None,
        hashed_password=hash_password(data.password),
        role=data.role,
        auth_provider=AuthProviderEnum.LOCAL,
        is_active=True,
        email_verificado=True,
        email_verificado_at=ahora,
        created_at=ahora,
    )
    db.add(user)
    _registrar_auditoria(db, admin, "CREAR_USUARIO_INTERNO", f"{email} con rol {data.role.value}", request)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/usuarios/{user_id}", response_model=UserResponse)
def actualizar_usuario(
    user_id: str,
    data: UserAdminUpdate,
    request: Request,
    admin: User = Depends(require_roles(*ROLES_PANEL)),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    if user.id == admin.id and data.is_active is False:
        raise HTTPException(status_code=400, detail="No puedes deshabilitar tu propia cuenta.")
    if user.id == admin.id and data.role and data.role != admin.role:
        raise HTTPException(status_code=400, detail="No puedes quitarte tu propio rol.")

    _validar_jerarquia(admin, user)

    if data.role is not None:
        if data.role == RoleEnum.FUNDADOR:
            raise HTTPException(
                status_code=400,
                detail="El rol FUNDADOR solo se configura desde el archivo .env.",
            )
        if data.role == RoleEnum.ADMIN and admin.role != RoleEnum.FUNDADOR:
            raise HTTPException(
                status_code=403,
                detail="Solo un fundador puede nombrar administradores.",
            )

    cambios = []
    if data.role is not None:
        user.role = data.role
        cambios.append(f"rol={data.role.value}")
    if data.is_active is not None:
        user.is_active = data.is_active
        cambios.append(f"activo={data.is_active}")

    _registrar_auditoria(db, admin, "ACTUALIZAR_USUARIO", f"{user.email}: {', '.join(cambios) or 'sin cambios'}", request)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/usuarios/{user_id}", response_model=MensajeResponse)
def eliminar_usuario(
    user_id: str,
    request: Request,
    admin: User = Depends(require_roles(*ROLES_PANEL)),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propia cuenta.")
    _validar_jerarquia(admin, user)

    email_eliminado = user.email
    detalles = f"Cuenta eliminada: {user.email} (rol {user.role.value})"
    # Desvincular referencias para no romper llaves foráneas.
    db.query(Cotizacion).filter(Cotizacion.user_id == user.id).update(
        {Cotizacion.user_id: None}, synchronize_session=False
    )
    db.query(AuditLog).filter(AuditLog.user_id == user.id).update(
        {AuditLog.user_id: None}, synchronize_session=False
    )
    db.query(CodigoVerificacion).filter(CodigoVerificacion.user_id == user.id).delete(
        synchronize_session=False
    )
    db.delete(user)
    _registrar_auditoria(db, admin, "ELIMINAR_USUARIO", detalles, request)
    db.commit()
    return MensajeResponse(mensaje=f"Usuario {email_eliminado} eliminado.")


@router.get("/auditoria")
def auditoria(
    limite: int = 100,
    _: User = Depends(require_roles(*ROLES_PANEL)),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(min(limite, 500)).all()
    return [
        {
            "id": log.id,
            "user_id": log.user_id,
            "accion": log.accion,
            "detalles": log.detalles,
            "ip_address": log.ip_address,
            "timestamp": log.timestamp,
        }
        for log in logs
    ]
