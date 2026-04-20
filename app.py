from flask import Flask, render_template, request, redirect, session, Response
import sqlite3
import csv
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret123"

# ================= DATABASE =================
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()

    # tabel penerima
    conn.execute('''
        CREATE TABLE IF NOT EXISTS penerima (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT,
            nik TEXT,
            alamat TEXT,
            jenis_bantuan TEXT,
            status TEXT
        )
    ''')

    # tabel user
    conn.execute('''
        CREATE TABLE IF NOT EXISTS user (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    ''')

    # tambah default user (kalau belum ada)
    cek = conn.execute("SELECT * FROM user WHERE username='admin'").fetchone()
    if not cek:
        conn.execute("INSERT INTO user (username, password, role) VALUES (?,?,?)",
                     ("admin", generate_password_hash("123"), "admin"))

    cek2 = conn.execute("SELECT * FROM user WHERE username='petugas'").fetchone()
    if not cek2:
        conn.execute("INSERT INTO user (username, password, role) VALUES (?,?,?)",
                     ("petugas", generate_password_hash("123"), "petugas"))

    conn.commit()
    conn.close()

# ================= AUTH =================
def cek_login():
    return 'login' in session

def cek_admin():
    return session.get('role') == 'admin'

# ================= LOGIN =================
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        user = conn.execute("SELECT * FROM user WHERE username=?", (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['login'] = True
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect('/')
        else:
            return render_template("login.html", error="Login gagal!")

    return render_template("login.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ================= HALAMAN UTAMA =================
@app.route('/')
def index():
    if not cek_login():
        return redirect('/login')

    keyword = request.args.get('q')
    conn = get_db()

    if keyword:
        data = conn.execute(
            "SELECT * FROM penerima WHERE nama LIKE ? OR nik LIKE ?",
            ('%' + keyword + '%', '%' + keyword + '%')
        ).fetchall()
    else:
        data = conn.execute("SELECT * FROM penerima").fetchall()

    conn.close()
    return render_template("index.html", data=data, role=session['role'])

# ================= TAMBAH =================
@app.route('/tambah', methods=['GET','POST'])
def tambah():
    if not cek_login():
        return redirect('/login')

    if request.method == 'POST':
        nama = request.form['nama']
        nik = request.form['nik']
        alamat = request.form['alamat']
        jenis = request.form['jenis']

        conn = get_db()

        cek = conn.execute("SELECT * FROM penerima WHERE nik=?", (nik,)).fetchone()
        if cek:
            return "NIK sudah terdaftar!"

        conn.execute(
            "INSERT INTO penerima (nama, nik, alamat, jenis_bantuan, status) VALUES (?,?,?,?,?)",
            (nama, nik, alamat, jenis, "Belum Disalurkan")
        )
        conn.commit()
        conn.close()

        return redirect('/')

    return render_template("tambah.html")

# ================= UPDATE (ADMIN ONLY) =================
@app.route('/update/<int:id>')
def update(id):
    if not cek_login():
        return redirect('/login')

    if not cek_admin():
        return "Akses ditolak!"

    conn = get_db()
    conn.execute("UPDATE penerima SET status='Sudah Disalurkan' WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect('/')

# ================= HAPUS (ADMIN ONLY) =================
@app.route('/hapus/<int:id>')
def hapus(id):
    if not cek_login():
        return redirect('/login')

    if not cek_admin():
        return "Akses ditolak!"

    conn = get_db()
    conn.execute("DELETE FROM penerima WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect('/')

# ================= LAPORAN =================
@app.route('/laporan')
def laporan():
    if not cek_login():
        return redirect('/login')

    conn = get_db()

    data = conn.execute("SELECT * FROM penerima").fetchall()

    total = conn.execute("SELECT COUNT(*) FROM penerima").fetchone()[0]
    sudah = conn.execute("SELECT COUNT(*) FROM penerima WHERE status='Sudah Disalurkan'").fetchone()[0]
    belum = conn.execute("SELECT COUNT(*) FROM penerima WHERE status='Belum Disalurkan'").fetchone()[0]

    conn.close()

    return render_template("laporan.html",
                           data=data,
                           total=total,
                           sudah=sudah,
                           belum=belum)

# ================= DOWNLOAD CSV =================
@app.route('/download')
def download():
    if not cek_login():
        return redirect('/login')

    conn = get_db()
    data = conn.execute("SELECT * FROM penerima").fetchall()
    conn.close()

    def generate():
        yield 'Nama,NIK,Alamat,Jenis,Status\n'
        for d in data:
            yield f"{d['nama']},{d['nik']},{d['alamat']},{d['jenis_bantuan']},{d['status']}\n"

    return Response(generate(),
                    mimetype='text/csv',
                    headers={"Content-Disposition": "attachment;filename=laporan.csv"})

# ================= RUN =================
if __name__ == '__main__':
    init_db()
    app.run(debug=True)