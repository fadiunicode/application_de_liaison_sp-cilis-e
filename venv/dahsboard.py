
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from flask_mail import Mail, Message
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, unset_jwt_cookies
from flask import make_response
import os
from datetime import datetime, timedelta  
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = 'your_secret_key'  
app.config['JWT_SECRET_KEY'] = 'your_jwt_secret_key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)  
app.config['JWT_TOKEN_LOCATION'] = ['cookies']
jwt = JWTManager(app)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = 'zaibafadila@gmail.com'  
app.config['MAIL_PASSWORD'] = 'vyoggeokfujgybyg'  
app.config['MAIL_DEFAULT_SENDER'] = 'zaibafadila@gmail.com'
from flask_mail import Mail, Message



mail = Mail(app)
DB_PATH = os.path.abspath("C:\\Users\\zaiba\\PROJETAlgTelecom\\venv\\users2.db")
@app.route('/')
def home():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password, created_at FROM users2")
    users = cursor.fetchall()
    conn.close()
    return render_template('dashboardsuperadmin.html', users=users)
@app.route('/add_user', methods=['POST'])
def add_user():
    username = request.form['username']
    email = request.form['email']  
    password = request.form['password']
    confirm_password = request.form['confirm_password']

    if password != confirm_password:
        flash("Les mots de passe ne correspondent pas", "danger")
        return redirect(url_for('home'))

    hashed_password = generate_password_hash(password)

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        cursor.execute(
            "INSERT INTO users2 (username, password, created_at) VALUES (?, ?, ?)",
            (username, hashed_password, created_at)
        )

        if '@corporate' in username:
            cursor.execute(
                "INSERT OR IGNORE INTO corporate_users (username, password, created_at) VALUES (?, ?, ?)",
                (username, hashed_password, created_at)
            )
        elif '@technique' in username:
            cursor.execute(
                "INSERT OR IGNORE INTO technique_users (username, password, created_at) VALUES (?, ?, ?)",
                (username, hashed_password, created_at)
            )
        elif '@commercial' in username:
            cursor.execute(
                "INSERT OR IGNORE INTO commercial_users (username, password, created_at) VALUES (?, ?, ?)",
                (username, hashed_password, created_at)
            )

        conn.commit()
        conn.close()

        # Envoi d'email
        msg = MIMEMultipart('alternative')
        msg['Subject'] = "Vos identifiants de connexion"
        msg['From'] = 'hello@demomailtrap.co'
        msg['To'] = email
        msg['Content-Type'] = 'text/html; charset=utf-8'
        msg['Content-Transfer-Encoding'] = '8bit'

        text = f"""\
Bonjour,

Vos identifiants de connexion sont :
- Nom d'utilisateur : {username}
- Mot de passe : {password}

Veuillez changer votre mot de passe après votre première connexion.

Cordialement,
L'équipe.
"""
        html = f"""\
<html>
  <body>
    <p>Bonjour,<br><br>
       Vos identifiants de connexion sont :<br>
       - <b>Nom d'utilisateur</b> : {username}<br>
       - <b>Mot de passe</b> : {password}<br><br>
       Veuillez changer votre mot de passe après votre première connexion.<br><br>
       Cordialement,<br>
       L'équipe.
    </p>
  </body>
</html>
"""

        part1 = MIMEText(text.encode('utf-8'), 'plain', 'utf-8')
        part2 = MIMEText(html.encode('utf-8'), 'html', 'utf-8')

        msg.attach(part1)
        msg.attach(part2)

        try:
            with smtplib.SMTP("live.smtp.mailtrap.io", 587) as server:
                server.starttls()
                server.login("api", "e926b716813890f42c37dd3b923a7257")
                server.sendmail(msg['From'], [msg['To']], msg.as_string().encode('utf-8'))
            flash("Utilisateur ajouté avec succès et email envoyé via Mailtrap.", "success")
        except Exception as e:
            flash(f"Utilisateur ajouté, mais échec de l'envoi de l'email via Mailtrap : {str(e)}", "warning")

    except Exception as e:
        flash(f"Erreur lors de l'ajout de l'utilisateur : {str(e)}", "danger")

    return redirect(url_for('home'))


@app.route('/extern')
def extern():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password, created_at FROM users2 WHERE username NOT LIKE '%@gmail%'")
    users = cursor.fetchall()
    conn.close()
    return render_template('Inetern.html', users=users)
@app.route('/reset_password', methods=['POST'])
def reset_password():
    user_id = request.form['user_id']
    flash(f"Mot de passe réinitialisé pour l'utilisateur ID {user_id}", "success")
    return redirect(url_for('home'))
@app.route('/interne')
def interne():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password, created_at FROM users2 WHERE username LIKE '%@gmail%'")
    users = cursor.fetchall()
    conn.close()
    return render_template('Inetern.html', users=users)

@app.route('/delete_user', methods=['POST'])
def delete_user():
    user_id = request.form.get('user_id')
    if not user_id:
        flash("Aucun utilisateur spécifié pour la suppression.", "danger")
        return redirect(url_for('home'))

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users2 WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

    flash(f"Utilisateur ID {user_id} supprimé avec succès.", "success")
    return redirect(url_for('home'))
if __name__ == '__main__':
    app.run(debug=True ,port=5005) 