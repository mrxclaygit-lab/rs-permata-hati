from flask import Flask, render_template, request, redirect, url_for,flash,session
from sqlalchemy import func
from flask_sqlalchemy import SQLAlchemy
# Tambahkan ini di paling atas bersama import lainnya
import pandas as pd
from werkzeug.security import generate_password_hash, check_password_hash
from fpdf import FPDF
from flask import send_file
import io
from datetime import datetime

app = Flask(__name__)
# --- INI DIA KUNCINYA ---
app.secret_key = "rs_permata_2026" 
# ------------------------


# Konfigurasi Database (akan jadi file rs_permata.db)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///rs_permata.db'
db = SQLAlchemy(app)

# Membuat Model (Tabel Database)
class Pasien(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    keluhan = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(50), default='Menunggu')

# Model untuk Tabel User
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False) # Kita buat panjang untuk menampung kode acak
class RekamMedis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    keluhan = db.Column(db.Text, nullable=False)
    diagnosa = db.Column(db.Text)
    tindakan = db.Column(db.Text)
    tanggal = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Hubungkan ke Pasien
    pasien_id = db.Column(db.Integer, db.ForeignKey('pasien.id'), nullable=False)



@app.route('/')
def index():
    # CEK APAKAH SUDAH LOGIN?
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    # Ambil parameter dari URL
    search_query = request.args.get('search', '')
    status_filter = request.args.get('status', '')

    # Mulai Query Dasar
    query = Pasien.query

    # Jika ada pencarian nama
    if search_query:
        query = query.filter(Pasien.nama.like(f"%{search_query}%"))
    
    # Jika ada filter status
    if status_filter:
        query = query.filter_by(status=status_filter)

    # Urutkan berdasarkan ID terbaru
    daftar_pasien = query.order_by(Pasien.id.desc()).all()

     # Hitung Statistik
    total = Pasien.query.count()
    menunggu = Pasien.query.filter_by(status='Menunggu').count()
    selesai = Pasien.query.filter_by(status='Selesai').count()
    diperiksa = Pasien.query.filter_by(status='Diperiksa').count()

    # HITUNG KELUHAN TERBANYAK (Top 5)
    statistik_keluhan = db.session.query(
        Pasien.keluhan, func.count(Pasien.keluhan)
    ).group_by(Pasien.keluhan).order_by(func.count(Pasien.keluhan).desc()).limit(5).all()
    
    # Pisahkan label dan datanya untuk dikirim ke Chart.js
    labels_keluhan = [row[0] for row in statistik_keluhan]
    data_keluhan = [row[1] for row in statistik_keluhan]

    return render_template('index.html', 
                       labels_keluhan=labels_keluhan,
                       data_keluhan=data_keluhan,
                       daftar_pasien=daftar_pasien, 
                       total=total, 
                       menunggu=menunggu,
                       diperiksa=diperiksa,
                       selesai=selesai)

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_pasien(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    pasien = Pasien.query.get_or_404(id)
    
    if request.method == 'POST':
        pasien.nama = request.form.get('nama')
        pasien.keluhan = request.form.get('keluhan')
        pasien.status = request.form.get('status')
        
        db.session.commit()
        flash('Data pasien berhasil diperbarui!', 'success')
        return redirect(url_for('index'))
        
    return render_template('edit.html', pasien=pasien)

@app.route('/tambah', methods=['POST'])
def tambah_pasien():
    nama_baru = request.form.get('nama')
    keluhan_baru = request.form.get('keluhan')
    status_baru = request.form.get('status')
    
    # Simpan ke database
    pasien_baru = Pasien(nama=nama_baru, keluhan=keluhan_baru, status=status_baru)
    db.session.add(pasien_baru)
    db.session.commit()
    flash('Pasien berhasil didaftarkan!', 'success') # Tambahkan ini
    return redirect(url_for('index'))

@app.route('/hapus/<int:id>')
def hapus_pasien(id):
    pasien = Pasien.query.get_or_404(id)
    db.session.delete(pasien)
    db.session.commit()
    flash('Data pasien berhasil dihapus!', 'success') # Tambahkan ini
    return redirect(url_for('index'))

# Tambahkan route ini di bawah fitur hapus/selesail
@app.route('/export_excel')
def export_excel():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    # Ambil semua data pasien dari database
    daftar_pasien = Pasien.query.all()
    
    # Konversi data database ke format list of dictionary
    data = []
    for p in daftar_pasien:
        data.append({
            "ID": p.id,
            "Nama": p.nama,
            "Keluhan": p.keluhan,
            "Status": p.status
        })
    
    # Buat DataFrame Pandas
    df = pd.DataFrame(data)
    
    # Simpan ke memori (biar tidak memenuhi storage Termux)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Data Pasien')
    output.seek(0)
    
    return send_file(output, 
                     download_name="Laporan_Pasien_RS.xlsx", 
                     as_attachment=True)



@app.route('/selesai/<int:id>')
def selesai_pasien(id):
    pasien = Pasien.query.get_or_404(id)
    pasien.status = 'Selesai'
    db.session.commit()
    flash('Status berhasil diubah !', 'success') # Tambahkan ini
    return redirect(url_for('index'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username_input = request.form.get('username')
        password_input = request.form.get('password')
        
        # Cari user di database
        user = User.query.filter_by(username=username_input).first()
        
        # Cek apakah user ada DAN password-nya cocok
        if user and check_password_hash(user.password, password_input):
            session['logged_in'] = True
            session['username'] = user.username
            flash(f'Selamat datang, {user.username}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Username atau Password salah!', 'danger')
            
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('Anda telah keluar.', 'info')
    return redirect(url_for('login'))

@app.route('/cetak/<int:id>')
def cetak_kartu(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    pasien = Pasien.query.get_or_404(id)
    
    # Inisialisasi PDF (Ukuran Kecil / Kartu)
    pdf = FPDF(format=(80, 100)) # Lebar 80mm, Tinggi 100mm
    pdf.add_page()
    
    # Desain Kartu
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(0, 10, "RS PERMATA HATI", ln=True, align='C')
    pdf.set_font("Arial", '', 8)
    pdf.cell(0, 5, "Jl. Ir. Juanda, Kisaran", ln=True, align='C')
    pdf.line(10, 25, 70, 25) # Garis pemisah
    
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 10)
    pdf.cell(0, 7, f"NOMOR ANTREAN: {pasien.id}", ln=True, align='C')
    
    pdf.ln(5)
    pdf.set_font("Arial", '', 10)
    pdf.cell(0, 7, f"Nama: {pasien.nama}", ln=True)
    pdf.cell(0, 7, f"Keluhan: {pasien.keluhan}", ln=True)
    pdf.cell(0, 7, f"Waktu: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True)
    
    pdf.ln(10)
    pdf.set_font("Arial", 'I', 8)
    pdf.cell(0, 5, "Harap menunggu giliran dipanggil.", ln=True, align='C')

    # Kirim file PDF ke browser
    output = io.BytesIO()
    pdf_out = pdf.output(dest='S').encode('latin-1')
    output.write(pdf_out)
    output.seek(0)
    
    return send_file(output, download_name=f"antrean_{pasien.nama}.pdf", as_attachment=False)

@app.route('/pasien/<int:id>')
def detail_pasien(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    pasien = Pasien.query.get_or_404(id)
    # Ambil semua riwayat pasien ini, urutkan dari yang terbaru
    riwayat = RekamMedis.query.filter_by(pasien_id=id).order_by(RekamMedis.tanggal.desc()).all()
    
    return render_template('detail_pasien.html', pasien=pasien, riwayat=riwayat)

@app.route('/tambah_riwayat/<int:id>', methods=['POST'])
def tambah_riwayat(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    diagnosa = request.form.get('diagnosa')
    tindakan = request.form.get('tindakan')
    
    baru = RekamMedis(diagnosa=diagnosa, tindakan=tindakan, pasien_id=id, keluhan="")
    db.session.add(baru)
    db.session.commit()
    
    flash('Catatan medis berhasil ditambahkan!', 'success')
    return redirect(url_for('detail_pasien', id=id))


if __name__ == '__main__':
    # Membuat file database otomatis saat dijalankan pertama kali
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
