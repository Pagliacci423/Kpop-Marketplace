#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
PROYECTO: Marketplace K-pop (Ingenieria de Software - UdeG)
ARCHIVO: app_marketplace_kpop.py (Fases 2 a 8: FastAPI + Jinja2 + SQL)
EQUIPO:
  - Giovanna Guadalupe Ramos Gonzalez (Lider)
  - Ricardo Wenceslao Hernandez Navarro
  - Ricardo Alfonso Vazquez Martinez
=============================================================================
Descripcion:
  Servidor web y API REST en Python (FastAPI + Jinja2 como motor de plantillas
  del servidor equivalente a Thymeleaf) con persistencia relacional SQL.

  Incluye:
    - API REST JSON completa (/api/...) para las 11 pruebas automatizadas.
    - Vistas HTML completas en el servidor (Jinja2) para los 3 roles:
        * Publico: Catalogo con filtros y fotos, Detalle, Login, Registro.
        * Comprador: Carrito, Compra simulada, Confirmacion, Mis Pedidos.
        * Vendedor: Mis Publicaciones (alta con foto URL o archivo, edicion,
          baja logica) y Mis Ventas.
        * Administrador: Moderacion con motivo obligatorio, Catalogos, Pedidos, Log.
=============================================================================
"""

import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from jinja2 import BaseLoader, Environment
from pydantic import BaseModel

# =============================================================================
# UTILIDADES DE SEGURIDAD Y HASH DE CONTRASENAS (RNF-01, Fase 2)
# =============================================================================

ROLES_REGISTRO = ("COMPRADOR", "VENDEDOR")
ROLES_SISTEMA = ("COMPRADOR", "VENDEDOR", "ADMINISTRADOR")
CONDICIONES_VALIDAS = ("NUEVO", "COMO_NUEVO", "USADO")
ESTADOS_PUBLICACION = ("PUBLICADA", "SUSPENDIDA", "INACTIVA")


def generar_hash_contrasena(contrasena: str, sal: Optional[str] = None) -> str:
    sal_hex = sal or secrets.token_hex(16)
    derivado = hashlib.pbkdf2_hmac(
        "sha256", contrasena.encode("utf-8"), sal_hex.encode("utf-8"), 120_000
    ).hex()
    return f"pbkdf2_sha256${sal_hex}${derivado}"


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    try:
        alg, sal_hex, _ = hash_guardado.split("$", 2)
        if alg != "pbkdf2_sha256":
            return False
        esperado = generar_hash_contrasena(contrasena, sal=sal_hex)
        return hmac.compare_digest(esperado, hash_guardado)
    except Exception:
        return False


# =============================================================================
# MODELOS PYDANTIC (API REST)
# =============================================================================

class RegistroInput(BaseModel):
    nombre: str
    correo: str
    contrasena: str
    rol: str


class LoginInput(BaseModel):
    correo: str
    contrasena: str


class ProductoInput(BaseModel):
    id_categoria: int
    id_artista: Optional[int] = None
    id_genero: Optional[int] = None
    nombre: str
    descripcion: Optional[str] = None
    precio: float
    stock: int
    condicion: str
    es_edicion_limitada: bool = False
    descripcion_estado: Optional[str] = None
    imagen_url: Optional[str] = None


class ProductoUpdateInput(BaseModel):
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    precio: Optional[float] = None
    stock: Optional[int] = None
    condicion: Optional[str] = None
    es_edicion_limitada: Optional[bool] = None
    descripcion_estado: Optional[str] = None
    imagen_url: Optional[str] = None


class CarritoItemInput(BaseModel):
    id_producto: int
    cantidad: int = 1


class PedidoConfirmacionInput(BaseModel):
    direccion_envio: str = "Av. Juarez 976, Col. Centro, Guadalajara, Jalisco"


class ModeracionInput(BaseModel):
    accion: str = "SUSPENDER"
    motivo: str


class CatalogoSimpleInput(BaseModel):
    nombre: Optional[str] = None
    nombre_artistico: Optional[str] = None
    agencia: Optional[str] = None
    descripcion: Optional[str] = None


# =============================================================================
# PLANTILLA BASE SERVIDOR JINJA2 (Equivalente a Thymeleaf en Python - Fase 8)
# =============================================================================

jinja_env = Environment(loader=BaseLoader(), autoescape=True)

PLANTILLA_BASE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Marketplace K-pop | Ingeniería de Software UdeG</title>
    <style>
        :root {
            --bg: #f8f7fc;
            --surface: #ffffff;
            --primary: #6d28d9;
            --primary-dark: #4c1d95;
            --text: #1f2937;
            --muted: #6b7280;
            --border: #e5e7eb;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', system-ui, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }
        header { background: #1e1b4b; color: #fff; padding: 1rem 2rem; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
        header .brand { font-size: 1.25rem; font-weight: 700; color: #fff; text-decoration: none; }
        header nav { display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap; }
        header nav a { color: #e0e7ff; text-decoration: none; font-size: 0.9rem; padding: 0.35rem 0.7rem; border-radius: 6px; }
        header nav a:hover { background: rgba(255,255,255,0.14); color: #fff; }
        .container { max-width: 1180px; margin: 1.5rem auto; padding: 0 1.25rem; }
        .card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 1.25rem; margin-bottom: 1.25rem; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(265px, 1fr)); gap: 1.25rem; }
        .prod-img { width: 100%; height: 185px; object-fit: cover; border-radius: 8px; margin-bottom: 0.75rem; background: #ede9fe; }
        .prod-img-placeholder { width: 100%; height: 185px; border-radius: 8px; margin-bottom: 0.75rem; background: linear-gradient(135deg, #ede9fe, #fce7f3); display: flex; align-items: center; justify-content: center; font-size: 2.5rem; }
        .badge { display: inline-block; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600; margin-right: 0.3rem; }
        .badge-nuevo { background: #dbeafe; color: #1e40af; }
        .badge-como_nuevo { background: #e0e7ff; color: #3730a3; }
        .badge-usado { background: #fef3c7; color: #92400e; }
        .badge-limitada { background: #fce7f3; color: #9d174d; }
        .badge-disp { background: #d1fae5; color: #065f46; }
        .badge-poco { background: #ffedd5; color: #9a3412; }
        .badge-agotado { background: #fee2e2; color: #991b1b; }
        .btn { display: inline-block; background: var(--primary); color: #fff; border: none; padding: 0.55rem 1rem; border-radius: 8px; cursor: pointer; text-decoration: none; font-size: 0.9rem; font-weight: 600; }
        .btn:hover { background: var(--primary-dark); }
        .btn-sm { padding: 0.35rem 0.65rem; font-size: 0.82rem; }
        .btn-danger { background: #dc2626; }
        .btn-danger:hover { background: #b91c1c; }
        .btn-success { background: #059669; }
        .btn-success:hover { background: #047857; }
        .btn-outline { background: transparent; border: 1px solid var(--primary); color: var(--primary); }
        input, select, textarea { width: 100%; padding: 0.5rem 0.65rem; border: 1px solid var(--border); border-radius: 8px; margin-top: 0.25rem; margin-bottom: 0.75rem; font-size: 0.9rem; }
        label { font-size: 0.85rem; font-weight: 600; color: #374151; }
        table { width: 100%; border-collapse: collapse; margin-top: 0.75rem; }
        th, td { text-align: left; padding: 0.65rem; border-bottom: 1px solid var(--border); font-size: 0.88rem; vertical-align: middle; }
        th { background: #f3f4f6; font-weight: 600; }
        .alert { padding: 0.75rem 1rem; border-radius: 8px; margin-bottom: 1rem; background: #ede9fe; color: #5b21b6; font-weight: 500; }
        .alert-err { background: #fee2e2; color: #991b1b; }
        .alert-ok { background: #d1fae5; color: #065f46; }
        .two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 1.25rem; }
    </style>
</head>
<body>
<header>
    <a class="brand" href="/">🎵 K-POP MARKETPLACE</a>
    <nav>
        <a href="/">Catálogo</a>
        {% if usuario %}
            {% if usuario.rol == 'COMPRADOR' %}
                <a href="/carrito">Carrito</a>
                <a href="/mis-pedidos">Mis Pedidos</a>
            {% elif usuario.rol == 'VENDEDOR' %}
                <a href="/vendedor/panel">Mis Publicaciones y Ventas</a>
            {% elif usuario.rol == 'ADMINISTRADOR' %}
                <a href="/admin/panel">Moderación y Catálogos</a>
            {% endif %}
            <span style="font-size:0.85rem; color:#c7d2fe;">👤 {{ usuario.nombre }} ({{ usuario.rol }})</span>
            <a href="/logout" style="background:#dc2626; color:#fff;">Cerrar Sesión</a>
        {% else %}
            <a href="/login">Iniciar Sesión</a>
            <a href="/registro">Registrarse</a>
        {% endif %}
    </nav>
</header>
<div class="container">
    {% if error %}
        <div class="alert alert-err">{{ error }}</div>
    {% endif %}
    {% if mensaje %}
        <div class="alert alert-ok">{{ mensaje }}</div>
    {% endif %}
    {{ contenido | safe }}
</div>
</body>
</html>
"""


def render_html(
    contenido: str,
    usuario: Optional[Dict[str, Any]] = None,
    mensaje: Optional[str] = None,
    error: Optional[str] = None,
) -> HTMLResponse:
    tmpl = jinja_env.from_string(PLANTILLA_BASE)
    html = tmpl.render(contenido=contenido, usuario=usuario, mensaje=mensaje, error=error)
    return HTMLResponse(content=html)


# =============================================================================
# FACTORY DE APLICACION POR FASES (Fases 1 a 8)
# =============================================================================

