import os
from functools import wraps
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for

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