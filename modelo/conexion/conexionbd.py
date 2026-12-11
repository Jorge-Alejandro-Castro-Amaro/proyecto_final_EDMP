import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row


class ConexionBD:
    def __init__(self) -> None:
        # La ruta absoluta evita depender del directorio desde el que se inicia Flask.
        ruta_env = Path(__file__).resolve().parents[2] / ".env"
        load_dotenv(dotenv_path=ruta_env)
        self.conexion: psycopg.Connection | None = None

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