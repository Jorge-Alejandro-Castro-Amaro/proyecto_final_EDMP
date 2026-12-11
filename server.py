import os
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path
from typing import Any, Callable

import psycopg
from dotenv import load_dotenv
from flask import Flask, current_app, flash, redirect, render_template, request, session, url_for

from modelo.dao.producto_dao import ProductoDAO
from modelo.dao.usuario_dao import UsuarioDAO


load_dotenv(Path(__file__).resolve().parent / ".env")

secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("Define FLASK_SECRET_KEY en el archivo .env.")

app = Flask(__name__)
app.config["SECRET_KEY"] = secret_key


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
    datos = {campo: valor.strip() for campo, valor in valores.items()}

    if any(not valor for valor in datos.values()):
        flash("Todos los campos son obligatorios.", "warning")
        return render_template("producto_form.html", valores=valores)

    if len(datos["clave"]) > 6:
        flash("La clave no puede tener más de 6 caracteres.", "warning")
        return render_template("producto_form.html", valores=valores)

    if len(datos["descripcion"]) > 80:
        flash("La descripción no puede tener más de 80 caracteres.", "warning")
        return render_template("producto_form.html", valores=valores)

    if len(datos["unidad"]) > 10:
        flash("La unidad no puede tener más de 10 caracteres.", "warning")
        return render_template("producto_form.html", valores=valores)

    try:
        precio = Decimal(datos["precio"])
    except InvalidOperation:
        flash("El precio debe ser un número válido.", "warning")
        return render_template("producto_form.html", valores=valores)

    if not precio.is_finite() or precio < 0:
        flash("El precio debe ser un número no negativo.", "warning")
        return render_template("producto_form.html", valores=valores)

    try:
        existencia = int(datos["existencia"])
    except ValueError:
        flash("La existencia debe ser un número entero.", "warning")
        return render_template("producto_form.html", valores=valores)

    if existencia < 0 or existencia > 2147483647:
        flash("La existencia debe estar entre 0 y 2147483647.", "warning")
        return render_template("producto_form.html", valores=valores)

    try:
        mensaje = ProductoDAO().insertar(
            clave=datos["clave"],
            descripcion=datos["descripcion"],
            unidad=datos["unidad"],
            precio=precio,
            existencia=existencia,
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


@app.route("/logout")
def logout():
    session.clear()
    flash("Has cerrado sesión correctamente.", "info")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run()