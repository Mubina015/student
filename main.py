
# TOKEN = "9181421547:AAGSn8_UiwLMVmKWboHtkoMIzI1YHn1vbAg"


import telebot
import sqlite3
import threading
import os

from datetime import datetime
from flask import Flask, render_template, request, redirect, session, url_for
from telebot import types

# =========================
# SOZLAMALAR
# =========================

TOKEN = "9181421547:AAGSn8_UiwLMVmKWboHtkoMIzI1YHn1vbAg"

ADMIN_LOGIN = "admin"
ADMIN_PASSWORD = "123456"

bot = telebot.TeleBot(TOKEN)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")

# =========================
# DATABASE
# =========================

def db():
    conn = sqlite3.connect("students.db")
    conn.row_factory = sqlite3.Row
    return conn


with db() as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            subject TEXT,
            phone TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)

    # Eski bazaga subject ustunini qo'shish
    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(students)")
    ]

    if "subject" not in columns:
        conn.execute(
            "ALTER TABLE students ADD COLUMN subject TEXT"
        )

# =========================
# BOT HOLATLARI
# =========================

states = {}
names = {}
subjects_selected = {}

subjects = [
    "Matematika",
    "Ingliz tili",
    "Rus tili",
    "Fizika",
    "Kimyo",
    "Biologiya",
    "Informatika",
    "Boshqa"
]

# =========================
# TELEGRAM BOT
# =========================

@bot.message_handler(commands=["start"])
def start(message):
    uid = message.from_user.id

    states[uid] = "name"
    names.pop(uid, None)
    subjects_selected.pop(uid, None)

    bot.send_message(
        message.chat.id,
        "Assalomu alaykum! 📚\n\n"
        "O'quvchining ismini kiriting:",
        reply_markup=types.ReplyKeyboardRemove()
    )


# ISM OLISH
@bot.message_handler(
    func=lambda m: states.get(m.from_user.id) == "name"
)
def get_name(message):
    if not message.text or not message.text.strip():
        bot.send_message(message.chat.id, "Ismni kiriting!")
        return

    names[message.from_user.id] = message.text.strip()
    states[message.from_user.id] = "subject"

    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        row_width=2
    )

    for subject in subjects:
        keyboard.add(types.KeyboardButton(subject))

    bot.send_message(
        message.chat.id,
        "📚 O'quvchining fan yo'nalishini tanlang:",
        reply_markup=keyboard
    )


# FAN TANLASH
@bot.message_handler(
    func=lambda m: states.get(m.from_user.id) == "subject"
)
def get_subject(message):
    if message.text not in subjects:
        bot.send_message(
            message.chat.id,
            "Iltimos, ro'yxatdan fan tanlang."
        )
        return

    subjects_selected[message.from_user.id] = message.text
    states[message.from_user.id] = "phone"

    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=True
    )

    keyboard.add(
        types.KeyboardButton(
            "📞 Telefon raqamni yuborish",
            request_contact=True
        )
    )

    bot.send_message(
        message.chat.id,
        "📞 Telefon raqamingizni yuboring:",
        reply_markup=keyboard
    )


# TELEFON OLISH
@bot.message_handler(
    content_types=["contact"],
    func=lambda m: states.get(m.from_user.id) == "phone"
)
def get_phone(message):
    uid = message.from_user.id

    if not message.contact or message.contact.user_id != uid:
        bot.send_message(
            message.chat.id,
            "Iltimos, o'z telefon raqamingizni yuboring."
        )
        return

    name = names[uid]
    subject = subjects_selected[uid]
    phone = message.contact.phone_number

    date = datetime.now().strftime("%d.%m.%Y %H:%M")

    with db() as conn:
        conn.execute("""
            INSERT INTO students (name, subject, phone, date)
            VALUES (?, ?, ?, ?)
        """, (name, subject, phone, date))

    states.pop(uid, None)
    names.pop(uid, None)
    subjects_selected.pop(uid, None)

    bot.send_message(
        message.chat.id,
        "✅ O'quvchi muvaffaqiyatli ro'yxatdan o'tdi!\n\n"
        f"👤 Ism: {name}\n"
        f"📚 Fan: {subject}\n"
        f"📞 Telefon: {phone}\n"
        f"📅 Sana: {date}",
        reply_markup=types.ReplyKeyboardRemove()
    )


# =========================
# ADMIN LOGIN
# =========================

@app.route("/", methods=["GET", "POST"])
def login():

    if session.get("admin"):
        return redirect(url_for("students"))

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        if (
            username == ADMIN_LOGIN
            and password == ADMIN_PASSWORD
        ):
            session["admin"] = True
            return redirect(url_for("students"))

        return render_template(
            "base.html",
            login_error=True
        )

    return render_template(
        "base.html",
        login_error=False
    )


# =========================
# O'QUVCHILAR RO'YXATI
# =========================

@app.route("/students")
def students():

    if not session.get("admin"):
        return redirect("/")

    with db() as conn:
        data = conn.execute("""
            SELECT * FROM students
            ORDER BY id DESC
        """).fetchall()

    return render_template(
        "base.html",
        students=data,
        total=len(data)
    )


# =========================
# O'QUVCHINI O'CHIRISH
# =========================

@app.route("/delete/<int:id>", methods=["POST"])
def delete(id):

    if not session.get("admin"):
        return redirect("/")

    with db() as conn:
        conn.execute(
            "DELETE FROM students WHERE id=?",
            (id,)
        )

    return redirect("/students")


# =========================
# CHIQISH
# =========================

@app.route("/logout")
def logout():

    session.clear()
    return redirect("/")


# =========================
# ISHGA TUSHIRISH
# =========================

if __name__ == "__main__":

    threading.Thread(
        target=bot.infinity_polling,
        daemon=True
    ).start()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
