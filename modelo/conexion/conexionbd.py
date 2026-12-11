import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.errors import Diagnostic
from psycopg.rows import dict_row


class ConexionBD:
    def __init__(self) -> None:
        # La ruta absoluta evita depender del directorio desde el que se inicia Flask.
        ruta_env = Path(__file__).resolve().parents[2] / ".env"
        load_dotenv(dotenv_path=ruta_env)
        self.conexion: psycopg.Connection | None = None
        self.avisos: list[str] = []

    def conectar(self) -> psycopg.Connection:
        if self.conexion is not None and not self.conexion.closed:
            return self.conexion

        variables_requeridas = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
        faltantes = [nombre for nombre in variables_requeridas if not os.getenv(nombre)]
        if faltantes:
            raise RuntimeError(
                f"Faltan variables de conexión en el archivo .env: {', '.join(faltantes)}"
            )
        configuracion = {nombre: os.environ[nombre] for nombre in variables_requeridas}

        self.conexion = psycopg.connect(
            host=configuracion["DB_HOST"],
            port=configuracion["DB_PORT"],
            dbname=configuracion["DB_NAME"],
            user=configuracion["DB_USER"],
            password=configuracion["DB_PASSWORD"],
            row_factory=dict_row,
        )
        self.conexion.add_notice_handler(self._capturar_aviso)
        return self.conexion

    def desconectar(self) -> None:
        if self.conexion is not None:
            if not self.conexion.closed:
                self.conexion.close()
            self.conexion = None

    def obtener_conexion(self) -> psycopg.Connection:
        if self.conexion is None or self.conexion.closed:
            raise RuntimeError("No hay una conexión activa. Llama a conectar() primero.")
        return self.conexion

    def confirmar(self) -> None:
        self.obtener_conexion().commit()

    def deshacer(self) -> None:
        self.obtener_conexion().rollback()

    def obtener_avisos(self) -> list[str]:
        return self.avisos.copy()

    def limpiar_avisos(self) -> None:
        self.avisos.clear()

    def _capturar_aviso(self, aviso: Diagnostic) -> None:
        if aviso.message_primary is not None:
            self.avisos.append(aviso.message_primary)