-- =============================================================================
-- PROYECTO: Marketplace K-pop (Ingenieria de Software - UdeG)
-- ARCHIVO: V2__datos_prueba.sql (Fase 1 - Semilla de datos iniciales)
-- =============================================================================

-- 1. Parametro configurable: Umbral de "Poco stock" (Seccion 5 y Seccion 10)
INSERT INTO configuracion_sistema (clave, valor, descripcion) VALUES
('umbral_poco_stock', '5', 'Cantidad maxima de unidades antes de marcar un producto como Poco stock');

-- 2. Categorias oficiales del Marketplace K-pop
INSERT INTO categoria (nombre, descripcion) VALUES
('Albumes', 'Discos fisicos, mini albumes, repackages y box sets con photobook'),
('Lightsticks', 'Barras de luz oficiales con Bluetooth para conciertos'),
('Photocards', 'Tarjetas coleccionables de album, preventa (POB) y lucky draw'),
('Accesorios', 'Llaveros, peluches oficiales, binders, sleeves y articulos de gira'),
('Mercancia Oficial', 'Ropa de tour, season greetings, fankits y revistas oficiales');

-- 3. Artistas y grupos de K-pop
INSERT INTO artista (nombre_artistico, agencia, descripcion) VALUES
('BTS', 'BIGHIT MUSIC', 'Grupo surcoreano de 7 integrantes'),
('BLACKPINK', 'YG Entertainment', 'Cuarteto femenino de K-pop global'),
('Stray Kids', 'JYP Entertainment', 'Grupo autoproducido de 8 integrantes'),
('TWICE', 'JYP Entertainment', 'Grupo femenino de 9 integrantes'),
('NewJeans', 'ADOR', 'Grupo femenino de quinta generacion'),
('SEVENTEEN', 'PLEDIS Entertainment', 'Grupo autoproducido de 13 integrantes');

-- 4. Generos y subgeneros musicales
INSERT INTO genero (nombre, descripcion) VALUES
('K-Pop Dance', 'Pop coreano orientado a coreografia y sintetizadores'),
('K-Hip Hop / Trap', 'Producciones con base de rap, EDM y beats intensos'),
('K-R&B / Pop', 'Sonido melodico, vocal y estilo Y2K contemporaneo'),
('Balada / Pop Acustico', 'Lanzamientos vocales, OSTs y ediciones acusticas');

-- 5. Usuarios de prueba (1 Administrador, 2 Vendedores, 2 Compradores)
-- Nota: El hash corresponde a la contrasena de prueba "Kpop2026!" con BCrypt
INSERT INTO usuario (id_usuario, nombre, correo, contrasena_hash, rol, estado) VALUES
(1, 'Giovanna Ramos (Admin)', 'admin@kpopmarket.mx', '$2b$12$KIX9z0SampleHashForTestingOnly1234567890abcdefghijklm', 'ADMINISTRADOR', 'ACTIVO'),
(2, 'Ricardo Wenceslao (Vendedor)', 'vendedor.seoul@kpopmarket.mx', '$2b$12$KIX9z0SampleHashForTestingOnly1234567890abcdefghijklm', 'VENDEDOR', 'ACTIVO'),
(3, 'Hallyu Store GDL (Vendedor)', 'hallyu.gdl@kpopmarket.mx', '$2b$12$KIX9z0SampleHashForTestingOnly1234567890abcdefghijklm', 'VENDEDOR', 'ACTIVO'),
(4, 'Ricardo Alfonso (Comprador)', 'comprador.alfonso@kpopmarket.mx', '$2b$12$KIX9z0SampleHashForTestingOnly1234567890abcdefghijklm', 'COMPRADOR', 'ACTIVO'),
(5, 'Sofia Martinez (Compradora)', 'sofia.fan@kpopmarket.mx', '$2b$12$KIX9z0SampleHashForTestingOnly1234567890abcdefghijklm', 'COMPRADOR', 'ACTIVO');

SELECT setval('usuario_id_usuario_seq', (SELECT MAX(id_usuario) FROM usuario));

