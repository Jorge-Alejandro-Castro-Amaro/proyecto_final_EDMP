from typing import Any

from modelo.conexion.conexionbd import ConexionBD


class UsuarioDAO:
    def validar(self, nickname: str, password: str) -> dict[str, Any] | None:
        conexion_bd = ConexionBD()
        try:
            conexion = conexion_bd.conectar()
            with conexion.transaction():
                with conexion.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT nickname, nombre
                        FROM mantenimiento.fn_validar_usuario(%s, %s)
                        """,
                        (nickname, password),
                    )
                    usuario = cursor.fetchone()

            if usuario is None:
                return None

            return {
                "nickname": usuario["nickname"],
                "nombre": usuario["nombre"],
            }
        finally:
            conexion_bd.desconectar()