def crear_app(db_path: str = ":memory:", poblar_datos_iniciales: bool = True) -> FastAPI:
    app = FastAPI(
        title="Marketplace K-pop API & Server Views",
        description="Proyecto de Ingenieria de Software UdeG - Fases 0 a 9 en Python + Jinja2 + SQL",
        version="1.0.0",
    )

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    app.state.conn = conn

    # -------------------------------------------------------------------------
    # FASE 1: Esquema SQL y Semilla de Datos Iniciales
    # -------------------------------------------------------------------------
    def inicializar_esquema_y_datos():
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS configuracion_sistema (
                clave VARCHAR(50) PRIMARY KEY,
                valor VARCHAR(100) NOT NULL,
                descripcion TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS usuario (
                id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre VARCHAR(100) NOT NULL,
                correo VARCHAR(150) NOT NULL UNIQUE,
                contrasena_hash VARCHAR(255) NOT NULL,
                rol VARCHAR(20) NOT NULL CHECK (rol IN ('COMPRADOR', 'VENDEDOR', 'ADMINISTRADOR')),
                estado VARCHAR(20) NOT NULL DEFAULT 'ACTIVO' CHECK (estado IN ('ACTIVO', 'SUSPENDIDO')),
                fecha_registro TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS categoria (
                id_categoria INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre VARCHAR(80) NOT NULL UNIQUE,
                descripcion TEXT,
                activa INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS artista (
                id_artista INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_artistico VARCHAR(100) NOT NULL UNIQUE,
                agencia VARCHAR(100),
                descripcion TEXT,
                activo INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS genero (
                id_genero INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre VARCHAR(80) NOT NULL UNIQUE,
                descripcion TEXT,
                activo INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS producto (
                id_producto INTEGER PRIMARY KEY AUTOINCREMENT,
                id_vendedor INTEGER NOT NULL REFERENCES usuario(id_usuario),
                id_categoria INTEGER NOT NULL REFERENCES categoria(id_categoria),
                id_artista INTEGER REFERENCES artista(id_artista),
                id_genero INTEGER REFERENCES genero(id_genero),
                nombre VARCHAR(150) NOT NULL,
                descripcion TEXT,
                precio NUMERIC(10,2) NOT NULL CHECK (precio >= 0),
                stock INTEGER NOT NULL CHECK (stock >= 0),
                condicion VARCHAR(20) NOT NULL CHECK (condicion IN ('NUEVO', 'COMO_NUEVO', 'USADO')),
                es_edicion_limitada INTEGER NOT NULL DEFAULT 0,
                descripcion_estado TEXT,
                imagen_url TEXT,
                estado_publicacion VARCHAR(20) NOT NULL DEFAULT 'PUBLICADA'
                    CHECK (estado_publicacion IN ('PUBLICADA', 'SUSPENDIDA', 'INACTIVA')),
                fecha_publicacion TEXT NOT NULL,
                CHECK (
                    condicion <> 'USADO'
                    OR (descripcion_estado IS NOT NULL AND length(trim(descripcion_estado)) > 0)
                )
            );

            CREATE TABLE IF NOT EXISTS carrito (
                id_carrito INTEGER PRIMARY KEY AUTOINCREMENT,
                id_comprador INTEGER NOT NULL REFERENCES usuario(id_usuario),
                fecha_creacion TEXT NOT NULL,
                estado VARCHAR(20) NOT NULL DEFAULT 'ACTIVO'
                    CHECK (estado IN ('ACTIVO', 'CONVERTIDO', 'ABANDONADO'))
            );

            CREATE TABLE IF NOT EXISTS detalle_carrito (
                id_detalle_carrito INTEGER PRIMARY KEY AUTOINCREMENT,
                id_carrito INTEGER NOT NULL REFERENCES carrito(id_carrito) ON DELETE CASCADE,
                id_producto INTEGER NOT NULL REFERENCES producto(id_producto),
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                precio_unitario NUMERIC(10,2) NOT NULL CHECK (precio_unitario >= 0),
                UNIQUE (id_carrito, id_producto)
            );

            CREATE TABLE IF NOT EXISTS pedido (
                id_pedido INTEGER PRIMARY KEY AUTOINCREMENT,
                id_comprador INTEGER NOT NULL REFERENCES usuario(id_usuario),
                fecha_pedido TEXT NOT NULL,
                direccion_envio VARCHAR(250) NOT NULL,
                tipo_pago VARCHAR(50) NOT NULL DEFAULT 'SIMULADO',
                total NUMERIC(10,2) NOT NULL CHECK (total >= 0),
                estado VARCHAR(20) NOT NULL DEFAULT 'CONFIRMADO'
                    CHECK (estado IN ('CONFIRMADO', 'CANCELADO', 'COMPLETADO'))
            );

            CREATE TABLE IF NOT EXISTS detalle_pedido (
                id_detalle_pedido INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pedido INTEGER NOT NULL REFERENCES pedido(id_pedido) ON DELETE CASCADE,
                id_producto INTEGER NOT NULL REFERENCES producto(id_producto),
                id_vendedor INTEGER NOT NULL REFERENCES usuario(id_usuario),
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                precio_unitario NUMERIC(10,2) NOT NULL CHECK (precio_unitario >= 0),
                subtotal NUMERIC(10,2) NOT NULL CHECK (subtotal >= 0)
            );

            CREATE TABLE IF NOT EXISTS moderacion_log (
                id_moderacion INTEGER PRIMARY KEY AUTOINCREMENT,
                id_administrador INTEGER NOT NULL REFERENCES usuario(id_usuario),
                tipo_objetivo VARCHAR(20) NOT NULL CHECK (tipo_objetivo IN ('USUARIO', 'PRODUCTO')),
                id_objetivo INTEGER NOT NULL,
                accion VARCHAR(20) NOT NULL CHECK (accion IN ('SUSPENDER', 'REACTIVAR')),
                motivo TEXT NOT NULL CHECK (length(trim(motivo)) > 0),
                fecha_accion TEXT NOT NULL
            );
            """
        )
        conn.commit()

        if not poblar_datos_iniciales:
            return

        if cur.execute("SELECT COUNT(*) FROM configuracion_sistema").fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO configuracion_sistema (clave, valor, descripcion) VALUES (?, ?, ?)",
                ("umbral_poco_stock", "5", "Umbral configurable para marcar Poco stock"),
            )

        if cur.execute("SELECT COUNT(*) FROM categoria").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO categoria (nombre, descripcion) VALUES (?, ?)",
                [
                    ("Albumes", "Discos fisicos, mini albumes y box sets"),
                    ("Lightsticks", "Barras de luz oficiales con Bluetooth"),
                    ("Photocards", "Tarjetas coleccionables de album y preventa"),
                    ("Accesorios", "Llaveros, peluches, binders y sleeves"),
                    ("Mercancia Oficial", "Articulos oficiales de gira y fankits"),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM artista").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO artista (nombre_artistico, agencia) VALUES (?, ?)",
                [
                    ("BTS", "BIGHIT MUSIC"),
                    ("BLACKPINK", "YG Entertainment"),
                    ("Stray Kids", "JYP Entertainment"),
                    ("TWICE", "JYP Entertainment"),
                    ("NewJeans", "ADOR"),
                    ("SEVENTEEN", "PLEDIS Entertainment"),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM genero").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO genero (nombre, descripcion) VALUES (?, ?)",
                [
                    ("K-Pop Dance", "Pop coreano orientado a coreografia"),
                    ("K-Hip Hop / Trap", "Rap, EDM y beats intensos"),
                    ("K-R&B / Pop", "Sonido vocal y estilo Y2K"),
                    ("Balada / Pop Acustico", "Lanzamientos vocales y OSTs"),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] == 0:
            ahora = datetime.now(timezone.utc).isoformat()
            hash_demo = generar_hash_contrasena("Kpop2026!")
            cur.executemany(
                """
                INSERT INTO usuario (id_usuario, nombre, correo, contrasena_hash, rol, estado, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (1, "Giovanna Ramos (Admin)", "admin@kpopmarket.mx", hash_demo, "ADMINISTRADOR", "ACTIVO", ahora),
                    (2, "Ricardo Wenceslao (Vendedor)", "vendedor.seoul@kpopmarket.mx", hash_demo, "VENDEDOR", "ACTIVO", ahora),
                    (3, "Hallyu Store GDL (Vendedor)", "hallyu.gdl@kpopmarket.mx", hash_demo, "VENDEDOR", "ACTIVO", ahora),
                    (4, "Ricardo Alfonso (Comprador)", "comprador.alfonso@kpopmarket.mx", hash_demo, "COMPRADOR", "ACTIVO", ahora),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM producto").fetchone()[0] == 0:
            ahora = datetime.now(timezone.utc).isoformat()
            cur.executemany(
                """
                INSERT INTO producto (
                    id_producto, id_vendedor, id_categoria, id_artista, id_genero,
                    nombre, descripcion, precio, stock,
                    condicion, es_edicion_limitada, descripcion_estado, imagen_url, estado_publicacion, fecha_publicacion
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        1, 2, 1, 3, 2,
                        "Album 5-STAR (Digipack Ver.) - Stray Kids",
                        "Incluye CD, photobook de 24 paginas y photocard aleatoria sellada.",
                        420.00, 12, "NUEVO", 0, None,
                        "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=600&q=80",
                        "PUBLICADA", ahora,
                    ),
                    (
                        2, 2, 2, 1, 1,
                        "Official Lightstick ARMY Bomb Map of the Soul SE",
                        "Lightstick oficial con Bluetooth y set de 7 photocards.",
                        1350.00, 3, "NUEVO", 1, None,
                        "https://images.unsplash.com/photo-1470225620780-dba8ba36b745?auto=format&fit=crop&w=600&q=80",
                        "PUBLICADA", ahora,
                    ),
                    (
                        3, 3, 3, 5, 3,
                        "Photocard Hanni Get Up (WeVerse POB)",
                        "Photocard oficial de preventa en funda y toploader rigido.",
                        380.00, 2, "COMO_NUEVO", 1,
                        "Conservada en binder desde su apertura.",
                        "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?auto=format&fit=crop&w=600&q=80",
                        "PUBLICADA", ahora,
                    ),
                    (
                        4, 3, 1, 2, 1,
                        "The Album (Limited Vinyl LP) - BLACKPINK",
                        "Edicion numerada de coleccion en vinilo rosa translucido.",
                        1890.00, 1, "USADO", 1,
                        "Pieza unica. El vinilo no tiene rayones; caja exterior con leve desgaste en esquina.",
                        "https://images.unsplash.com/photo-1539375665275-f9de415ef9ac?auto=format&fit=crop&w=600&q=80",
                        "PUBLICADA", ahora,
                    ),
                ],
            )
        conn.commit()

    inicializar_esquema_y_datos()

    # -------------------------------------------------------------------------
    # Utilidades de Dominio (Disponibilidad, Umbral y Autenticacion)
    # -------------------------------------------------------------------------
    def obtener_umbral_poco_stock() -> int:
        fila = conn.execute(
            "SELECT valor FROM configuracion_sistema WHERE clave = 'umbral_poco_stock'"
        ).fetchone()
        if fila and str(fila["valor"]).isdigit():
            return int(fila["valor"])
        return 5

    def calcular_disponibilidad(stock: int, umbral: Optional[int] = None) -> str:
        u = umbral if umbral is not None else obtener_umbral_poco_stock()
        if stock <= 0:
            return "Agotado"
        if stock <= u:
            return "Poco stock"
        return "Disponible"

    def fila_producto_a_dict(row: sqlite3.Row, umbral: int) -> Dict[str, Any]:
        stock = int(row["stock"])
        return {
            "id_producto": row["id_producto"],
            "id_vendedor": row["id_vendedor"],
            "nombre_vendedor": row["nombre_vendedor"],
            "id_categoria": row["id_categoria"],
            "nombre_categoria": row["nombre_categoria"],
            "id_artista": row["id_artista"],
            "nombre_artista": row["nombre_artista"],
            "id_genero": row["id_genero"],
            "nombre_genero": row["nombre_genero"],
            "nombre": row["nombre"],
            "descripcion": row["descripcion"],
            "precio": float(row["precio"]),
            "stock": stock,
            "condicion": row["condicion"],
            "es_edicion_limitada": bool(row["es_edicion_limitada"]),
            "descripcion_estado": row["descripcion_estado"],
            "imagen_url": row["imagen_url"],
            "estado_publicacion": row["estado_publicacion"],
            "disponibilidad": calcular_disponibilidad(stock, umbral),
        }

    def obtener_usuario_desde_request(request: Request) -> Optional[Dict[str, Any]]:
        uid_str = request.headers.get("X-User-Id") or request.cookies.get("kpop_uid")
        if not uid_str or not str(uid_str).isdigit():
            return None
        fila = conn.execute(
            "SELECT * FROM usuario WHERE id_usuario = ?", (int(uid_str),)
        ).fetchone()
        return dict(fila) if fila else None

    def exigir_rol(*roles_permitidos: str):
        def dependencia(request: Request) -> Dict[str, Any]:
            usuario = obtener_usuario_desde_request(request)
            if not usuario:
                raise HTTPException(status_code=401, detail="Autenticacion requerida")
            if usuario["estado"] == "SUSPENDIDO":
                raise HTTPException(status_code=403, detail="Cuenta suspendida por moderacion")
            if usuario["rol"] not in roles_permitidos:
                raise HTTPException(
                    status_code=403,
                    detail=f"Acceso denegado para el rol {usuario['rol']}. Se requiere: {', '.join(roles_permitidos)}",
                )
            return usuario
        return dependencia

    # =========================================================================
    # FASE 2: AUTENTICACION Y ROLES (/api/auth/registro, /api/auth/login)
    # =========================================================================

    @app.post("/api/auth/registro", status_code=201)
    def api_registro(datos: RegistroInput):
        nombre = datos.nombre.strip()
        correo = datos.correo.strip().lower()
        rol = datos.rol.strip().upper()

        if not nombre or not correo or not datos.contrasena:
            raise HTTPException(status_code=400, detail="Nombre, correo y contrasena obligatorios")
        if rol not in ROLES_REGISTRO:
            raise HTTPException(
                status_code=400,
                detail="Solo puedes registrarte con el rol COMPRADOR o VENDEDOR",
            )
        existente = conn.execute("SELECT 1 FROM usuario WHERE correo = ?", (correo,)).fetchone()
        if existente:
            raise HTTPException(status_code=409, detail="El correo ya esta registrado")

        ahora = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO usuario (nombre, correo, contrasena_hash, rol, estado, fecha_registro)
            VALUES (?, ?, ?, ?, 'ACTIVO', ?)
            """,
            (nombre, correo, generar_hash_contrasena(datos.contrasena), rol, ahora),
        )
        conn.commit()
        return {
            "mensaje": "Usuario registrado correctamente",
            "id_usuario": cur.lastrowid,
            "nombre": nombre,
            "correo": correo,
            "rol": rol,
        }

    @app.post("/api/auth/login")
    def api_login(datos: LoginInput):
        correo = datos.correo.strip().lower()
        fila = conn.execute("SELECT * FROM usuario WHERE correo = ?", (correo,)).fetchone()
        if not fila or not verificar_contrasena(datos.contrasena, fila["contrasena_hash"]):
            raise HTTPException(status_code=401, detail="Credenciales invalidas")

        if fila["estado"] == "SUSPENDIDO":
            raise HTTPException(
                status_code=403,
                detail="Acceso denegado: tu cuenta ha sido suspendida por un administrador",
            )

        return {
            "mensaje": "Inicio de sesion exitoso",
            "token": f"jwt-kpop-{fila['id_usuario']}-{fila['rol']}",
            "usuario": {
                "id_usuario": fila["id_usuario"],
                "nombre": fila["nombre"],
                "correo": fila["correo"],
                "rol": fila["rol"],
                "estado": fila["estado"],
            },
        }

    # =========================================================================
    # FASE 3: CATALOGO Y FILTROS (/api/productos, /api/categorias...)
    # =========================================================================

    def ejecutar_consulta_catalogo(
        q: Optional[str] = None,
        categoria: Optional[int] = None,
        artista: Optional[int] = None,
        genero: Optional[int] = None,
        condicion: Optional[str] = None,
        edicionLimitada: Optional[bool] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT p.*,
                   u.nombre AS nombre_vendedor,
                   c.nombre AS nombre_categoria,
                   a.nombre_artistico AS nombre_artista,
                   g.nombre AS nombre_genero
            FROM producto p
            JOIN usuario u ON u.id_usuario = p.id_vendedor
            JOIN categoria c ON c.id_categoria = p.id_categoria
            LEFT JOIN artista a ON a.id_artista = p.id_artista
            LEFT JOIN genero g ON g.id_genero = p.id_genero
            WHERE p.estado_publicacion = 'PUBLICADA'
        """
        params: List[Any] = []

        if q and q.strip():
            patron = f"%{q.strip()}%"
            sql += " AND (p.nombre LIKE ? OR p.descripcion LIKE ?)"
            params.extend([patron, patron])

        if categoria is not None:
            sql += " AND p.id_categoria = ?"
            params.append(categoria)

        if artista is not None:
            sql += " AND p.id_artista = ?"
            params.append(artista)

        if genero is not None:
            sql += " AND p.id_genero = ?"
            params.append(genero)

        if condicion and condicion.strip():
            lista_cond = [c.strip().upper() for c in condicion.split(",") if c.strip()]
            if lista_cond:
                placeholders = ",".join("?" for _ in lista_cond)
                sql += f" AND p.condicion IN ({placeholders})"
                params.extend(lista_cond)

        if edicionLimitada is not None:
            sql += " AND p.es_edicion_limitada = ?"
            params.append(1 if edicionLimitada else 0)

        sql += " ORDER BY p.id_producto ASC"
        filas = conn.execute(sql, params).fetchall()
        umbral = obtener_umbral_poco_stock()
        return [fila_producto_a_dict(r, umbral) for r in filas]

    @app.get("/api/productos")
    def api_listar_productos(
        q: Optional[str] = None,
        categoria: Optional[int] = None,
        artista: Optional[int] = None,
        genero: Optional[int] = None,
        condicion: Optional[str] = None,
        edicionLimitada: Optional[bool] = None,
    ):
        return ejecutar_consulta_catalogo(q, categoria, artista, genero, condicion, edicionLimitada)

    @app.get("/api/productos/{id_producto}")
    def api_detalle_producto(id_producto: int):
        fila = conn.execute(
            """
            SELECT p.*,
                   u.nombre AS nombre_vendedor,
                   c.nombre AS nombre_categoria,
                   a.nombre_artistico AS nombre_artista,
                   g.nombre AS nombre_genero
            FROM producto p
            JOIN usuario u ON u.id_usuario = p.id_vendedor
            JOIN categoria c ON c.id_categoria = p.id_categoria
            LEFT JOIN artista a ON a.id_artista = p.id_artista
            LEFT JOIN genero g ON g.id_genero = p.id_genero
            WHERE p.id_producto = ? AND p.estado_publicacion = 'PUBLICADA'
            """,
            (id_producto,),
        ).fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Producto no encontrado o no publicado")
        return fila_producto_a_dict(fila, obtener_umbral_poco_stock())

    @app.get("/api/categorias")
    def api_listar_categorias():
        filas = conn.execute("SELECT id_categoria, nombre, descripcion FROM categoria WHERE activa = 1").fetchall()
        return [dict(r) for r in filas]

    @app.get("/api/artistas")
    def api_listar_artistas():
        filas = conn.execute("SELECT id_artista, nombre_artistico, agencia FROM artista WHERE activo = 1").fetchall()
        return [dict(r) for r in filas]

    @app.get("/api/generos")
    def api_listar_generos():
        filas = conn.execute("SELECT id_genero, nombre, descripcion FROM genero WHERE activo = 1").fetchall()
        return [dict(r) for r in filas]

    # =========================================================================
    # FASE 4: PUBLICACIONES DEL VENDEDOR (/api/vendedor/...)
    # =========================================================================

    @app.get("/api/vendedor/productos")
    def api_vendedor_listar_productos(vendedor: Dict[str, Any] = Depends(exigir_rol("VENDEDOR"))):
        filas = conn.execute(
            """
            SELECT p.*,
                   u.nombre AS nombre_vendedor,
                   c.nombre AS nombre_categoria,
                   a.nombre_artistico AS nombre_artista,
                   g.nombre AS nombre_genero
            FROM producto p
            JOIN usuario u ON u.id_usuario = p.id_vendedor
            JOIN categoria c ON c.id_categoria = p.id_categoria
            LEFT JOIN artista a ON a.id_artista = p.id_artista
            LEFT JOIN genero g ON g.id_genero = p.id_genero
            WHERE p.id_vendedor = ?
            ORDER BY p.id_producto DESC
            """,
            (vendedor["id_usuario"],),
        ).fetchall()
        umbral = obtener_umbral_poco_stock()
        return [fila_producto_a_dict(r, umbral) for r in filas]

    @app.post("/api/vendedor/productos", status_code=201)
    def api_vendedor_crear_producto(
        datos: ProductoInput,
        vendedor: Dict[str, Any] = Depends(exigir_rol("VENDEDOR")),
    ):
        condicion = datos.condicion.strip().upper()
        if condicion not in CONDICIONES_VALIDAS:
            raise HTTPException(status_code=400, detail="Condicion invalida: use NUEVO, COMO_NUEVO o USADO")

        desc_estado = (datos.descripcion_estado or "").strip()
        if condicion == "USADO" and not desc_estado:
            raise HTTPException(
                status_code=400,
                detail="La descripcion del estado es obligatoria cuando el producto es USADO",
            )
        if datos.precio < 0 or datos.stock < 0:
            raise HTTPException(status_code=400, detail="El precio y el stock no pueden ser negativos")

        ahora = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO producto (
                id_vendedor, id_categoria, id_artista, id_genero,
                nombre, descripcion, precio, stock,
                condicion, es_edicion_limitada, descripcion_estado, imagen_url,
                estado_publicacion, fecha_publicacion
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PUBLICADA', ?)
            """,
            (
                vendedor["id_usuario"],
                datos.id_categoria,
                datos.id_artista,
                datos.id_genero,
                datos.nombre.strip(),
                datos.descripcion,
                datos.precio,
                datos.stock,
                condicion,
                1 if datos.es_edicion_limitada else 0,
                desc_estado or None,
                (datos.imagen_url or "").strip() or None,
                ahora,
            ),
        )
        conn.commit()
        return api_detalle_producto(cur.lastrowid)

    @app.put("/api/vendedor/productos/{id_producto}")
    def api_vendedor_editar_producto(
        id_producto: int,
        datos: ProductoUpdateInput,
        vendedor: Dict[str, Any] = Depends(exigir_rol("VENDEDOR")),
    ):
        actual = conn.execute("SELECT * FROM producto WHERE id_producto = ?", (id_producto,)).fetchone()
        if not actual:
            raise HTTPException(status_code=404, detail="Producto no encontrado")

        if actual["id_vendedor"] != vendedor["id_usuario"]:
            raise HTTPException(
                status_code=403,
                detail="Acceso denegado: no puedes editar publicaciones de otro vendedor",
            )

        nueva_condicion = (datos.condicion or actual["condicion"]).strip().upper()
        nueva_desc_estado = (
            datos.descripcion_estado if datos.descripcion_estado is not None else actual["descripcion_estado"]
        )
        if nueva_condicion == "USADO" and not (nueva_desc_estado or "").strip():
            raise HTTPException(
                status_code=400,
                detail="La descripcion del estado es obligatoria cuando la condicion es USADO",
            )

        nuevo_nombre = datos.nombre.strip() if datos.nombre else actual["nombre"]
        nueva_desc = datos.descripcion if datos.descripcion is not None else actual["descripcion"]
        nuevo_precio = datos.precio if datos.precio is not None else float(actual["precio"])
        nuevo_stock = datos.stock if datos.stock is not None else int(actual["stock"])
        nueva_limitada = (
            (1 if datos.es_edicion_limitada else 0)
            if datos.es_edicion_limitada is not None
            else actual["es_edicion_limitada"]
        )
        nueva_imagen = (
            (datos.imagen_url.strip() or None)
            if datos.imagen_url is not None
            else actual["imagen_url"]
        )

        if nuevo_precio < 0 or nuevo_stock < 0:
            raise HTTPException(status_code=400, detail="Precio y stock deben ser mayores o iguales a 0")

        conn.execute(
            """
            UPDATE producto
            SET nombre = ?, descripcion = ?, precio = ?, stock = ?,
                condicion = ?, es_edicion_limitada = ?, descripcion_estado = ?, imagen_url = ?
            WHERE id_producto = ?
            """,
            (
                nuevo_nombre,
                nueva_desc,
                nuevo_precio,
                nuevo_stock,
                nueva_condicion,
                nueva_limitada,
                (nueva_desc_estado or "").strip() or None,
                nueva_imagen,
                id_producto,
            ),
        )
        conn.commit()
        return api_detalle_producto(id_producto)

    @app.delete("/api/vendedor/productos/{id_producto}")
    def api_vendedor_baja_producto(
        id_producto: int,
        vendedor: Dict[str, Any] = Depends(exigir_rol("VENDEDOR")),
    ):
        actual = conn.execute("SELECT * FROM producto WHERE id_producto = ?", (id_producto,)).fetchone()
        if not actual:
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        if actual["id_vendedor"] != vendedor["id_usuario"]:
            raise HTTPException(
                status_code=403,
                detail="Acceso denegado: no puedes dar de baja publicaciones de otro vendedor",
            )
        conn.execute(
            "UPDATE producto SET estado_publicacion = 'INACTIVA' WHERE id_producto = ?",
            (id_producto,),
        )
        conn.commit()
        return {"mensaje": "Producto dado de baja logicamente", "id_producto": id_producto, "estado_publicacion": "INACTIVA"}

    @app.get("/api/vendedor/ventas")
    def api_vendedor_ventas(vendedor: Dict[str, Any] = Depends(exigir_rol("VENDEDOR"))):
        filas = conn.execute(
            """
            SELECT dp.*, p.nombre AS nombre_producto, ped.fecha_pedido
            FROM detalle_pedido dp
            JOIN producto p ON p.id_producto = dp.id_producto
            JOIN pedido ped ON ped.id_pedido = dp.id_pedido
            WHERE dp.id_vendedor = ?
            ORDER BY dp.id_detalle_pedido DESC
            """,
            (vendedor["id_usuario"],),
        ).fetchall()
        return [
            {
                "id_detalle_pedido": r["id_detalle_pedido"],
                "id_pedido": r["id_pedido"],
                "id_producto": r["id_producto"],
                "nombre_producto": r["nombre_producto"],
                "cantidad": r["cantidad"],
                "precio_unitario": float(r["precio_unitario"]),
                "subtotal": float(r["subtotal"]),
                "fecha_pedido": r["fecha_pedido"],
            }
            for r in filas
        ]

    # =========================================================================
    # FASE 5: CARRITO DE COMPRAS (/api/carrito, /api/carrito/items)
    # =========================================================================

    def obtener_o_crear_carrito(id_comprador: int) -> int:
        fila = conn.execute(
            "SELECT id_carrito FROM carrito WHERE id_comprador = ? AND estado = 'ACTIVO'",
            (id_comprador,),
        ).fetchone()
        if fila:
            return int(fila["id_carrito"])
        cur = conn.execute(
            "INSERT INTO carrito (id_comprador, fecha_creacion, estado) VALUES (?, ?, 'ACTIVO')",
            (id_comprador, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        return int(cur.lastrowid)

    def construir_respuesta_carrito(id_carrito: int, id_comprador: int) -> Dict[str, Any]:
        filas = conn.execute(
            """
            SELECT dc.*, p.nombre AS nombre_producto, p.stock AS stock_actual
            FROM detalle_carrito dc
            JOIN producto p ON p.id_producto = dc.id_producto
            WHERE dc.id_carrito = ?
            """,
            (id_carrito,),
        ).fetchall()
        items = []
        total = 0.0
        for r in filas:
            sub = round(float(r["precio_unitario"]) * int(r["cantidad"]), 2)
            total = round(total + sub, 2)
            items.append({
                "id_detalle_carrito": r["id_detalle_carrito"],
                "id_producto": r["id_producto"],
                "nombre_producto": r["nombre_producto"],
                "cantidad": r["cantidad"],
                "precio_unitario": float(r["precio_unitario"]),
                "subtotal": sub,
                "stock_actual": r["stock_actual"],
            })
        return {
            "id_carrito": id_carrito,
            "id_comprador": id_comprador,
            "items": items,
            "total": total,
        }

    @app.get("/api/carrito")
    def api_ver_carrito(comprador: Dict[str, Any] = Depends(exigir_rol("COMPRADOR"))):
        id_carrito = obtener_o_crear_carrito(comprador["id_usuario"])
        return construir_respuesta_carrito(id_carrito, comprador["id_usuario"])

    @app.post("/api/carrito/items")
    def api_agregar_item_carrito(
        datos: CarritoItemInput,
        comprador: Dict[str, Any] = Depends(exigir_rol("COMPRADOR")),
    ):
        if datos.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

        prod = conn.execute(
            "SELECT * FROM producto WHERE id_producto = ?", (datos.id_producto,)
        ).fetchone()
        if not prod or prod["estado_publicacion"] != "PUBLICADA":
            raise HTTPException(
                status_code=400,
                detail="El producto no esta publicado o fue suspendido por moderacion",
            )

        id_carrito = obtener_o_crear_carrito(comprador["id_usuario"])
        existente = conn.execute(
            "SELECT * FROM detalle_carrito WHERE id_carrito = ? AND id_producto = ?",
            (id_carrito, datos.id_producto),
        ).fetchone()

        nueva_cant = (int(existente["cantidad"]) + datos.cantidad) if existente else datos.cantidad
        if nueva_cant > int(prod["stock"]):
            raise HTTPException(
                status_code=400,
                detail=f"Stock insuficiente. Disponible: {prod['stock']}",
            )

        if existente:
            conn.execute(
                "UPDATE detalle_carrito SET cantidad = ?, precio_unitario = ? WHERE id_detalle_carrito = ?",
                (nueva_cant, float(prod["precio"]), existente["id_detalle_carrito"]),
            )
        else:
            conn.execute(
                "INSERT INTO detalle_carrito (id_carrito, id_producto, cantidad, precio_unitario) VALUES (?, ?, ?, ?)",
                (id_carrito, datos.id_producto, nueva_cant, float(prod["precio"])),
            )
        conn.commit()
        return construir_respuesta_carrito(id_carrito, comprador["id_usuario"])

    @app.put("/api/carrito/items")
    def api_actualizar_item_carrito(
        datos: CarritoItemInput,
        comprador: Dict[str, Any] = Depends(exigir_rol("COMPRADOR")),
    ):
        if datos.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")
        prod = conn.execute(
            "SELECT * FROM producto WHERE id_producto = ? AND estado_publicacion = 'PUBLICADA'",
            (datos.id_producto,),
        ).fetchone()
        if not prod:
            raise HTTPException(status_code=400, detail="Producto no disponible")
        if datos.cantidad > int(prod["stock"]):
            raise HTTPException(status_code=400, detail="La cantidad supera el stock disponible")

        id_carrito = obtener_o_crear_carrito(comprador["id_usuario"])
        conn.execute(
            "UPDATE detalle_carrito SET cantidad = ?, precio_unitario = ? WHERE id_carrito = ? AND id_producto = ?",
            (datos.cantidad, float(prod["precio"]), id_carrito, datos.id_producto),
        )
        conn.commit()
        return construir_respuesta_carrito(id_carrito, comprador["id_usuario"])

    @app.delete("/api/carrito/items")
    def api_eliminar_item_carrito(
        datos: CarritoItemInput,
        comprador: Dict[str, Any] = Depends(exigir_rol("COMPRADOR")),
    ):
        id_carrito = obtener_o_crear_carrito(comprador["id_usuario"])
        conn.execute(
            "DELETE FROM detalle_carrito WHERE id_carrito = ? AND id_producto = ?",
            (id_carrito, datos.id_producto),
        )
        conn.commit()
        return construir_respuesta_carrito(id_carrito, comprador["id_usuario"])

    # =========================================================================
    # FASE 6: PEDIDOS E INVENTARIO TRANSACCIONAL (/api/pedidos)
    # =========================================================================

    @app.post("/api/pedidos", status_code=201)
    def api_confirmar_pedido(
        datos: PedidoConfirmacionInput,
        comprador: Dict[str, Any] = Depends(exigir_rol("COMPRADOR")),
    ):
        id_carrito = obtener_o_crear_carrito(comprador["id_usuario"])
        items = conn.execute(
            "SELECT * FROM detalle_carrito WHERE id_carrito = ?", (id_carrito,)
        ).fetchall()
        if not items:
            raise HTTPException(status_code=400, detail="El carrito esta vacio")

        try:
            conn.execute("BEGIN IMMEDIATE")
            total_pedido = 0.0
            lineas_pedido = []

            for item in items:
                prod = conn.execute(
                    "SELECT * FROM producto WHERE id_producto = ?",
                    (item["id_producto"],),
                ).fetchone()
                if not prod or prod["estado_publicacion"] != "PUBLICADA":
                    conn.rollback()
                    raise HTTPException(
                        status_code=400,
                        detail=f"El producto {item['id_producto']} ya no esta disponible",
                    )
                if int(item["cantidad"]) > int(prod["stock"]):
                    conn.rollback()
                    raise HTTPException(
                        status_code=400,
                        detail=f"Stock insuficiente para '{prod['nombre']}'. Disponible: {prod['stock']}",
                    )

                conn.execute(
                    "UPDATE producto SET stock = stock - ? WHERE id_producto = ?",
                    (int(item["cantidad"]), prod["id_producto"]),
                )
                precio_congelado = float(prod["precio"])
                subtotal = round(precio_congelado * int(item["cantidad"]), 2)
                total_pedido = round(total_pedido + subtotal, 2)
                lineas_pedido.append({
                    "id_producto": prod["id_producto"],
                    "id_vendedor": prod["id_vendedor"],
                    "cantidad": int(item["cantidad"]),
                    "precio_unitario": precio_congelado,
                    "subtotal": subtotal,
                })

            ahora = datetime.now(timezone.utc).isoformat()
            cur_ped = conn.execute(
                """
                INSERT INTO pedido (id_comprador, fecha_pedido, direccion_envio, tipo_pago, total, estado)
                VALUES (?, ?, ?, 'SIMULADO', ?, 'CONFIRMADO')
                """,
                (comprador["id_usuario"], ahora, datos.direccion_envio.strip(), total_pedido),
            )
            id_pedido = cur_ped.lastrowid

            for l in lineas_pedido:
                conn.execute(
                    """
                    INSERT INTO detalle_pedido (
                        id_pedido, id_producto, id_vendedor, cantidad, precio_unitario, subtotal
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        id_pedido,
                        l["id_producto"],
                        l["id_vendedor"],
                        l["cantidad"],
                        l["precio_unitario"],
                        l["subtotal"],
                    ),
                )

            conn.execute(
                "UPDATE carrito SET estado = 'CONVERTIDO' WHERE id_carrito = ?",
                (id_carrito,),
            )
            conn.commit()
            return {
                "mensaje": "¡Pedido simulado confirmado! No se solicito ni almaceno informacion bancaria.",
                "id_pedido": id_pedido,
                "total": total_pedido,
                "estado": "CONFIRMADO",
                "tipo_pago": "SIMULADO",
                "detalles": lineas_pedido,
            }
        except HTTPException:
            raise
        except Exception as exc:
            conn.rollback()
            raise HTTPException(status_code=500, detail=f"Error transaccional: {str(exc)}")

    @app.get("/api/pedidos/mios")
    def api_mis_pedidos(comprador: Dict[str, Any] = Depends(exigir_rol("COMPRADOR"))):
        pedidos = conn.execute(
            "SELECT * FROM pedido WHERE id_comprador = ? ORDER BY id_pedido DESC",
            (comprador["id_usuario"],),
        ).fetchall()
        resultado = []
        for p in pedidos:
            detalles = conn.execute(
                """
                SELECT dp.*, pr.nombre AS nombre_producto
                FROM detalle_pedido dp
                JOIN producto pr ON pr.id_producto = dp.id_producto
                WHERE dp.id_pedido = ?
                """,
                (p["id_pedido"],),
            ).fetchall()
            resultado.append({
                "id_pedido": p["id_pedido"],
                "fecha_pedido": p["fecha_pedido"],
                "direccion_envio": p["direccion_envio"],
                "tipo_pago": p["tipo_pago"],
                "total": float(p["total"]),
                "estado": p["estado"],
                "detalles": [
                    {
                        "id_producto": d["id_producto"],
                        "nombre_producto": d["nombre_producto"],
                        "id_vendedor": d["id_vendedor"],
                        "cantidad": d["cantidad"],
                        "precio_unitario": float(d["precio_unitario"]),
                        "subtotal": float(d["subtotal"]),
                    }
                    for d in detalles
                ],
            })
        return resultado

    # =========================================================================
    # FASE 7: MODERACION Y ADMINISTRACION (/api/admin/...)
    # =========================================================================

    @app.patch("/api/admin/productos/{id_producto}/suspension")
    def api_admin_suspender_producto(
        id_producto: int,
        datos: ModeracionInput,
        admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR")),
    ):
        motivo = (datos.motivo or "").strip()
        accion = (datos.accion or "SUSPENDER").strip().upper()
        if not motivo:
            raise HTTPException(status_code=400, detail="El motivo de moderacion es obligatorio")
        if accion not in ("SUSPENDER", "REACTIVAR"):
            raise HTTPException(status_code=400, detail="Accion invalida: use SUSPENDER o REACTIVAR")

        prod = conn.execute("SELECT * FROM producto WHERE id_producto = ?", (id_producto,)).fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Producto no encontrado")

        nuevo_estado = "SUSPENDIDA" if accion == "SUSPENDER" else "PUBLICADA"
        ahora = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE producto SET estado_publicacion = ? WHERE id_producto = ?",
            (nuevo_estado, id_producto),
        )
        cur = conn.execute(
            """
            INSERT INTO moderacion_log (id_administrador, tipo_objetivo, id_objetivo, accion, motivo, fecha_accion)
            VALUES (?, 'PRODUCTO', ?, ?, ?, ?)
            """,
            (admin["id_usuario"], id_producto, accion, motivo, ahora),
        )
        conn.commit()
        return {
            "mensaje": f"Producto {id_producto} actualizado a {nuevo_estado}",
            "estado_publicacion": nuevo_estado,
            "id_moderacion": cur.lastrowid,
        }

    @app.patch("/api/admin/usuarios/{id_usuario}/suspension")
    def api_admin_suspender_usuario(
        id_usuario: int,
        datos: ModeracionInput,
        admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR")),
    ):
        motivo = (datos.motivo or "").strip()
        accion = (datos.accion or "SUSPENDER").strip().upper()
        if not motivo:
            raise HTTPException(status_code=400, detail="El motivo de moderacion es obligatorio")
        if accion not in ("SUSPENDER", "REACTIVAR"):
            raise HTTPException(status_code=400, detail="Accion invalida: use SUSPENDER o REACTIVAR")

        usr = conn.execute("SELECT * FROM usuario WHERE id_usuario = ?", (id_usuario,)).fetchone()
        if not usr:
            raise HTTPException(status_code=404, detail="Usuario no encontrado")

        nuevo_estado = "SUSPENDIDO" if accion == "SUSPENDER" else "ACTIVO"
        ahora = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE usuario SET estado = ? WHERE id_usuario = ?",
            (nuevo_estado, id_usuario),
        )
        cur = conn.execute(
            """
            INSERT INTO moderacion_log (id_administrador, tipo_objetivo, id_objetivo, accion, motivo, fecha_accion)
            VALUES (?, 'USUARIO', ?, ?, ?, ?)
            """,
            (admin["id_usuario"], id_usuario, accion, motivo, ahora),
        )
        conn.commit()
        return {
            "mensaje": f"Usuario {id_usuario} actualizado a {nuevo_estado}",
            "estado": nuevo_estado,
            "id_moderacion": cur.lastrowid,
        }

    @app.post("/api/admin/categorias", status_code=201)
    def api_admin_crear_categoria(
        datos: CatalogoSimpleInput,
        admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR")),
    ):
        nombre = (datos.nombre or "").strip()
        if not nombre:
            raise HTTPException(status_code=400, detail="El nombre de la categoria es obligatorio")
        cur = conn.execute(
            "INSERT INTO categoria (nombre, descripcion) VALUES (?, ?)",
            (nombre, datos.descripcion),
        )
        conn.commit()
        return {"id_categoria": cur.lastrowid, "nombre": nombre}

    @app.post("/api/admin/artistas", status_code=201)
    def api_admin_crear_artista(
        datos: CatalogoSimpleInput,
        admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR")),
    ):
        nombre = (datos.nombre_artistico or datos.nombre or "").strip()
        if not nombre:
            raise HTTPException(status_code=400, detail="El nombre artistico es obligatorio")
        cur = conn.execute(
            "INSERT INTO artista (nombre_artistico, agencia, descripcion) VALUES (?, ?, ?)",
            (nombre, datos.agencia, datos.descripcion),
        )
        conn.commit()
        return {"id_artista": cur.lastrowid, "nombre_artistico": nombre}

    @app.post("/api/admin/generos", status_code=201)
    def api_admin_crear_genero(
        datos: CatalogoSimpleInput,
        admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR")),
    ):
        nombre = (datos.nombre or "").strip()
        if not nombre:
            raise HTTPException(status_code=400, detail="El nombre del genero es obligatorio")
        cur = conn.execute(
            "INSERT INTO genero (nombre, descripcion) VALUES (?, ?)",
            (nombre, datos.descripcion),
        )
        conn.commit()
        return {"id_genero": cur.lastrowid, "nombre": nombre}

    @app.get("/api/admin/pedidos")
    def api_admin_pedidos(admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR"))):
        filas = conn.execute(
            """
            SELECT p.*, u.nombre AS nombre_comprador
            FROM pedido p
            JOIN usuario u ON u.id_usuario = p.id_comprador
            ORDER BY p.id_pedido DESC
            """
        ).fetchall()
        return [dict(r) for r in filas]

    @app.get("/api/admin/moderacion-log")
    def api_admin_moderacion_log(admin: Dict[str, Any] = Depends(exigir_rol("ADMINISTRADOR"))):
        filas = conn.execute(
            """
            SELECT m.*, u.nombre AS nombre_administrador
            FROM moderacion_log m
            JOIN usuario u ON u.id_usuario = m.id_administrador
            ORDER BY m.id_moderacion DESC
            """
        ).fetchall()
        return [dict(r) for r in filas]

    # =========================================================================
    # FASE 8: VISTAS HTML COMPLETAS EN EL SERVIDOR (Jinja2 estilo Thymeleaf)
    # =========================================================================

    @app.get("/", response_class=HTMLResponse)
    def vista_catalogo(
        request: Request,
        q: Optional[str] = None,
        categoria: Optional[str] = None,
        artista: Optional[str] = None,
        genero: Optional[str] = None,
        condicion: Optional[str] = None,
        edicionLimitada: Optional[str] = None,
        msg: Optional[str] = None,
        err: Optional[str] = None,
    ):
        cat_id = int(categoria) if (categoria and categoria.isdigit()) else None
        art_id = int(artista) if (artista and artista.isdigit()) else None
        gen_id = int(genero) if (genero and genero.isdigit()) else None
        ed_lim = True if edicionLimitada == "true" else None

        productos = ejecutar_consulta_catalogo(q, cat_id, art_id, gen_id, condicion, ed_lim)
        categorias = api_listar_categorias()
        artistas = api_listar_artistas()
        generos = api_listar_generos()

        tmpl = jinja_env.from_string(
            """
            <div class="card">
                <h2>Catálogo de Productos K-pop</h2>
                <form method="GET" action="/" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(155px, 1fr)); gap:0.75rem; margin-top:0.75rem;">
                    <input type="text" name="q" placeholder="Buscar álbum, photocard..." value="{{ q or '' }}">
                    <select name="categoria">
                        <option value="">Categoría: Todas</option>
                        {% for c in categorias %}
                            <option value="{{ c.id_categoria }}" {% if cat_id == c.id_categoria %}selected{% endif %}>{{ c.nombre }}</option>
                        {% endfor %}
                    </select>
                    <select name="artista">
                        <option value="">Artista: Todos</option>
                        {% for a in artistas %}
                            <option value="{{ a.id_artista }}" {% if art_id == a.id_artista %}selected{% endif %}>{{ a.nombre_artistico }}</option>
                        {% endfor %}
                    </select>
                    <select name="genero">
                        <option value="">Género: Todos</option>
                        {% for g in generos %}
                            <option value="{{ g.id_genero }}" {% if gen_id == g.id_genero %}selected{% endif %}>{{ g.nombre }}</option>
                        {% endfor %}
                    </select>
                    <select name="condicion">
                        <option value="">Condición: Todas</option>
                        <option value="NUEVO" {% if condicion == 'NUEVO' %}selected{% endif %}>Nuevo</option>
                        <option value="COMO_NUEVO" {% if condicion == 'COMO_NUEVO' %}selected{% endif %}>Como nuevo</option>
                        <option value="USADO" {% if condicion == 'USADO' %}selected{% endif %}>Usado</option>
                    </select>
                    <select name="edicionLimitada">
                        <option value="">Edición: Todas</option>
                        <option value="true" {% if ed_lim %}selected{% endif %}>Solo Edición Limitada</option>
                    </select>
                    <button type="submit" class="btn">Filtrar</button>
                </form>
            </div>
            <div class="grid">
                {% for p in productos %}
                    <div class="card">
                        {% if p.imagen_url %}
                            <img class="prod-img" src="{{ p.imagen_url }}" alt="{{ p.nombre }}" onerror="this.style.display='none'">
                        {% else %}
                            <div class="prod-img-placeholder">🎵</div>
                        {% endif %}
                        <div style="margin-bottom:0.5rem;">
                            <span class="badge badge-{{ p.condicion | lower }}">{{ p.condicion.replace('_', ' ') }}</span>
                            {% if p.es_edicion_limitada %}
                                <span class="badge badge-limitada">★ Edición Limitada</span>
                            {% endif %}
                            <span class="badge {% if p.disponibilidad == 'Agotado' %}badge-agotado{% elif p.disponibilidad == 'Poco stock' %}badge-poco{% else %}badge-disp{% endif %}">
                                {{ p.disponibilidad }} ({{ p.stock }})
                            </span>
                        </div>
                        <h3 style="font-size:1.05rem; margin-bottom:0.35rem;">{{ p.nombre }}</h3>
                        <p style="color:var(--muted); font-size:0.85rem;">
                            Artista: <strong>{{ p.nombre_artista or 'General' }}</strong> · {{ p.nombre_categoria }}
                        </p>
                        <p style="font-size:1.2rem; font-weight:700; color:var(--primary); margin:0.6rem 0;">
                            ${{ "%.2f"|format(p.precio) }} MXN
                        </p>
                        <a class="btn" href="/productos/{{ p.id_producto }}">Ver detalle</a>
                    </div>
                {% else %}
                    <div class="card"><p>No se encontraron productos con los filtros seleccionados.</p></div>
                {% endfor %}
            </div>
            """
        )
        cuerpo = tmpl.render(
            productos=productos,
            categorias=categorias,
            artistas=artistas,
            generos=generos,
            q=q,
            cat_id=cat_id,
            art_id=art_id,
            gen_id=gen_id,
            condicion=condicion,
            ed_lim=ed_lim,
        )
        return render_html(cuerpo, obtener_usuario_desde_request(request), mensaje=msg, error=err)

    @app.get("/productos/{id_producto}", response_class=HTMLResponse)
    def vista_detalle(request: Request, id_producto: int, msg: Optional[str] = None, err: Optional[str] = None):
        p = api_detalle_producto(id_producto)
        usuario = obtener_usuario_desde_request(request)
        tmpl = jinja_env.from_string(
            """
            <div class="card" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:1.5rem; align-items:start;">
                <div>
                    {% if p.imagen_url %}
                        <img src="{{ p.imagen_url }}" alt="{{ p.nombre }}" style="width:100%; max-height:380px; object-fit:cover; border-radius:12px;">
                    {% else %}
                        <div class="prod-img-placeholder" style="height:300px;">🎵</div>
                    {% endif %}
                </div>
                <div>
                    <div style="margin-bottom:0.5rem;">
                        <span class="badge badge-{{ p.condicion | lower }}">{{ p.condicion.replace('_', ' ') }}</span>
                        {% if p.es_edicion_limitada %}
                            <span class="badge badge-limitada">★ Edición Limitada</span>
                        {% endif %}
                        <span class="badge {% if p.disponibilidad == 'Agotado' %}badge-agotado{% elif p.disponibilidad == 'Poco stock' %}badge-poco{% else %}badge-disp{% endif %}">
                            {{ p.disponibilidad }} ({{ p.stock }} en stock)
                        </span>
                    </div>
                    <h2>{{ p.nombre }}</h2>
                    <p style="color:var(--muted);">Vendedor: <strong>{{ p.nombre_vendedor }}</strong> · Artista: <strong>{{ p.nombre_artista or 'Varios' }}</strong> · Categoría: {{ p.nombre_categoria }}</p>
                    <p style="margin:0.75rem 0;">{{ p.descripcion or '' }}</p>
                    {% if p.descripcion_estado %}
                        <p style="background:#fef3c7; padding:0.65rem; border-radius:8px; margin-bottom:0.75rem;">
                            <strong>Estado físico reportado por el vendedor:</strong> {{ p.descripcion_estado }}
                        </p>
                    {% endif %}
                    <p style="font-size:1.45rem; font-weight:700; color:var(--primary); margin:0.75rem 0;">
                        ${{ "%.2f"|format(p.precio) }} MXN
                    </p>

                    {% if usuario and usuario.rol == 'COMPRADOR' and p.stock > 0 %}
                        <form method="POST" action="/carrito/agregar" style="display:flex; gap:0.75rem; align-items:center; max-width:360px; margin-bottom:1rem;">
                            <input type="hidden" name="id_producto" value="{{ p.id_producto }}">
                            <input type="number" name="cantidad" value="1" min="1" max="{{ p.stock }}" style="width:90px; margin:0;">
                            <button type="submit" class="btn">Agregar al carrito</button>
                        </form>
                    {% elif not usuario and p.stock > 0 %}
                        <p style="margin-bottom:1rem; font-size:0.9rem; color:var(--muted);">
                            <a href="/login">Inicia sesión como Comprador</a> para agregar este artículo al carrito.
                        </p>
                    {% endif %}

                    <a class="btn btn-outline" href="/">← Volver al catálogo</a>
                </div>
            </div>
            """
        )
        return render_html(tmpl.render(p=p, usuario=usuario), usuario, mensaje=msg, error=err)

    # -------------------------------------------------------------------------
    # Vistas HTML de Autenticacion (/login, /registro, /logout)
    # -------------------------------------------------------------------------

    @app.get("/login", response_class=HTMLResponse)
    def vista_login(request: Request, msg: Optional[str] = None, err: Optional[str] = None):
        tmpl = jinja_env.from_string(
            """
            <div class="card" style="max-width:460px; margin:auto;">
                <h2>Iniciar Sesión</h2>
                <p style="color:var(--muted); font-size:0.85rem; margin:0.5rem 0 1rem;">
                    Cuentas de prueba (contraseña: <code>Kpop2026!</code>):<br>
                    • Comprador: <code>comprador.alfonso@kpopmarket.mx</code><br>
                    • Vendedor: <code>vendedor.seoul@kpopmarket.mx</code><br>
                    • Administrador: <code>admin@kpopmarket.mx</code>
                </p>
                <form method="POST" action="/login">
                    <label>Correo electrónico</label>
                    <input type="email" name="correo" required placeholder="tu@correo.mx">
                    <label>Contraseña</label>
                    <input type="password" name="contrasena" required placeholder="••••••••">
                    <button type="submit" class="btn" style="width:100%;">Entrar</button>
                </form>
            </div>
            """
        )
        return render_html(tmpl.render(), obtener_usuario_desde_request(request), mensaje=msg, error=err)

    @app.post("/login")
    def procesar_login_html(correo: str = Form(...), contrasena: str = Form(...)):
        try:
            res = api_login(LoginInput(correo=correo, contrasena=contrasena))
            uid = res["usuario"]["id_usuario"]
            rol = res["usuario"]["rol"]
            destino = "/"
            if rol == "VENDEDOR":
                destino = "/vendedor/panel"
            elif rol == "ADMINISTRADOR":
                destino = "/admin/panel"
            resp = RedirectResponse(url=destino, status_code=303)
            resp.set_cookie(key="kpop_uid", value=str(uid), httponly=True)
            return resp
        except HTTPException as exc:
            return RedirectResponse(url=f"/login?err={quote_plus(exc.detail)}", status_code=303)

    @app.get("/registro", response_class=HTMLResponse)
    def vista_registro(request: Request, err: Optional[str] = None):
        tmpl = jinja_env.from_string(
            """
            <div class="card" style="max-width:460px; margin:auto;">
                <h2>Registro de Usuario (RF-01)</h2>
                <p style="color:var(--muted); font-size:0.85rem; margin:0.5rem 0 1rem;">
                    Elige tu rol en la plataforma (un usuario tiene un único rol).
                </p>
                <form method="POST" action="/registro">
                    <label>Nombre completo</label>
                    <input type="text" name="nombre" required placeholder="Ej. Sofía Martínez">
                    <label>Correo electrónico</label>
                    <input type="email" name="correo" required placeholder="sofia@kpopmarket.mx">
                    <label>Contraseña</label>
                    <input type="password" name="contrasena" required placeholder="Mínimo 6 caracteres">
                    <label>Rol en la plataforma</label>
                    <select name="rol" required>
                        <option value="COMPRADOR">Comprador (explorar, carrito y comprar)</option>
                        <option value="VENDEDOR">Vendedor (publicar productos y ver ventas)</option>
                    </select>
                    <button type="submit" class="btn" style="width:100%;">Crear cuenta</button>
                </form>
            </div>
            """
        )
        return render_html(tmpl.render(), obtener_usuario_desde_request(request), error=err)

    @app.post("/registro")
    def procesar_registro_html(
        nombre: str = Form(...),
        correo: str = Form(...),
        contrasena: str = Form(...),
        rol: str = Form(...),
    ):
        try:
            api_registro(RegistroInput(nombre=nombre, correo=correo, contrasena=contrasena, rol=rol))
            return RedirectResponse(
                url=f"/login?msg={quote_plus('Cuenta creada correctamente. Ya puedes iniciar sesión.')}",
                status_code=303,
            )
        except HTTPException as exc:
            return RedirectResponse(url=f"/registro?err={quote_plus(exc.detail)}", status_code=303)

    @app.get("/logout")
    def vista_logout():
        resp = RedirectResponse(url="/", status_code=303)
        resp.delete_cookie("kpop_uid")
        return resp

    # -------------------------------------------------------------------------
    # Vistas HTML del Comprador (/carrito, /mis-pedidos)
    # -------------------------------------------------------------------------

    @app.post("/carrito/agregar")
    def html_carrito_agregar(
        request: Request,
        id_producto: int = Form(...),
        cantidad: int = Form(1),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "COMPRADOR":
            return RedirectResponse(url="/login?err=Inicia+sesi%C3%B3n+como+Comprador", status_code=303)
        try:
            api_agregar_item_carrito(CarritoItemInput(id_producto=id_producto, cantidad=cantidad), usuario)
            return RedirectResponse(url="/carrito?msg=Producto+agregado+al+carrito", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/productos/{id_producto}?err={quote_plus(exc.detail)}", status_code=303)

    @app.post("/carrito/actualizar")
    def html_carrito_actualizar(
        request: Request,
        id_producto: int = Form(...),
        cantidad: int = Form(...),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "COMPRADOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            api_actualizar_item_carrito(CarritoItemInput(id_producto=id_producto, cantidad=cantidad), usuario)
            return RedirectResponse(url="/carrito?msg=Cantidad+actualizada", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/carrito?err={quote_plus(exc.detail)}", status_code=303)

    @app.post("/carrito/eliminar")
    def html_carrito_eliminar(request: Request, id_producto: int = Form(...)):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "COMPRADOR":
            return RedirectResponse(url="/login", status_code=303)
        api_eliminar_item_carrito(CarritoItemInput(id_producto=id_producto, cantidad=1), usuario)
        return RedirectResponse(url="/carrito?msg=Art%C3%ADculo+eliminado+del+carrito", status_code=303)

    @app.get("/carrito", response_class=HTMLResponse)
    def vista_carrito(request: Request, msg: Optional[str] = None, err: Optional[str] = None):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "COMPRADOR":
            return RedirectResponse(url="/login?err=Acceso+exclusivo+para+Compradores", status_code=303)

        carrito = api_ver_carrito(usuario)
        tmpl = jinja_env.from_string(
            """
            <div class="card">
                <h2>Carrito de Compras Simulado</h2>
                {% if carrito['items'] %}
                    <table>
                        <thead>
                            <tr>
                                <th>Producto</th>
                                <th>Precio Unitario</th>
                                <th>Cantidad</th>
                                <th>Subtotal</th>
                                <th>Acciones</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for item in carrito['items'] %}
                            <tr>
                                <td>{{ item.nombre_producto }} <br><small style="color:var(--muted);">Stock actual: {{ item.stock_actual }}</small></td>
                                <td>${{ "%.2f"|format(item.precio_unitario) }} MXN</td>
                                <td>
                                    <form method="POST" action="/carrito/actualizar" style="display:flex; gap:0.4rem; align-items:center;">
                                        <input type="hidden" name="id_producto" value="{{ item.id_producto }}">
                                        <input type="number" name="cantidad" value="{{ item.cantidad }}" min="1" max="{{ item.stock_actual }}" style="width:70px; margin:0;">
                                        <button type="submit" class="btn btn-sm">Actualizar</button>
                                    </form>
                                </td>
                                <td><strong>${{ "%.2f"|format(item.subtotal) }} MXN</strong></td>
                                <td>
                                    <form method="POST" action="/carrito/eliminar">
                                        <input type="hidden" name="id_producto" value="{{ item.id_producto }}">
                                        <button type="submit" class="btn btn-sm btn-danger">Quitar</button>
                                    </form>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                    <div style="margin-top:1.25rem; text-align:right; font-size:1.25rem;">
                        Total: <strong style="color:var(--primary);">${{ "%.2f"|format(carrito.total) }} MXN</strong>
                    </div>
                {% else %}
                    <p style="margin-top:0.75rem; color:var(--muted);">Tu carrito está vacío. <a href="/">Explora el catálogo</a>.</p>
                {% endif %}
            </div>

            {% if carrito['items'] %}
            <div class="card" style="max-width:560px;">
                <h3>Confirmar Compra Simulada (RF-06)</h3>
                <p style="color:var(--muted); font-size:0.85rem; margin-bottom:0.75rem;">
                    Simulación académica: no se procesan pagos reales ni se solicitan datos bancarios.
                </p>
                <form method="POST" action="/pedidos/confirmar">
                    <label>Dirección de envío (simulada)</label>
                    <input type="text" name="direccion_envio" required value="Av. Juárez 976, Col. Centro, Guadalajara, Jalisco">
                    <label>Método de pago</label>
                    <input type="text" value="Simulación (sin cobro real)" disabled>
                    <button type="submit" class="btn btn-success">Confirmar Pedido Simulado</button>
                </form>
            </div>
            {% endif %}
            """
        )
        return render_html(tmpl.render(carrito=carrito), usuario, mensaje=msg, error=err)

    @app.post("/pedidos/confirmar")
    def html_confirmar_pedido(request: Request, direccion_envio: str = Form(...)):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "COMPRADOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            res = api_confirmar_pedido(PedidoConfirmacionInput(direccion_envio=direccion_envio), usuario)
            return RedirectResponse(
                url=f"/mis-pedidos?msg={quote_plus('¡Pedido #' + str(res['id_pedido']) + ' confirmado! Stock actualizado sin cobros reales.')}",
                status_code=303,
            )
        except HTTPException as exc:
            return RedirectResponse(url=f"/carrito?err={quote_plus(exc.detail)}", status_code=303)

    @app.get("/mis-pedidos", response_class=HTMLResponse)
    def vista_mis_pedidos(request: Request, msg: Optional[str] = None, err: Optional[str] = None):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "COMPRADOR":
            return RedirectResponse(url="/login?err=Acceso+exclusivo+para+Compradores", status_code=303)

        pedidos = api_mis_pedidos(usuario)
        tmpl = jinja_env.from_string(
            """
            <div class="card">
                <h2>Historial de Mis Pedidos (RF-07)</h2>
                {% for ped in pedidos %}
                    <div class="card" style="margin-top:0.85rem; background:#fafafa;">
                        <div style="display:flex; justify-content:space-between; flex-wrap:wrap;">
                            <strong>Pedido #{{ ped.id_pedido }} ({{ ped.estado }} · {{ ped.tipo_pago }})</strong>
                            <strong style="color:var(--primary);">Total: ${{ "%.2f"|format(ped.total) }} MXN</strong>
                        </div>
                        <p style="font-size:0.85rem; color:var(--muted);">Envío: {{ ped.direccion_envio }}</p>
                        <table>
                            <thead><tr><th>Producto</th><th>Cantidad</th><th>Precio al comprar</th><th>Subtotal</th></tr></thead>
                            <tbody>
                                {% for d in ped.detalles %}
                                <tr>
                                    <td>{{ d.nombre_producto }}</td>
                                    <td>{{ d.cantidad }}</td>
                                    <td>${{ "%.2f"|format(d.precio_unitario) }} MXN</td>
                                    <td>${{ "%.2f"|format(d.subtotal) }} MXN</td>
                                </tr>
                                {% endfor %}
                            </tbody>
                        </table>
                    </div>
                {% else %}
                    <p style="margin-top:0.75rem; color:var(--muted);">Aún no has realizado pedidos simulados.</p>
                {% endfor %}
            </div>
            """
        )
        return render_html(tmpl.render(pedidos=pedidos), usuario, mensaje=msg, error=err)

    # -------------------------------------------------------------------------
    # Vistas HTML del Vendedor (/vendedor/panel)
    # -------------------------------------------------------------------------

    @app.get("/vendedor/panel", response_class=HTMLResponse)
    def vista_panel_vendedor(request: Request, msg: Optional[str] = None, err: Optional[str] = None):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "VENDEDOR":
            return RedirectResponse(url="/login?err=Acceso+exclusivo+para+Vendedores", status_code=303)

        mis_productos = api_vendedor_listar_productos(usuario)
        mis_ventas = api_vendedor_ventas(usuario)
        categorias = api_listar_categorias()
        artistas = api_listar_artistas()
        generos = api_listar_generos()

        tmpl = jinja_env.from_string(
            """
            <div class="two-col">
                <div class="card">
                    <h3>Publicar Nuevo Producto (RF-08)</h3>
                    <form method="POST" action="/vendedor/productos/crear" enctype="multipart/form-data" style="margin-top:0.75rem;">
                        <label>Nombre del producto</label>
                        <input type="text" name="nombre" required placeholder="Ej. Álbum Proof Compact Edition">
                        <label>Descripción</label>
                        <textarea name="descripcion" rows="2" placeholder="Detalles del contenido..."></textarea>
                        <div style="display:grid; grid-template-columns:1fr 1fr; gap:0.5rem;">
                            <div>
                                <label>Categoría</label>
                                <select name="id_categoria" required>
                                    {% for c in categorias %}<option value="{{ c.id_categoria }}">{{ c.nombre }}</option>{% endfor %}
                                </select>
                            </div>
                            <div>
                                <label>Artista</label>
                                <select name="id_artista">
                                    <option value="">(Opcional)</option>
                                    {% for a in artistas %}<option value="{{ a.id_artista }}">{{ a.nombre_artistico }}</option>{% endfor %}
                                </select>
                            </div>
                        </div>
                        <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:0.5rem;">
                            <div>
                                <label>Género</label>
                                <select name="id_genero">
                                    <option value="">(Opcional)</option>
                                    {% for g in generos %}<option value="{{ g.id_genero }}">{{ g.nombre }}</option>{% endfor %}
                                </select>
                            </div>
                            <div>
                                <label>Precio (MXN)</label>
                                <input type="number" step="0.01" min="0" name="precio" required>
                            </div>
                            <div>
                                <label>Stock</label>
                                <input type="number" min="0" name="stock" required value="1">
                            </div>
                        </div>
                        <label>Condición (obligatoria)</label>
                        <select name="condicion" required>
                            <option value="NUEVO">Nuevo</option>
                            <option value="COMO_NUEVO">Como nuevo</option>
                            <option value="USADO">Usado (requiere descripción del estado)</option>
                        </select>
                        <label>Descripción del estado físico (obligatoria si es Usado)</label>
                        <input type="text" name="descripcion_estado" placeholder="Ej. Caja abierta, disco sin rayones...">
                        <label>Foto del producto — Subir imagen desde tu dispositivo (opcional)</label>
                        <input type="file" name="imagen_archivo" accept="image/*">
                        <label>O pega la URL de una imagen (opcional)</label>
                        <input type="url" name="imagen_url" placeholder="https://ejemplo.com/foto-album.jpg">
                        <label style="display:flex; align-items:center; gap:0.5rem; margin-bottom:0.75rem;">
                            <input type="checkbox" name="es_edicion_limitada" value="true" style="width:auto; margin:0;">
                            ★ Marcar como Edición Limitada
                        </label>
                        <button type="submit" class="btn">Publicar producto</button>
                    </form>
                </div>

                <div class="card">
                    <h3>Mis Ventas (RF-10)</h3>
                    {% if mis_ventas %}
                        <table>
                            <thead><tr><th>Pedido</th><th>Producto</th><th>Cant.</th><th>Subtotal</th></tr></thead>
                            <tbody>
                                {% for v in mis_ventas %}
                                <tr>
                                    <td>#{{ v.id_pedido }}</td>
                                    <td>{{ v.nombre_producto }}</td>
                                    <td>{{ v.cantidad }}</td>
                                    <td><strong>${{ "%.2f"|format(v.subtotal) }} MXN</strong></td>
                                </tr>
                                {% endfor %}
                            </tbody>
                        </table>
                    {% else %}
                        <p style="color:var(--muted); margin-top:0.75rem;">Todavía no registras ventas.</p>
                    {% endif %}
                </div>
            </div>

            <div class="card">
                <h3>Mis Publicaciones (RF-09)</h3>
                <table>
                    <thead><tr><th>Foto</th><th>Producto</th><th>Condición</th><th>Estado</th><th>Precio y Stock</th><th>Acciones</th></tr></thead>
                    <tbody>
                        {% for p in mis_productos %}
                        <tr>
                            <td>
                                {% if p.imagen_url %}
                                    <img src="{{ p.imagen_url }}" alt="{{ p.nombre }}" style="width:52px; height:52px; object-fit:cover; border-radius:6px;">
                                {% else %}
                                    <span style="font-size:1.5rem;">🎵</span>
                                {% endif %}
                            </td>
                            <td>
                                <strong>{{ p.nombre }}</strong><br>
                                <small style="color:var(--muted);">{{ p.nombre_categoria }} · {{ p.disponibilidad }}</small>
                            </td>
                            <td>
                                <span class="badge badge-{{ p.condicion | lower }}">{{ p.condicion }}</span>
                                {% if p.es_edicion_limitada %}<span class="badge badge-limitada">★ Limitada</span>{% endif %}
                            </td>
                            <td><strong>{{ p.estado_publicacion }}</strong></td>
                            <td>
                                <form method="POST" action="/vendedor/productos/{{ p.id_producto }}/editar" style="display:flex; gap:0.35rem; align-items:center;">
                                    <input type="number" step="0.01" min="0" name="precio" value="{{ p.precio }}" style="width:85px; margin:0;">
                                    <input type="number" min="0" name="stock" value="{{ p.stock }}" style="width:65px; margin:0;">
                                    <button type="submit" class="btn btn-sm">Guardar</button>
                                </form>
                            </td>
                            <td>
                                {% if p.estado_publicacion != 'INACTIVA' %}
                                <form method="POST" action="/vendedor/productos/{{ p.id_producto }}/baja">
                                    <button type="submit" class="btn btn-sm btn-danger">Dar de baja</button>
                                </form>
                                {% else %}
                                <small style="color:var(--muted);">Inactiva</small>
                                {% endif %}
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
            """
        )
        return render_html(
            tmpl.render(
                mis_productos=mis_productos,
                mis_ventas=mis_ventas,
                categorias=categorias,
                artistas=artistas,
                generos=generos,
            ),
            usuario,
            mensaje=msg,
            error=err,
        )

    @app.post("/vendedor/productos/crear")
    async def html_vendedor_crear_producto(
        request: Request,
        nombre: str = Form(...),
        descripcion: str = Form(""),
        id_categoria: int = Form(...),
        id_artista: str = Form(""),
        id_genero: str = Form(""),
        precio: float = Form(...),
        stock: int = Form(...),
        condicion: str = Form(...),
        descripcion_estado: str = Form(""),
        imagen_url: str = Form(""),
        imagen_archivo: Optional[UploadFile] = File(None),
        es_edicion_limitada: Optional[str] = Form(None),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "VENDEDOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            url_final = imagen_url.strip() or None
            if imagen_archivo and imagen_archivo.filename:
                contenido_bytes = await imagen_archivo.read()
                if len(contenido_bytes) > 2 * 1024 * 1024:
                    return RedirectResponse(
                        url="/vendedor/panel?err=La+imagen+no+debe+superar+2+MB",
                        status_code=303,
                    )
                if contenido_bytes:
                    mime = imagen_archivo.content_type or "image/jpeg"
                    b64 = base64.b64encode(contenido_bytes).decode("ascii")
                    url_final = f"data:{mime};base64,{b64}"

            datos = ProductoInput(
                id_categoria=id_categoria,
                id_artista=int(id_artista) if id_artista.isdigit() else None,
                id_genero=int(id_genero) if id_genero.isdigit() else None,
                nombre=nombre,
                descripcion=descripcion,
                precio=precio,
                stock=stock,
                condicion=condicion,
                es_edicion_limitada=(es_edicion_limitada == "true"),
                descripcion_estado=descripcion_estado,
                imagen_url=url_final,
            )
            api_vendedor_crear_producto(datos, usuario)
            return RedirectResponse(url="/vendedor/panel?msg=Producto+publicado+correctamente", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/vendedor/panel?err={quote_plus(exc.detail)}", status_code=303)

    @app.post("/vendedor/productos/{id_producto}/editar")
    def html_vendedor_editar_producto(
        request: Request,
        id_producto: int,
        precio: float = Form(...),
        stock: int = Form(...),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "VENDEDOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            api_vendedor_editar_producto(
                id_producto, ProductoUpdateInput(precio=precio, stock=stock), usuario
            )
            return RedirectResponse(url="/vendedor/panel?msg=Producto+actualizado", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/vendedor/panel?err={quote_plus(exc.detail)}", status_code=303)

    @app.post("/vendedor/productos/{id_producto}/baja")
    def html_vendedor_baja_producto(request: Request, id_producto: int):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "VENDEDOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            api_vendedor_baja_producto(id_producto, usuario)
            return RedirectResponse(url="/vendedor/panel?msg=Publicaci%C3%B3n+dada+de+baja", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/vendedor/panel?err={quote_plus(exc.detail)}", status_code=303)

    # -------------------------------------------------------------------------
    # Vistas HTML del Administrador (/admin/panel)
    # -------------------------------------------------------------------------

    @app.get("/admin/panel", response_class=HTMLResponse)
    def vista_panel_admin(request: Request, msg: Optional[str] = None, err: Optional[str] = None):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "ADMINISTRADOR":
            return RedirectResponse(url="/login?err=Acceso+denegado+(solo+Administradores)", status_code=303)

        productos = [
            dict(r)
            for r in conn.execute(
                "SELECT p.*, u.nombre AS nombre_vendedor FROM producto p JOIN usuario u ON u.id_usuario = p.id_vendedor ORDER BY p.id_producto ASC"
            ).fetchall()
        ]
        usuarios_list = [
            dict(r)
            for r in conn.execute("SELECT id_usuario, nombre, correo, rol, estado FROM usuario ORDER BY id_usuario ASC").fetchall()
        ]
        logs = api_admin_moderacion_log(usuario)
        pedidos = api_admin_pedidos(usuario)

        tmpl = jinja_env.from_string(
            """
            <div class="card">
                <h2>Panel de Moderación y Catálogos (RF-11, RF-12, RF-13)</h2>
                <p style="color:var(--muted); font-size:0.88rem;">
                    Toda suspensión o reactivación exige un motivo obligatorio y queda registrada en <code>moderacion_log</code>.
                </p>
            </div>

            <div class="card">
                <h3>Moderar Publicaciones</h3>
                <table>
                    <thead><tr><th>ID</th><th>Producto</th><th>Vendedor</th><th>Estado</th><th>Acción con motivo obligatorio</th></tr></thead>
                    <tbody>
                        {% for p in productos %}
                        <tr>
                            <td>#{{ p.id_producto }}</td>
                            <td>{{ p.nombre }}</td>
                            <td>{{ p.nombre_vendedor }}</td>
                            <td><strong>{{ p.estado_publicacion }}</strong></td>
                            <td>
                                <form method="POST" action="/admin/productos/{{ p.id_producto }}/moderacion" style="display:flex; gap:0.4rem; align-items:center;">
                                    <input type="text" name="motivo" placeholder="Motivo obligatorio..." style="margin:0; min-width:180px;">
                                    {% if p.estado_publicacion == 'PUBLICADA' %}
                                        <input type="hidden" name="accion" value="SUSPENDER">
                                        <button type="submit" class="btn btn-sm btn-danger">Suspender</button>
                                    {% else %}
                                        <input type="hidden" name="accion" value="REACTIVAR">
                                        <button type="submit" class="btn btn-sm btn-success">Reactivar</button>
                                    {% endif %}
                                </form>
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>

            <div class="card">
                <h3>Moderar Usuarios</h3>
                <table>
                    <thead><tr><th>ID</th><th>Nombre</th><th>Rol</th><th>Estado</th><th>Acción con motivo obligatorio</th></tr></thead>
                    <tbody>
                        {% for u in usuarios_list %}
                        <tr>
                            <td>#{{ u.id_usuario }}</td>
                            <td>{{ u.nombre }} <small style="color:var(--muted);">({{ u.correo }})</small></td>
                            <td>{{ u.rol }}</td>
                            <td><strong>{{ u.estado }}</strong></td>
                            <td>
                                {% if u.rol != 'ADMINISTRADOR' %}
                                <form method="POST" action="/admin/usuarios/{{ u.id_usuario }}/moderacion" style="display:flex; gap:0.4rem; align-items:center;">
                                    <input type="text" name="motivo" placeholder="Motivo obligatorio..." style="margin:0; min-width:180px;">
                                    {% if u.estado == 'ACTIVO' %}
                                        <input type="hidden" name="accion" value="SUSPENDER">
                                        <button type="submit" class="btn btn-sm btn-danger">Suspender</button>
                                    {% else %}
                                        <input type="hidden" name="accion" value="REACTIVAR">
                                        <button type="submit" class="btn btn-sm btn-success">Reactivar</button>
                                    {% endif %}
                                </form>
                                {% else %}
                                <small style="color:var(--muted);">Cuenta interna</small>
                                {% endif %}
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>

            <div class="two-col">
                <div class="card">
                    <h3>Bitácora de Moderación (<code>moderacion_log</code>)</h3>
                    <table>
                        <thead><tr><th>Objetivo</th><th>Acción</th><th>Motivo</th><th>Admin</th></tr></thead>
                        <tbody>
                            {% for l in logs %}
                            <tr>
                                <td>{{ l.tipo_objetivo }} #{{ l.id_objetivo }}</td>
                                <td><strong>{{ l.accion }}</strong></td>
                                <td>{{ l.motivo }}</td>
                                <td>{{ l.nombre_administrador }}</td>
                            </tr>
                            {% else %}
                            <tr><td colspan="4" style="color:var(--muted);">Sin acciones de moderación registradas.</td></tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>

                <div class="card">
                    <h3>Alta Rápida en Catálogos (RF-12)</h3>
                    <form method="POST" action="/admin/catalogos/crear" style="margin-top:0.75rem;">
                        <label>Tipo de catálogo</label>
                        <select name="tipo">
                            <option value="categoria">Categoría</option>
                            <option value="artista">Artista / Grupo K-pop</option>
                            <option value="genero">Género Musical</option>
                        </select>
                        <label>Nombre</label>
                        <input type="text" name="nombre" required placeholder="Ej. IVE / Vinilos / Synth-Pop">
                        <button type="submit" class="btn">Agregar al catálogo</button>
                    </form>
                    <hr style="margin:1rem 0; border:none; border-top:1px solid var(--border);">
                    <h4>Pedidos Globales ({{ pedidos|length }})</h4>
                    <ul style="margin-top:0.5rem; padding-left:1.1rem; font-size:0.88rem;">
                        {% for ped in pedidos %}
                            <li>Pedido #{{ ped.id_pedido }} — {{ ped.nombre_comprador }} — ${{ "%.2f"|format(ped.total) }} MXN ({{ ped.estado }})</li>
                        {% else %}
                            <li style="color:var(--muted);">No hay pedidos aún.</li>
                        {% endfor %}
                    </ul>
                </div>
            </div>
            """
        )
        return render_html(
            tmpl.render(
                productos=productos,
                usuarios_list=usuarios_list,
                logs=logs,
                pedidos=pedidos,
            ),
            usuario,
            mensaje=msg,
            error=err,
        )

    @app.post("/admin/productos/{id_producto}/moderacion")
    def html_admin_moderar_producto(
        request: Request,
        id_producto: int,
        accion: str = Form(...),
        motivo: str = Form(""),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "ADMINISTRADOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            api_admin_suspender_producto(id_producto, ModeracionInput(accion=accion, motivo=motivo), usuario)
            return RedirectResponse(url="/admin/panel?msg=Moderaci%C3%B3n+de+publicaci%C3%B3n+registrada", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/admin/panel?err={quote_plus(exc.detail)}", status_code=303)

    @app.post("/admin/usuarios/{id_usuario}/moderacion")
    def html_admin_moderar_usuario(
        request: Request,
        id_usuario: int,
        accion: str = Form(...),
        motivo: str = Form(""),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "ADMINISTRADOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            api_admin_suspender_usuario(id_usuario, ModeracionInput(accion=accion, motivo=motivo), usuario)
            return RedirectResponse(url="/admin/panel?msg=Moderaci%C3%B3n+de+usuario+registrada", status_code=303)
        except HTTPException as exc:
            return RedirectResponse(url=f"/admin/panel?err={quote_plus(exc.detail)}", status_code=303)

    @app.post("/admin/catalogos/crear")
    def html_admin_crear_catalogo(
        request: Request,
        tipo: str = Form(...),
        nombre: str = Form(...),
    ):
        usuario = obtener_usuario_desde_request(request)
        if not usuario or usuario["rol"] != "ADMINISTRADOR":
            return RedirectResponse(url="/login", status_code=303)
        try:
            if tipo == "categoria":
                api_admin_crear_categoria(CatalogoSimpleInput(nombre=nombre), usuario)
            elif tipo == "artista":
                api_admin_crear_artista(CatalogoSimpleInput(nombre_artistico=nombre), usuario)
            else:
                api_admin_crear_genero(CatalogoSimpleInput(nombre=nombre), usuario)
            return RedirectResponse(url="/admin/panel?msg=Elemento+agregado+al+cat%C3%A1logo", status_code=303)
        except Exception as exc:
            return RedirectResponse(url=f"/admin/panel?err={quote_plus(str(exc))}", status_code=303)

    return app


app = crear_app()

if __name__ == "__main__":
    import uvicorn
    puerto = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=puerto)