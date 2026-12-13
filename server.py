import hmac
import os
import secrets
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path
from typing import Any, Callable, TypedDict

import psycopg
from dotenv import load_dotenv
from flask import Flask, abort, current_app, flash, redirect, render_template, request, session, url_for

from modelo.dao.producto_dao import ProductoDAO
from modelo.dao.usuario_dao import UsuarioDAO


load_dotenv(Path(__file__).resolve().parent / ".env")

secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Define FLASK_SECRET_KEY en el archivo .env.")

app = Flask(__name__)
app.config["SECRET_KEY"] = secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("FLASK_COOKIE_SECURE", "").casefold() in {
    "1",
    "true",
    "yes",
}


def csrf_token() -> str:
    token = session.get("_csrf_token")
    if not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


@app.context_processor
def provide_csrf_token() -> dict[str, Callable[[], str]]:
    return {"csrf_token": csrf_token}


@app.before_request
def validate_csrf_token() -> None:
    if request.method != "POST":
        return

    expected_token = session.get("_csrf_token")
    submitted_token = request.form.get("_csrf_token", "")
    if (
        not isinstance(expected_token, str)
        or not submitted_token
        or not hmac.compare_digest(expected_token.encode("utf-8"), submitted_token.encode("utf-8"))
    ):
        abort(
            400,
            description="Token de seguridad inválido. Recarga la página e inténtalo de nuevo.",
        )


class DatosProducto(TypedDict):
    clave: str
    descripcion: str
    unidad: str
    precio: Decimal
    existencia: int


def validar_datos_producto(valores: dict[str, str]) -> DatosProducto:
    datos = {campo: valor.strip() for campo, valor in valores.items()}
    campos_requeridos = ("clave", "descripcion", "unidad", "precio", "existencia")

    if any(not datos.get(campo) for campo in campos_requeridos):
        raise ValueError("Todos los campos son obligatorios.")

    if len(datos["clave"]) > 6:
        raise ValueError("La clave no puede tener más de 6 caracteres.")

    if len(datos["descripcion"]) > 80:
        raise ValueError("La descripción no puede tener más de 80 caracteres.")

    if len(datos["unidad"]) > 10:
        raise ValueError("La unidad no puede tener más de 10 caracteres.")

    try:
        precio = Decimal(datos["precio"])
    except InvalidOperation as error:
        raise ValueError("El precio debe ser un número válido.") from error

    if not precio.is_finite() or precio < 0:
        raise ValueError("El precio debe ser un número no negativo.")

    try:
        existencia = int(datos["existencia"])
    except ValueError as error:
        raise ValueError("La existencia debe ser un número entero.") from error

    if existencia < 0 or existencia > 2147483647:
        raise ValueError("La existencia debe estar entre 0 y 2147483647.")

    return {
        "clave": datos["clave"],
        "descripcion": datos["descripcion"],
        "unidad": datos["unidad"],
        "precio": precio,
        "existencia": existencia,
    }


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapped_view(*args: Any, **kwargs: Any) -> Any:
        if "nickname" not in session:
            flash("Inicia sesión para acceder a esta sección.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/servicios")
def servicios():
    return render_template("servicios.html")


@app.route("/contactos")
def contactos():
    return render_template("contactos.html")


@app.route("/productos")
@login_required
def productos():
    clave_busqueda = request.args.get("clave", "").strip()
    producto_dao = ProductoDAO()

    if clave_busqueda:
        producto = producto_dao.buscar(clave_busqueda)
        lista_productos = [producto] if producto is not None else []
    else:
        lista_productos = producto_dao.consultar()

    return render_template(
        "productos.html",
        productos=lista_productos,
        clave_busqueda=clave_busqueda,
        busqueda_sin_resultados=bool(clave_busqueda and not lista_productos),
    )


