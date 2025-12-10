from flask import Flask, render_template, request, redirect, session, send_from_directory
from flask_mail import Mail, Message
import sqlite3
from datetime import datetime
import os
import json
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'flor4365'

# ---------------------------
# CONFIGURACIÓN CORREO
# ---------------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USER', 'esteticalyf@gmail.com')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASS', 'wbll qoso ikqj yffp')
app.config['MAIL_DEFAULT_SENDER'] = 'esteticalyf@gmail.com'

mail = Mail(app)

# ---------------------------
# CONFIG ALIAS / CBU / TITULAR / DNI
# ---------------------------
CONFIG_FILE = "config.json"

def cargar_config():
    if not os.path.exists(CONFIG_FILE):
        return {"alias": "", "cbu": "", "titular": "", "dni": "", "monto_transferencia": 2000}
    with open(CONFIG_FILE, "r") as f:
        config = json.load(f)
        if "monto_transferencia" not in config:
            config["monto_transferencia"] = 2000
        return config

def guardar_config(alias, cbu, titular, dni, monto_transferencia):
    with open(CONFIG_FILE, "w") as f:
        json.dump({
            "alias": alias,
            "cbu": cbu,
            "titular": titular,
            "dni": dni,
            "monto_transferencia": monto_transferencia
        }, f, indent=4)

@app.route('/admin/configuracion', methods=['POST'])
def admin_configuracion():
    if not session.get('admin'):
        return redirect('/login')

    alias = request.form['alias']
    cbu = request.form['cbu']
    titular = request.form['titular']
    dni = request.form['dni']
    monto = request.form.get('monto_transferencia', 2000)

    try:
        monto = float(monto)
    except ValueError:
        monto = 2000

    guardar_config(alias, cbu, titular, dni, monto)

    return redirect('/admin')


