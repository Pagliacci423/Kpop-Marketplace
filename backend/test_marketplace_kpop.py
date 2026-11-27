#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
PROYECTO: Marketplace K-pop (Ingenieria de Software - UdeG)
ARCHIVO: test_marketplace_kpop.py (Fase 9 - Las 11 Pruebas Minimas de Entrega)
EQUIPO:
  - Giovanna Guadalupe Ramos Gonzalez (Lider)
  - Ricardo Wenceslao Hernandez Navarro
  - Ricardo Alfonso Vazquez Martinez
=============================================================================
Verifica de forma automatizada las 11 pruebas obligatorias de la Seccion 9
del "Documento de sintesis del proyecto Marketplace K-pop":
  1. Comprar el ultimo ejemplar de un producto Usado -> Stock pasa a 0 y estado a Agotado.
  2. Confirmar un pedido con cantidad mayor al stock -> Se rechaza; no se crea pedido ni se descuenta stock.
  3. Vendedor intenta comprar o usar el carrito -> Acceso denegado (403).
  4. Vendedor edita un producto de otro vendedor -> Acceso denegado (403).
  5. Publicar un producto Usado sin descripcion del estado -> Se rechaza con mensaje claro (400).
  6. Filtrar por condicion Usado y edicion limitada -> Solo aparecen productos que cumplen ambas.
  7. Administrador suspende una publicacion sin motivo -> Se rechaza (400).
  8. Publicacion suspendida -> No aparece en el catalogo ni se puede agregar al carrito.
  9. Usuario suspendido intenta iniciar sesion -> Acceso denegado (403).
  10. Cambiar el precio de un producto despues de una compra -> El pedido conserva el precio original.
  11. Acceder a una ruta de administracion sin ser administrador -> Acceso denegado (codigo 403).
