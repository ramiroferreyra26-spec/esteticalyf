import sqlite3

with sqlite3.connect("turnos.db") as conn:
    cursor = conn.cursor()

    # Agregar columna para comprobante (si no existe)
    try:
        cursor.execute("ALTER TABLE turnos ADD COLUMN comprobante TEXT")
        print("✔ Columna 'comprobante' agregada.")
    except:
        print("ℹ La columna 'comprobante' ya existe.")

    conn.commit()

print("Base de datos actualizada correctamente.")
