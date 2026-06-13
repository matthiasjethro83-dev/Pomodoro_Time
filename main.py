import customtkinter as ctk
import sqlite3
from datetime import datetime
from PIL import Image, ImageTk, ImageDraw
import threading
from playsound import playsound

# === DATABASE SETUP ===
conn = sqlite3.connect("pomodoro.db")
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS riwayat (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipe TEXT,
        durasi INTEGER,
        selesai_pada TEXT
    )
""")
conn.commit()

# === PENGATURAN DASAR ===
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# === WINDOW UTAMA ===
app = ctk.CTk()
app.title("Pomodoro Timer")
app.geometry("800x580")
app.resizable(False, False)
BG = "#f9f9f9"

# === LAYOUT UTAMA ===
frame_kiri = ctk.CTkFrame(app, width=520, height=580, corner_radius=0, fg_color=BG)
frame_kiri.pack(side="left", fill="both")
frame_kiri.pack_propagate(False)

frame_kanan = ctk.CTkFrame(app, width=280, height=580, corner_radius=0, fg_color="#f0f0f0")
frame_kanan.pack(side="right", fill="both")
frame_kanan.pack_propagate(False)

# === VARIABEL ===
pilihan_durasi = [5, 1, 5, 15, 25, 50]  # index 0 = 5 detik test
pilihan_label  = ["5 dtk", "1 mnt", "5 mnt", "15 mnt", "25 mnt", "50 mnt"]
pilihan_detik  = [5, 60, 300, 900, 1500, 3000]
index_durasi = 4  # default 25 menit
durasi_default = pilihan_detik[index_durasi]
sisa_waktu = durasi_default
timer_jalan = False
timer_id = None
mode_tanaman = False
sesi_istirahat = False
gif_frames = []
gif_index = 0
gif_id = None
RADIUS = 130

# === FUNGSI UTILITAS ===
def format_waktu(detik):
    menit = detik // 60
    detik = detik % 60
    return f"{menit:02d}:{detik:02d}"

def durasi_istirahat():
    return pilihan_detik[index_durasi] // 2

def putar_notif():
    try:
        threading.Thread(target=lambda: playsound("notif.mp3"), daemon=True).start()
    except:
        pass

# === CROP GIF LINGKARAN ===
def crop_circle(img, size):
    img = img.convert("RGBA")
    img = img.resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size, size), fill=255)
    result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    result.paste(img, (0, 0), mask)
    return result

def load_gif(path):
    global gif_frames
    size = (RADIUS * 2) - 20
    try:
        gif = Image.open(path)
        gif_frames = []
        for frame in range(gif.n_frames):
            gif.seek(frame)
            cropped = crop_circle(gif.copy(), size)
            gif_frames.append(ImageTk.PhotoImage(cropped))
    except:
        gif_frames = []

load_gif("istirahat.gif")

# === CANVAS ===
CANVAS_SIZE = 340
CENTER = CANVAS_SIZE // 2
MARGIN = 20

canvas = ctk.CTkCanvas(frame_kiri, width=CANVAS_SIZE, height=CANVAS_SIZE,
                        bg=BG, highlightthickness=0, bd=0)
canvas.place(relx=0.44, rely=0.5, anchor="center")

canvas.create_oval(MARGIN, MARGIN, CANVAS_SIZE - MARGIN, CANVAS_SIZE - MARGIN,
                   outline="#e0e0e0", width=12, fill=BG)
progress_arc = canvas.create_arc(MARGIN, MARGIN, CANVAS_SIZE - MARGIN, CANVAS_SIZE - MARGIN,
                                  start=90, extent=360, outline="#3b82f6", width=12, style="arc")
label_tengah = canvas.create_text(CENTER, CENTER, text=format_waktu(sisa_waktu),
                                   font=("Arial", 52, "bold"), fill="#2d2d2d")
label_gif = canvas.create_image(CENTER, CENTER, anchor="center")

# === LABEL SESI ===
label_sesi = ctk.CTkLabel(frame_kiri, text="🍅 Sesi Fokus",
                           font=("Arial", 21, "bold"),
                           text_color="#3b82f6", fg_color=BG)
label_sesi.place(relx=0.44, rely=0.1, anchor="center")

# === UPDATE ARC ===
def update_arc():
    sisa = sisa_waktu / durasi_default
    extent = sisa * 360
    warna = "#10b981" if sesi_istirahat else "#3b82f6"
    canvas.itemconfig(progress_arc, extent=extent, outline=warna)

    if sesi_istirahat and gif_frames:
        canvas.itemconfigure(label_tengah, text="")
    elif mode_tanaman and not sesi_istirahat:
        tanaman = ["🌱", "🌿", "🪴", "🌳", "🎋"]
        progress = 1 - (sisa_waktu / durasi_default)
        index = int(progress * (len(tanaman) - 1))
        canvas.itemconfigure(label_tengah, text=tanaman[index], font=("Arial", 64))
        canvas.itemconfigure(label_gif, image="")
    else:
        canvas.itemconfigure(label_tengah, text=format_waktu(sisa_waktu),
                              font=("Arial", 52, "bold"), fill="#2d2d2d")
        canvas.itemconfigure(label_gif, image="")

# === GIF PLAYER ===
def play_gif():
    global gif_index, gif_id
    if gif_frames and sesi_istirahat:
        canvas.itemconfigure(label_gif, image=gif_frames[gif_index])
        gif_index = (gif_index + 1) % len(gif_frames)
        gif_id = app.after(50, play_gif)

def stop_gif():
    global gif_id, gif_index
    if gif_id:
        app.after_cancel(gif_id)
        gif_id = None
    gif_index = 0
    canvas.itemconfigure(label_gif, image="")

# === FUNGSI TIMER ===
def update_timer():
    global sisa_waktu, timer_jalan, timer_id
    if timer_jalan and sisa_waktu > 0:
        sisa_waktu -= 1
        update_arc()
        timer_id = app.after(1000, update_timer)
    elif sisa_waktu == 0:
        timer_jalan = False
        if not sesi_istirahat:
            simpan_riwayat("Fokus", pilihan_detik[index_durasi] // 60)
            load_riwayat()
            putar_notif()
            mulai_istirahat()
        else:
            selesai_istirahat()

def start_pause_timer():
    global timer_jalan
    if not timer_jalan:
        timer_jalan = True
        btn_start.configure(text="Pause")
        update_timer()
    else:
        timer_jalan = False
        btn_start.configure(text="Lanjut")

def reset_timer():
    global sisa_waktu, timer_jalan, timer_id, sesi_istirahat, durasi_default
    if timer_id:
        app.after_cancel(timer_id)
    stop_gif()
    timer_jalan = False
    sesi_istirahat = False
    durasi_default = pilihan_detik[index_durasi]
    sisa_waktu = durasi_default
    btn_start.configure(text="Start")
    label_sesi.configure(text="🍅 Sesi Fokus", text_color="#3b82f6")
    canvas.itemconfig(progress_arc, outline="#3b82f6")
    update_arc()

def mulai_istirahat():
    global sisa_waktu, timer_jalan, sesi_istirahat, durasi_default
    sesi_istirahat = True
    durasi_default = durasi_istirahat()
    sisa_waktu = durasi_default
    timer_jalan = True
    label_sesi.configure(text="☕ Istirahat", text_color="#10b981")
    btn_start.configure(text="Pause")
    if gif_frames:
        play_gif()
    update_timer()

def selesai_istirahat():
    global sesi_istirahat, durasi_default, sisa_waktu
    stop_gif()
    sesi_istirahat = False
    durasi_default = pilihan_detik[index_durasi]
    sisa_waktu = durasi_default
    btn_start.configure(text="Start")
    label_sesi.configure(text="🍅 Sesi Fokus", text_color="#3b82f6")
    canvas.itemconfigure(label_tengah, text=format_waktu(sisa_waktu),
                          font=("Arial", 52, "bold"), fill="#2d2d2d")
    canvas.itemconfigure(label_gif, image="")
    canvas.itemconfig(progress_arc, extent=360, outline="#3b82f6")
    simpan_riwayat("Istirahat", durasi_istirahat() // 60)
    load_riwayat()

# === ARROW DURASI ===
def update_label_durasi():
    label_durasi.configure(text=pilihan_label[index_durasi])

def durasi_naik():
    global index_durasi
    index_durasi = (index_durasi + 1) % len(pilihan_detik)
    reset_timer()
    update_label_durasi()

def durasi_turun():
    global index_durasi
    index_durasi = (index_durasi - 1) % len(pilihan_detik)
    reset_timer()
    update_label_durasi()

frame_arrow = ctk.CTkFrame(frame_kiri, fg_color=BG)
frame_arrow.place(relx=0.88, rely=0.5, anchor="center")

btn_naik = ctk.CTkButton(frame_arrow, text="▲", width=44, height=36,
                          fg_color="#e0e0e0", text_color="#2d2d2d",
                          hover_color="#d0d0d0", command=durasi_naik)
btn_naik.pack(pady=(0, 4))

label_durasi = ctk.CTkLabel(frame_arrow, text=pilihan_label[index_durasi],
                             font=("Arial", 16, "bold"), text_color="#2d2d2d",
                             fg_color=BG, justify="center")
label_durasi.pack(pady=4)

btn_turun = ctk.CTkButton(frame_arrow, text="▼", width=44, height=36,
                           fg_color="#e0e0e0", text_color="#2d2d2d",
                           hover_color="#d0d0d0", command=durasi_turun)
btn_turun.pack(pady=(4, 0))

# === TOGGLE MODE ===
def toggle_mode():
    global mode_tanaman
    mode_tanaman = not mode_tanaman
    btn_mode.configure(text="🕐 Mode Timer" if mode_tanaman else "🌱 Mode Tanaman")
    update_arc()

# === TOMBOL AKSI ===
frame_tombol = ctk.CTkFrame(frame_kiri, fg_color=BG)
frame_tombol.place(relx=0.44, rely=0.92, anchor="center")

btn_start = ctk.CTkButton(frame_tombol, text="Start", width=110,
                           height=38, font=("Arial", 14, "bold"),
                           command=start_pause_timer)
btn_start.pack(side="left", padx=8)

btn_reset = ctk.CTkButton(frame_tombol, text="Reset", width=110,
                           height=38, font=("Arial", 14, "bold"),
                           fg_color="gray", command=reset_timer)
btn_reset.pack(side="left", padx=8)

btn_mode = ctk.CTkButton(frame_tombol, text="🌱 Mode Tanaman", width=150,
                          height=38, font=("Arial", 14, "bold"),
                          fg_color="#10b981", command=toggle_mode)
btn_mode.pack(side="left", padx=8)

# === DATABASE ===
def simpan_riwayat(tipe, durasi):
    waktu = datetime.now().strftime("%d/%m/%Y %H:%M")
    cursor.execute("INSERT INTO riwayat (tipe, durasi, selesai_pada) VALUES (?, ?, ?)",
                   (tipe, durasi, waktu))
    conn.commit()

def load_riwayat():
    for widget in frame_riwayat.winfo_children():
        widget.destroy()
    cursor.execute("SELECT tipe, durasi, selesai_pada FROM riwayat ORDER BY id DESC LIMIT 10")
    rows = cursor.fetchall()
    if not rows:
        ctk.CTkLabel(frame_riwayat, text="Belum ada sesi.", text_color="gray",
                     font=("Arial", 13)).pack(pady=10)
        return
    for row in rows:
        ikon = "🍅" if row[0] == "Fokus" else "☕"
        teks = f"{ikon} {row[1]} mnt — {row[2]}"
        ctk.CTkLabel(frame_riwayat, text=teks, font=("Arial", 13),
                     text_color="#2d2d2d", anchor="w").pack(anchor="w", padx=10, pady=3)

# === UI RIWAYAT ===
ctk.CTkLabel(frame_kanan, text="📋 Riwayat Sesi", font=("Arial", 16, "bold"),
             text_color="#2d2d2d").pack(pady=(20, 5))

frame_riwayat = ctk.CTkScrollableFrame(frame_kanan, width=240, height=440, fg_color="#f0f0f0")
frame_riwayat.pack(padx=10, pady=5)

load_riwayat()

# === JALANKAN ===
app.mainloop()