=============================================================================
"""

import unittest
from fastapi.testclient import TestClient
from app_marketplace_kpop import crear_app


class PruebasMinimasMarketplaceKpop(unittest.TestCase):
    def setUp(self):
        # Crea una base de datos limpia en memoria para cada prueba
        self.app = crear_app(db_path=":memory:", poblar_datos_iniciales=True)
        self.client = TestClient(self.app)
        # IDs iniciales creados por la semilla:
        # 1 = Giovanna (ADMINISTRADOR)
        # 2 = Ricardo Wenceslao (VENDEDOR)
        # 3 = Hallyu Store GDL (VENDEDOR)
        # 4 = Ricardo Alfonso (COMPRADOR)
        self.h_admin = {"X-User-Id": "1"}
        self.h_vendedor_1 = {"X-User-Id": "2"}
        self.h_vendedor_2 = {"X-User-Id": "3"}
        self.h_comprador = {"X-User-Id": "4"}

    def test_01_comprar_ultimo_ejemplar_producto_usado(self):
        """Prueba 1: Comprar el ultimo ejemplar de un producto Usado -> stock 0 y Agotado."""
        # Producto 4 es 'The Album (Limited Vinyl LP) - BLACKPINK' (USADO, stock=1)
        r_cart = self.client.post(
            "/api/carrito/items",
            json={"id_producto": 4, "cantidad": 1},
            headers=self.h_comprador,
        )
        self.assertEqual(r_cart.status_code, 200)

        r_pedido = self.client.post(
            "/api/pedidos",
            json={"direccion_envio": "Av. Juarez 976, Guadalajara"},
            headers=self.h_comprador,
        )
        self.assertEqual(r_pedido.status_code, 201)

        r_prod = self.client.get("/api/productos/4")
        self.assertEqual(r_prod.status_code, 200)
        datos_prod = r_prod.json()
        self.assertEqual(datos_prod["stock"], 0)
        self.assertEqual(datos_prod["disponibilidad"], "Agotado")

    def test_02_confirmar_pedido_cantidad_mayor_al_stock(self):
        """Prueba 2: Confirmar pedido con cantidad mayor al stock -> se rechaza y no descuenta stock."""
        self.client.post(
            "/api/carrito/items",
            json={"id_producto": 4, "cantidad": 1},
            headers=self.h_comprador,
        )
        # Simulamos que otro comprador agoto el stock justo antes de confirmar
        self.app.state.conn.execute("UPDATE producto SET stock = 0 WHERE id_producto = 4")
        self.app.state.conn.commit()

        r_pedido = self.client.post(
            "/api/pedidos",
            json={"direccion_envio": "Av. Juarez 976"},
            headers=self.h_comprador,
        )
        self.assertEqual(r_pedido.status_code, 400)
        r_mis_pedidos = self.client.get("/api/pedidos/mios", headers=self.h_comprador)
        self.assertEqual(len(r_mis_pedidos.json()), 0)

    def test_03_vendedor_intenta_comprar_o_usar_carrito(self):
        """Prueba 3: Vendedor intenta comprar o usar el carrito -> Acceso denegado (403)."""
        r_carrito = self.client.post(
            "/api/carrito/items",
            json={"id_producto": 1, "cantidad": 1},
            headers=self.h_vendedor_1,
        )
        self.assertEqual(r_carrito.status_code, 403)

        r_pedido = self.client.post(
            "/api/pedidos",
            json={"direccion_envio": "Calle Falsa 123"},
            headers=self.h_vendedor_1,
        )
        self.assertEqual(r_pedido.status_code, 403)

    def test_04_vendedor_edita_producto_de_otro_vendedor(self):
        """Prueba 4: Vendedor edita un producto de otro vendedor -> Acceso denegado (403)."""
        # Producto 1 pertenece al vendedor 2; el vendedor 3 intenta editarlo
        r_edit = self.client.put(
            "/api/vendedor/productos/1",
            json={"precio": 100.00},
            headers=self.h_vendedor_2,
        )
        self.assertEqual(r_edit.status_code, 403)

    def test_05_publicar_producto_usado_sin_descripcion_estado(self):
        """Prueba 5: Publicar un producto Usado sin descripcion del estado -> Se rechaza (400)."""
        r_pub = self.client.post(
            "/api/vendedor/productos",
            json={
                "id_categoria": 1,
                "id_artista": 1,
                "id_genero": 1,
                "nombre": "Album BTS Wings Usado",
                "precio": 350.00,
                "stock": 1,
                "condicion": "USADO",
                "es_edicion_limitada": False,
                "descripcion_estado": "   ",
            },
            headers=self.h_vendedor_1,
        )
        self.assertEqual(r_pub.status_code, 400)
        self.assertIn("descripcion del estado", r_pub.json()["detail"].lower())

    def test_06_filtrar_por_condicion_usado_y_edicion_limitada(self):
        """Prueba 6: Filtrar por condicion Usado y edicion limitada -> Solo aparecen productos que cumplen ambas."""
        r_filtro = self.client.get("/api/productos?condicion=USADO&edicionLimitada=true")
        self.assertEqual(r_filtro.status_code, 200)
        lista = r_filtro.json()
        self.assertGreaterEqual(len(lista), 1)
        for prod in lista:
            self.assertEqual(prod["condicion"], "USADO")
            self.assertTrue(prod["es_edicion_limitada"])

    def test_07_administrador_suspende_publicacion_sin_motivo(self):
        """Prueba 7: Administrador suspende una publicacion sin motivo -> Se rechaza (400)."""
        r_susp = self.client.patch(
            "/api/admin/productos/1/suspension",
            json={"accion": "SUSPENDER", "motivo": ""},
            headers=self.h_admin,
        )
        self.assertEqual(r_susp.status_code, 400)

    def test_08_publicacion_suspendida_desaparece_y_no_entra_al_carrito(self):
        """Prueba 8: Publicacion suspendida -> No aparece en el catalogo ni se puede agregar al carrito."""
        r_susp = self.client.patch(
            "/api/admin/productos/1/suspension",
            json={"accion": "SUSPENDER", "motivo": "Informacion incompleta en la publicacion"},
            headers=self.h_admin,
        )
        self.assertEqual(r_susp.status_code, 200)

        r_cat = self.client.get("/api/productos")
        ids_catalogo = [p["id_producto"] for p in r_cat.json()]
        self.assertNotIn(1, ids_catalogo)

        r_cart = self.client.post(
            "/api/carrito/items",
            json={"id_producto": 1, "cantidad": 1},
            headers=self.h_comprador,
        )
        self.assertEqual(r_cart.status_code, 400)

        r_log = self.client.get("/api/admin/moderacion-log", headers=self.h_admin)
        self.assertEqual(len(r_log.json()), 1)

    def test_09_usuario_suspendido_intenta_iniciar_sesion(self):
        """Prueba 9: Usuario suspendido intenta iniciar sesion -> Acceso denegado (403)."""
        r_susp = self.client.patch(
            "/api/admin/usuarios/4/suspension",
            json={"accion": "SUSPENDER", "motivo": "Actividad sospechosa reportada"},
            headers=self.h_admin,
        )
        self.assertEqual(r_susp.status_code, 200)

        r_login = self.client.post(
            "/api/auth/login",
            json={"correo": "comprador.alfonso@kpopmarket.mx", "contrasena": "Kpop2026!"},
        )
        self.assertEqual(r_login.status_code, 403)

    def test_10_cambiar_precio_despues_de_compra_conserva_precio_original(self):
        """Prueba 10: Cambiar el precio de un producto despues de una compra -> El pedido conserva el precio original."""
        self.client.post(
            "/api/carrito/items",
            json={"id_producto": 1, "cantidad": 2},
            headers=self.h_comprador,
        )
        r_pedido = self.client.post(
            "/api/pedidos",
            json={"direccion_envio": "Av. Vallarta 2440"},
            headers=self.h_comprador,
        )
        self.assertEqual(r_pedido.status_code, 201)

        # El vendedor 1 sube el precio del producto 1 de 420.00 a 599.00
        r_edit = self.client.put(
            "/api/vendedor/productos/1",
            json={"precio": 599.00},
            headers=self.h_vendedor_1,
        )
        self.assertEqual(r_edit.status_code, 200)

        # El pedido historico conserva 420.00 (total 840.00)
        r_hist = self.client.get("/api/pedidos/mios", headers=self.h_comprador)
        pedidos = r_hist.json()
        self.assertEqual(len(pedidos), 1)
        self.assertEqual(pedidos[0]["detalles"][0]["precio_unitario"], 420.00)
        self.assertEqual(pedidos[0]["total"], 840.00)

    def test_11_acceder_ruta_admin_sin_ser_administrador(self):
        """Prueba 11: Acceder a una ruta de administracion sin ser administrador -> Acceso denegado (403)."""
        r_comprador = self.client.get("/api/admin/pedidos", headers=self.h_comprador)
        self.assertEqual(r_comprador.status_code, 403)

        r_vendedor = self.client.get("/api/admin/moderacion-log", headers=self.h_vendedor_1)
        self.assertEqual(r_vendedor.status_code, 403)


if __name__ == "__main__":
    unittest.main(verbosity=2)