@app.route("/productos/nuevo", methods=["GET", "POST"])
@login_required
def productos_nuevo():
    if request.method == "GET":
        return render_template("producto_form.html", valores={})

    valores = {
        campo: request.form.get(campo, "")
        for campo in ("clave", "descripcion", "unidad", "precio", "existencia")
    }
    try:
        datos = validar_datos_producto(valores)
    except ValueError as error:
        flash(str(error), "warning")
        return render_template("producto_form.html", valores=valores)

    try:
        mensaje = ProductoDAO().insertar(
            clave=datos["clave"],
            descripcion=datos["descripcion"],
            unidad=datos["unidad"],
            precio=datos["precio"],
            existencia=datos["existencia"],
        )
    except psycopg.errors.RaiseException as error:
        mensaje_error = error.diag.message_primary if error.diag else None
        flash(mensaje_error or "El procedimiento rechazó el producto.", "danger")
        return render_template("producto_form.html", valores=valores)
    except psycopg.errors.UniqueViolation:
        flash(f"Ya existe un producto con la clave {datos['clave']}.", "danger")
        return render_template("producto_form.html", valores=valores)
    except psycopg.Error:
        current_app.logger.exception("Error de base de datos al insertar un producto.")
        flash("No se pudo guardar el producto por un error de base de datos.", "danger")
        return render_template("producto_form.html", valores=valores)

    flash(mensaje, "success")
    return redirect(url_for("productos"))


@app.route("/productos/editar/<string:clave>", methods=["GET", "POST"])
@login_required
def productos_editar(clave: str):
    producto_dao = ProductoDAO()
    producto = producto_dao.buscar(clave)
    if producto is None:
        flash(f"No se encontró el producto con clave {clave}.", "danger")
        return redirect(url_for("productos"))

    if request.method == "GET":
        return render_template(
            "producto_form.html",
            producto=producto,
            valores=producto,
        )

    valores = {
        campo: request.form.get(campo, "")
        for campo in ("clave", "descripcion", "unidad", "precio", "existencia")
    }
    valores["clave"] = producto["clave"]

    try:
        datos = validar_datos_producto(valores)
    except ValueError as error:
        flash(str(error), "warning")
        return render_template(
            "producto_form.html",
            producto=producto,
            valores=valores,
        )

    try:
        mensaje = producto_dao.modificar(
            clave=producto["clave"],
            descripcion=datos["descripcion"],
            unidad=datos["unidad"],
            precio=datos["precio"],
            existencia=datos["existencia"],
        )
    except psycopg.errors.RaiseException as error:
        mensaje_error = error.diag.message_primary if error.diag else None
        flash(mensaje_error or "El procedimiento rechazó los cambios.", "danger")
        return render_template(
            "producto_form.html",
            producto=producto,
            valores=valores,
        )
    except psycopg.errors.UniqueViolation:
        flash(f"Ya existe un producto con la clave {producto['clave']}.", "danger")
        return render_template(
            "producto_form.html",
            producto=producto,
            valores=valores,
        )
    except psycopg.Error:
        current_app.logger.exception("Error de base de datos al modificar un producto.")
        flash("No se pudo modificar el producto por un error de base de datos.", "danger")
        return render_template(
            "producto_form.html",
            producto=producto,
            valores=valores,
        )

    flash(mensaje, "success")
    return redirect(url_for("productos"))


@app.route("/productos/eliminar/<string:clave>", methods=["POST"])
@login_required
def productos_eliminar(clave: str):
    try:
        mensaje = ProductoDAO().eliminar(clave)
    except psycopg.errors.RaiseException as error:
        mensaje_error = error.diag.message_primary if error.diag else None
        flash(mensaje_error or "El procedimiento rechazó la eliminación.", "danger")
    except psycopg.Error:
        current_app.logger.exception("Error de base de datos al eliminar un producto.")
        flash("No se pudo eliminar el producto por un error de base de datos.", "danger")
    else:
        flash(mensaje, "success")

    return redirect(url_for("productos"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        nickname = request.form.get("nickname", "")
        password = request.form.get("password", "")
        usuario = UsuarioDAO().validar(nickname, password)

        if usuario is not None:
            session.clear()
            session["nickname"] = usuario["nickname"]
            session["nombre"] = usuario["nombre"]
            nombre = usuario["nombre"] or usuario["nickname"]
            flash(f"Bienvenido, {nombre}.", "success")
            return redirect(url_for("productos"))

        flash("Nickname o contraseña incorrectos.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Has cerrado sesión correctamente.", "info")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run()