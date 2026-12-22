"""Local account registration, sign-in, and password management."""

import re
import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_db

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
EMAIL_RE = re.compile(r"^[^\s@]{1,64}@[^\s@.]{1,190}(?:\.[^\s@.]{1,63})+$")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    error = None
    email = request.form.get("email", "").strip().lower() if request.method == "POST" else ""
    if request.method == "POST":
        password = request.form.get("password", "")
        if not EMAIL_RE.fullmatch(email):
            error = "Saisissez une adresse e-mail valide."
        elif len(password) < 12 or len(password) > 256:
            error = "Le mot de passe doit contenir entre 12 et 256 caractères."
        else:
            try:
                cursor = get_db().execute(
                    "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, datetime('now'))",
                    (email, generate_password_hash(password)),
                )
                get_db().commit()
            except sqlite3.IntegrityError:
                error = "Un compte existe déjà avec cette adresse."
            else:
                session.clear()
                session["user_id"] = cursor.lastrowid
                flash("Votre espace privé est prêt.", "success")
                return redirect(url_for("index"))
    return render_template("auth/register.html", email=email, error=error), 400 if error else 200


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    email = request.form.get("email", "").strip().lower() if request.method == "POST" else ""
    if request.method == "POST":
        account = get_db().execute("SELECT id, password_hash FROM users WHERE email = ?", (email,)).fetchone()
        if account is None or not check_password_hash(account["password_hash"], request.form.get("password", "")):
            error = "Adresse ou mot de passe incorrect."
        else:
            session.clear()
            session["user_id"] = account["id"]
            flash("Vous êtes connecté.", "success")
            return redirect(url_for("index"))
    return render_template("auth/login.html", email=email, error=error), 401 if error else 200


@auth_bp.post("/logout")
def logout():
    session.clear()
    flash("Vous êtes déconnecté.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/settings", methods=["GET", "POST"])
def settings():
    account = get_db().execute("SELECT id, email, password_hash FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if account is None:
        session.clear()
        return redirect(url_for("auth.login"))
    error = None
    if request.method == "POST":
        old_password = request.form.get("old_password", "")
        new_password = request.form.get("new_password", "")
        if not check_password_hash(account["password_hash"], old_password):
            error = "Le mot de passe actuel est incorrect."
        elif len(new_password) < 12 or len(new_password) > 256:
            error = "Le nouveau mot de passe doit contenir entre 12 et 256 caractères."
        else:
            get_db().execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), account["id"]))
            get_db().commit()
            flash("Mot de passe modifié.", "success")
            return redirect(url_for("auth.settings"))
    return render_template("auth/settings.html", account=account, error=error), 400 if error else 200
