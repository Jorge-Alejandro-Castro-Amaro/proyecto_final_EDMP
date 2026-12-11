from contextlib import contextmanager
from decimal import Decimal
from typing import Any, Generator

import psycopg

from modelo.conexion.conexionbd import ConexionBD


class ProductoDAO:
    def consultar(self) -> list[dict[str, Any]]:
        consulta = """
            SELECT clave, descripcion, unidad, precio::numeric AS precio, existencia
            FROM inventarios.fn_consultar_productos()
        """
        with self._conexion() as (_, conexion):
            with conexion.cursor() as cursor:
                cursor.execute(consulta)
                productos = cursor.fetchall()
            return [self._normalizar_producto(producto) for producto in productos]

    def buscar(self, clave: str) -> dict[str, Any] | None:
        consulta = """
            SELECT clave, descripcion, unidad, precio::numeric AS precio, existencia
            FROM inventarios.fn_buscar_producto(%s)
        """
        with self._conexion() as (_, conexion):
            with conexion.cursor() as cursor:
                cursor.execute(consulta, (clave.rstrip(" "),))
                producto = cursor.fetchone()
            return self._normalizar_producto(producto) if producto is not None else None

    def insertar(
        self,
        clave: str,
        descripcion: str,
        unidad: str,
        precio: Decimal,
        existencia: int,
    ) -> str:
        consulta = """
            CALL inventarios.sp_insertar_producto(
                %s, %s, %s, %s::money, %s
            )
        """
        parametros = (clave, descripcion, unidad, precio, existencia)
        return self._ejecutar_procedimiento(consulta, parametros, "sp_insertar_producto")

    def modificar(
        self,
        clave: str,
        descripcion: str,
        unidad: str,
        precio: Decimal,
        existencia: int,
    ) -> str:
        consulta = """
            CALL inventarios.sp_modificar_producto(
                %s, %s, %s, %s::money, %s
            )
        """
        parametros = (clave, descripcion, unidad, precio, existencia)
        return self._ejecutar_procedimiento(consulta, parametros, "sp_modificar_producto")

    def eliminar(self, clave: str) -> str:
        consulta = "CALL inventarios.sp_eliminar_producto(%s)"
        return self._ejecutar_procedimiento(
            consulta,
            (clave.rstrip(" "),),
            "sp_eliminar_producto",
        )

    @contextmanager
    def _conexion(self) -> Generator[tuple[ConexionBD, psycopg.Connection], None, None]:
        conexion_bd = ConexionBD()
        try:
            conexion = conexion_bd.conectar()
            with conexion.transaction():
                yield conexion_bd, conexion
        finally:
            conexion_bd.desconectar()

    def _ejecutar_procedimiento(
        self,
        consulta: str,
        parametros: tuple[Any, ...],
        nombre: str,
    ) -> str:
        with self._conexion() as (conexion_bd, conexion):
            conexion_bd.limpiar_avisos()
            with conexion.cursor() as cursor:
                cursor.execute(consulta, parametros)

            avisos = conexion_bd.obtener_avisos()
            if not avisos:
                raise RuntimeError(f"El procedimiento {nombre} no devolvió un mensaje NOTICE.")
            return avisos[-1]

    @staticmethod
    def _normalizar_producto(producto: dict[str, Any]) -> dict[str, Any]:
        normalizado = producto.copy()
        for campo in ("clave", "unidad"):
            valor = normalizado.get(campo)
            if isinstance(valor, str):
                normalizado[campo] = valor.rstrip(" ")
        return normalizado
