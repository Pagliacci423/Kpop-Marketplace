-- =============================================================================
-- PROYECTO: Marketplace K-pop (Ingenieria de Software - UdeG)
-- ARCHIVO: V1__esquema.sql (Fase 1 - Esquema relacional en PostgreSQL 16)
-- EQUIPO:
--   - Giovanna Guadalupe Ramos Gonzalez (Lider)
--   - Ricardo Wenceslao Hernandez Navarro
--   - Ricardo Alfonso Vazquez Martinez
-- =============================================================================

-- 1. Tipos enumerados (Dominios de integridad)
CREATE TYPE rol_usuario AS ENUM ('COMPRADOR', 'VENDEDOR', 'ADMINISTRADOR');
CREATE TYPE estado_usuario AS ENUM ('ACTIVO', 'SUSPENDIDO');
CREATE TYPE condicion_producto AS ENUM ('NUEVO', 'COMO_NUEVO', 'USADO');
CREATE TYPE estado_publicacion AS ENUM ('PUBLICADA', 'SUSPENDIDA', 'INACTIVA');
CREATE TYPE estado_carrito AS ENUM ('ACTIVO', 'CONVERTIDO', 'ABANDONADO');
CREATE TYPE estado_pedido AS ENUM ('CONFIRMADO', 'CANCELADO', 'COMPLETADO');
CREATE TYPE tipo_objetivo_moderacion AS ENUM ('USUARIO', 'PRODUCTO');
CREATE TYPE accion_moderacion AS ENUM ('SUSPENDER', 'REACTIVAR');

-- 2. Tabla de configuracion del sistema (evita valores fijos en el codigo)
CREATE TABLE configuracion_sistema (
    clave           VARCHAR(50) PRIMARY KEY,
    valor           VARCHAR(100) NOT NULL,
    descripcion     TEXT NOT NULL,
    fecha_actualizacion TIMESTAMP NOT NULL DEFAULT now()
);