# ---------------------------
# BASE DE DATOS
# ---------------------------
def init_db():
    with sqlite3.connect("turnos.db") as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS turnos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                numero TEXT NOT NULL,
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                servicio TEXT NOT NULL,
                creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
                comprobante TEXT
            )
        ''')

init_db()

# ---------------------------
# CARPETA PARA COMPROBANTES (ruta absoluta)
# ---------------------------
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static/comprobantes")
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# ---------------------------
# VER COMPROBANTES
# ---------------------------
@app.route("/comprobante/<path:filename>")
def ver_comprobante(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

# ---------------------------
# INICIO
# ---------------------------
@app.route('/')
def redirigir_a_turnos():
    return redirect('/inicio')

@app.route('/inicio')
def inicio():
    return render_template('inicio.html')

@app.route('/servicios')
def servicios():
    return render_template('servicios.html')

# ---------------------------
# RESERVA DE TURNOS
# ---------------------------
@app.route('/esteticalyfturnos', methods=['GET', 'POST'])
def index():
    config = cargar_config()

    if request.method == 'POST':
        nombre = request.form['nombre']
        numero = request.form['numero']
        fecha = request.form['fecha']
        hora = request.form['hora']
        servicio = request.form.get('servicio')

        if not servicio:
            return render_template('index.html', error="Debe seleccionar un servicio.")

        try:
            fecha_obj = datetime.strptime(fecha, "%Y-%m-%d")
        except ValueError:
            return render_template('index.html', error="Fecha inválida.")

        if fecha_obj.weekday() == 6:
            return render_template('index.html', error="No se trabaja los domingos.")

        with sqlite3.connect("turnos.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM turnos WHERE fecha = ? AND hora = ? AND servicio = ?",
                           (fecha, hora, servicio))
            if cursor.fetchone():
                return render_template('index.html', error=f"El turno para {servicio} a las {hora} ya está reservado.")

        session['nuevo_turno'] = {
            'nombre': nombre,
            'numero': numero,
            'fecha': fecha,
            'hora': hora,
            'servicio': servicio
        }

        return render_template(
            'transferencia.html',
            turno=session['nuevo_turno'],
            alias=config["alias"],
            cbu=config["cbu"],
            titular=config["titular"],
            dni=config["dni"],
            monto_transferencia=config["monto_transferencia"]
        )

    return render_template('index.html', alias=config["alias"], cbu=config["cbu"])

# ---------------------------
# CONFIRMAR TURNOS
# ---------------------------
@app.route('/confirmado', methods=['POST'])
def confirmado():
    turno = session.get('nuevo_turno')
    if not turno:
        return redirect('/esteticalyfturnos')

    comprobante = request.files.get("comprobante")
    nombre_archivo = None

    if comprobante and comprobante.filename != "":
        filename = secure_filename(comprobante.filename)
        nombre_archivo = datetime.now().strftime("%Y%m%d%H%M%S_") + filename
        comprobante.save(os.path.join(UPLOAD_FOLDER, nombre_archivo))

    with sqlite3.connect("turnos.db") as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO turnos (nombre, numero, fecha, hora, servicio, creado_en, comprobante)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            turno['nombre'],
            turno['numero'],
            turno['fecha'],
            turno['hora'],
            turno['servicio'],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            nombre_archivo
        ))
        conn.commit()

    try:
        msg = Message("🗓️ Nuevo turno confirmado", recipients=['esteticalyf@gmail.com'])
        msg.body = f"""
Nuevo turno confirmado:

👤 Nombre: {turno['nombre']}
📱 Número: {turno['numero']}
🛎️ Servicio: {turno['servicio']}
📆 Fecha: {turno['fecha']}
🕒 Hora: {turno['hora']}
        """
        mail.send(msg)
    except Exception as e:
        print("Error al enviar correo:", e)

    session.pop('nuevo_turno', None)
    return render_template('exito.html', mensaje="Turno agendado con éxito.")

# ---------------------------
# PANEL ADMIN
# ---------------------------
@app.route('/admin')
def admin():
    if not session.get('admin'):
        return redirect('/login')

    config = cargar_config()

    with sqlite3.connect("turnos.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, nombre, numero, fecha, hora, servicio, creado_en, comprobante FROM turnos ORDER BY fecha, hora")
        turnos = cursor.fetchall()

    return render_template(
        'admin.html',
        turnos=turnos,
        alias=config["alias"],
        cbu=config["cbu"],
        titular=config["titular"],
        dni=config["dni"],
        monto_transferencia=config.get("monto_transferencia", 2000)
    )

# ---------------------------
# ADMIN AGREGAR
# ---------------------------
@app.route('/admin/agregar', methods=['POST'])
def admin_agregar():
    if not session.get('admin'):
        return redirect('/login')

    nombre = request.form['nombre']
    numero = request.form['numero']
    fecha = request.form['fecha']
    hora = request.form['hora']
    servicio = request.form.get('servicio')

    with sqlite3.connect("turnos.db") as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO turnos (nombre, numero, fecha, hora, servicio, creado_en)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (nombre, numero, fecha, hora, servicio, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()

    return redirect('/admin')

# ---------------------------
# ADMIN BORRAR
# ---------------------------
@app.route('/admin/borrar', methods=['POST'])
def admin_borrar():
    if not session.get('admin'):
        return redirect('/login')

    turno_id = request.form['id']

    with sqlite3.connect("turnos.db") as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM turnos WHERE id = ?", (turno_id,))
        conn.commit()

    return redirect('/admin')

# ---------------------------
# LOGIN ADMIN
# ---------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        usuario = request.form['usuario']
        contrasena = request.form['contrasena']
        if usuario == 'admin' and contrasena == 'flor4365':
            session['admin'] = True
            return redirect('/admin')
        else:
            error = 'Credenciales incorrectas'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('admin', None)
    return redirect('/')

# ---------------------------
# RUN
# ---------------------------
if __name__ == '__main__':
    app.run()