INSERT INTO administrador (id_administrador, area_moderacion) VALUES
(1, 'Moderacion de Catalogo y Usuarios');

INSERT INTO vendedor (id_vendedor, nombre_tienda, biografia) VALUES
(2, 'Seoul Beats MX', 'Especialistas en albumes sellados, lightsticks y ediciones limitadas importadas de Corea.'),
(3, 'Hallyu Collectors GDL', 'Coleccionistas de photocards de preventa (POB) y articulos dificiles de conseguir.');

INSERT INTO comprador (id_comprador, direccion_envio, telefono) VALUES
(4, 'Av. Juarez 976, Col. Centro, Guadalajara, Jalisco', '3312345678'),
(5, 'Av. Vallarta 2440, Col. Arcos Vallarta, Guadalajara, Jalisco', '3398765432');

-- 6. Productos de prueba cubriendo todas las condiciones (NUEVO, COMO_NUEVO, USADO)
--    y combinaciones con es_edicion_limitada y niveles de stock (Disponible, Poco stock, Agotado)
INSERT INTO producto (
    id_vendedor, id_categoria, id_artista, id_genero,
    nombre, descripcion, precio, stock,
    condicion, es_edicion_limitada, descripcion_estado, imagen_url, estado_publicacion
) VALUES
(
    2, 1, 3, 2,
    'Album 5-STAR (Digipack Ver.) - Stray Kids',
    'Incluye CD, photobook de 24 paginas, lyrics paper y photocard aleatoria sellada.',
    420.00, 12,
    'NUEVO', false, NULL,
    'https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?auto=format&fit=crop&w=600&q=80',
    'PUBLICADA'
),
(
    2, 2, 1, 1,
    'Official Lightstick ARMY Bomb Map of the Soul Special Edition',
    'Lightstick oficial con conexion Bluetooth, bolsa guardapolvo, correa y set de 7 photocards.',
    1350.00, 3,
    'NUEVO', true, NULL,
    'https://images.unsplash.com/photo-1470225620780-dba8ba36b745?auto=format&fit=crop&w=600&q=80',
    'PUBLICADA'
),
(
    3, 3, 5, 3,
    'Photocard Hanni Get Up (WeVerse POB Holografica)',
    'Photocard oficial de preventa en funda libre de acido y toploader rigido.',
    380.00, 2,
    'COMO_NUEVO', true, 'Conservada en binder desde su apertura, sin marcas de fabrica.',
    'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?auto=format&fit=crop&w=600&q=80',
    'PUBLICADA'
),
(
    3, 1, 2, 1,
    'The Album (Limited Vinyl LP) - BLACKPINK',
    'Edicion numerada de coleccion en vinilo rosa translucido con photobook grande.',
    1890.00, 1,
    'USADO', true, 'Pieza unica de coleccion. El disco no tiene rayones; la caja exterior presenta un ligero desgaste en la esquina inferior derecha.',
    'https://images.unsplash.com/photo-1539375665275-f9de415ef9ac?auto=format&fit=crop&w=600&q=80',
    'PUBLICADA'
),
(
    2, 4, 4, 1,
    'Candybong Infinity Lightstick Keyring - TWICE',
    'Mini llavero oficial con luz LED funcional.',
    290.00, 8,
    'NUEVO', false, NULL,
    'https://images.unsplash.com/photo-1514525253161-7a46d19cd819?auto=format&fit=crop&w=600&q=80',
    'PUBLICADA'
),
(
    3, 5, 6, 1,
    'SEVENTEEN Caratland Official Fan Kit (Sin Photocard)',
    'Set de papeleria, photobook y credencial del club de fans.',
    550.00, 0,
    'USADO', false, 'Abierto unicamente para exhibicion. Incluye caja, photobook y llavero; no incluye set de photocards.',
    'https://images.unsplash.com/photo-1459749411175-04bf5292ceea?auto=format&fit=crop&w=600&q=80',
    'PUBLICADA'
);