-- 3. Tabla base de usuarios y tablas de especializacion por rol (un usuario = un rol)
CREATE TABLE usuario (
    id_usuario      BIGSERIAL PRIMARY KEY,
    nombre          VARCHAR(100) NOT NULL,
    correo          VARCHAR(150) NOT NULL UNIQUE,
    contrasena_hash VARCHAR(100) NOT NULL,
    rol             rol_usuario NOT NULL,
    estado          estado_usuario NOT NULL DEFAULT 'ACTIVO',
    fecha_registro  TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE comprador (
    id_comprador    BIGINT PRIMARY KEY REFERENCES usuario(id_usuario) ON DELETE CASCADE,
    direccion_envio VARCHAR(250),
    telefono        VARCHAR(30)
);

CREATE TABLE vendedor (
    id_vendedor     BIGINT PRIMARY KEY REFERENCES usuario(id_usuario) ON DELETE CASCADE,
    nombre_tienda   VARCHAR(120) NOT NULL,
    biografia       TEXT
);

CREATE TABLE administrador (
    id_administrador BIGINT PRIMARY KEY REFERENCES usuario(id_usuario) ON DELETE CASCADE,
    area_moderacion  VARCHAR(100) NOT NULL DEFAULT 'Moderacion General'
);

-- 4. Entidades de clasificacion del catalogo
CREATE TABLE categoria (
    id_categoria    BIGSERIAL PRIMARY KEY,
    nombre          VARCHAR(80) NOT NULL UNIQUE,
    descripcion     TEXT,
    activa          BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE artista (
    id_artista      BIGSERIAL PRIMARY KEY,
    nombre_artistico VARCHAR(100) NOT NULL UNIQUE,
    agencia         VARCHAR(100),
    descripcion     TEXT,
    activo          BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE genero (
    id_genero       BIGSERIAL PRIMARY KEY,
    nombre          VARCHAR(80) NOT NULL UNIQUE,
    descripcion     TEXT,
    activo          BOOLEAN NOT NULL DEFAULT true
);

-- 5. Entidad Producto (con condicion obligatoria, edicion limitada independiente y regla de usado)
CREATE TABLE producto (
    id_producto         BIGSERIAL PRIMARY KEY,
    id_vendedor         BIGINT NOT NULL REFERENCES usuario(id_usuario),
    id_categoria        BIGINT NOT NULL REFERENCES categoria(id_categoria),
    id_artista          BIGINT REFERENCES artista(id_artista),
    id_genero           BIGINT REFERENCES genero(id_genero),
    nombre              VARCHAR(150) NOT NULL,
    descripcion         TEXT,
    precio              NUMERIC(10,2) NOT NULL CHECK (precio >= 0),
    stock               INTEGER NOT NULL CHECK (stock >= 0),
    condicion           condicion_producto NOT NULL,
    es_edicion_limitada BOOLEAN NOT NULL DEFAULT false,
    descripcion_estado  TEXT,
    imagen_url          VARCHAR(500),
    estado_publicacion  estado_publicacion NOT NULL DEFAULT 'PUBLICADA',
    fecha_publicacion   TIMESTAMP NOT NULL DEFAULT now(),
    CONSTRAINT chk_descripcion_usado CHECK (
        condicion <> 'USADO'
        OR (descripcion_estado IS NOT NULL AND length(trim(descripcion_estado)) > 0)
    )
);

-- 6. Carrito de compras (solo para usuarios registrados con rol COMPRADOR)
CREATE TABLE carrito (
    id_carrito      BIGSERIAL PRIMARY KEY,
    id_comprador    BIGINT NOT NULL REFERENCES usuario(id_usuario),
    fecha_creacion  TIMESTAMP NOT NULL DEFAULT now(),
    estado          estado_carrito NOT NULL DEFAULT 'ACTIVO'
);

CREATE UNIQUE INDEX idx_carrito_activo_unico
    ON carrito(id_comprador)
    WHERE estado = 'ACTIVO';

CREATE TABLE detalle_carrito (
    id_detalle_carrito BIGSERIAL PRIMARY KEY,
    id_carrito         BIGINT NOT NULL REFERENCES carrito(id_carrito) ON DELETE CASCADE,
    id_producto        BIGINT NOT NULL REFERENCES producto(id_producto),
    cantidad           INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario    NUMERIC(10,2) NOT NULL CHECK (precio_unitario >= 0),
    CONSTRAINT uq_carrito_producto UNIQUE (id_carrito, id_producto)
);

-- 7. Pedidos y Detalle de Pedido (compra simulada transaccional sin datos bancarios)
CREATE TABLE pedido (
    id_pedido       BIGSERIAL PRIMARY KEY,
    id_comprador    BIGINT NOT NULL REFERENCES usuario(id_usuario),
    fecha_pedido    TIMESTAMP NOT NULL DEFAULT now(),
    direccion_envio VARCHAR(250) NOT NULL,
    tipo_pago       VARCHAR(50) NOT NULL DEFAULT 'SIMULADO',
    total           NUMERIC(10,2) NOT NULL CHECK (total >= 0),
    estado          estado_pedido NOT NULL DEFAULT 'CONFIRMADO'
);

CREATE TABLE detalle_pedido (
    id_detalle_pedido BIGSERIAL PRIMARY KEY,
    id_pedido         BIGINT NOT NULL REFERENCES pedido(id_pedido) ON DELETE CASCADE,
    id_producto       BIGINT NOT NULL REFERENCES producto(id_producto),
    id_vendedor       BIGINT NOT NULL REFERENCES usuario(id_usuario),
    cantidad          INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario   NUMERIC(10,2) NOT NULL CHECK (precio_unitario >= 0),
    subtotal          NUMERIC(10,2) NOT NULL CHECK (subtotal >= 0)
);

-- 8. Bitacora de moderacion (RNF-06: trazabilidad de suspensiones y reactivaciones)
CREATE TABLE moderacion_log (
    id_moderacion    BIGSERIAL PRIMARY KEY,
    id_administrador BIGINT NOT NULL REFERENCES usuario(id_usuario),
    tipo_objetivo    tipo_objetivo_moderacion NOT NULL,
    id_objetivo      BIGINT NOT NULL,
    accion           accion_moderacion NOT NULL,
    motivo           TEXT NOT NULL CHECK (length(trim(motivo)) > 0),
    fecha_accion     TIMESTAMP NOT NULL DEFAULT now()
);

-- 9. Indices para optimizar busquedas y filtros del catalogo (RF-02, RF-03)
CREATE INDEX idx_producto_catalogo
    ON producto(estado_publicacion, id_categoria, id_artista, id_genero, condicion, es_edicion_limitada);
CREATE INDEX idx_producto_vendedor ON producto(id_vendedor);
CREATE INDEX idx_pedido_comprador ON pedido(id_comprador);
CREATE INDEX idx_detalle_pedido_vendedor ON detalle_pedido(id_vendedor);

-- 10. Vista de apoyo para consultar disponibilidad derivada del stock y del umbral configurable
CREATE OR REPLACE VIEW v_catalogo_productos AS
SELECT
    p.id_producto,
    p.nombre,
    p.descripcion,
    p.precio,
    p.stock,
    p.condicion,
    p.es_edicion_limitada,
    p.descripcion_estado,
    p.imagen_url,
    p.estado_publicacion,
    p.id_vendedor,
    u.nombre AS nombre_vendedor,
    p.id_categoria,
    c.nombre AS nombre_categoria,
    p.id_artista,
    a.nombre_artistico AS nombre_artista,
    p.id_genero,
    g.nombre AS nombre_genero,
    CASE
        WHEN p.stock = 0 THEN 'Agotado'
        WHEN p.stock <= COALESCE(
            (SELECT valor::INTEGER FROM configuracion_sistema WHERE clave = 'umbral_poco_stock'),
            5
        ) THEN 'Poco stock'
        ELSE 'Disponible'
    END AS disponibilidad
FROM producto p
JOIN usuario u ON u.id_usuario = p.id_vendedor
JOIN categoria c ON c.id_categoria = p.id_categoria
LEFT JOIN artista a ON a.id_artista = p.id_artista
LEFT JOIN genero g ON g.id_genero = p.id_genero;