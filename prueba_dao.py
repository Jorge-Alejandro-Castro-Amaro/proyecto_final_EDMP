from decimal import Decimal
from uuid import uuid4

from modelo.dao.producto_dao import ProductoDAO


def main() -> None:
    dao = ProductoDAO()
    clave = f"T{uuid4().hex[:5].upper()}"

    print("Productos registrados:")
    for producto in dao.consultar():
        print(producto)

    print(f"\nInsertando producto de prueba ({clave}):")
    print(
        dao.insertar(
            clave=clave,
            descripcion="Producto de prueba DAO",
            unidad="pieza",
            precio=Decimal("10.50"),
            existencia=5,
        )
    )

    print("\nModificando producto de prueba:")
    print(
        dao.modificar(
            clave=clave,
            descripcion="Producto de prueba modificado",
            unidad="caja",
            precio=Decimal("12.75"),
            existencia=8,
        )
    )

    print("\nBuscando producto modificado:")
    producto = dao.buscar(clave)
    if producto is None:
        raise RuntimeError(f"No se encontró el producto de prueba {clave}.")
    print(producto)

    print("\nEliminando producto de prueba:")
    print(dao.eliminar(clave))


if __name__ == "__main__":
    main()
