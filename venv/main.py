from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import re
import os
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, unset_jwt_cookies
from flask import make_response
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from datetime import datetime, timedelta  
from flask_socketio import SocketIO
from flask_jwt_extended import set_access_cookies
app = Flask(__name__)
app.secret_key = 'your_secret_key'  
app.config['JWT_SECRET_KEY'] = 'your_jwt_secret_key'  
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=20) 
app.config['JWT_TOKEN_LOCATION'] = ['cookies']  
app.config['JWT_COOKIE_CSRF_PROTECT'] = False 
app.config['JWT_COOKIE_SECURE'] = False 
app.config['JWT_SESSION_COOKIE'] = True
app.config['JWT_COOKIE_SAMESITE'] = 'Lax'
jwt = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins="*")
import sqlite3
def init_db():
    conn = None
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        print("Début de la création des tables...")

        # Table users2
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users2 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        print("Table users2 créée/vérifiée")

        # Ajout colonne created_at à users2 si absente
        cursor.execute("PRAGMA table_info(users2)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'created_at' not in columns:
            cursor.execute("ALTER TABLE users2 ADD COLUMN created_at TEXT")
            print("Colonne 'created_at' ajoutée à la table users2")

        # Autres tables utilisateurs
        cursor.execute('''CREATE TABLE IF NOT EXISTS commercial_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')

        cursor.execute('''CREATE TABLE IF NOT EXISTS corporate_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')

        cursor.execute('''CREATE TABLE IF NOT EXISTS technique_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')

        # Table notifications
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                message TEXT NOT NULL,
                status TEXT DEFAULT 'unread',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                liaison_id INTEGER,
                FOREIGN KEY(user_id) REFERENCES users2(id)
            )
        ''')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS devis_de_modif (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liaison_id INTEGER NOT NULL,
            notification_id INTEGER NOT NULL,
            date_devis DATE NOT NULL,
            validite INTEGER NOT NULL,
            montant_total REAL NOT NULL,
            details TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (liaison_id) REFERENCES liaisons(id),
            FOREIGN KEY (notification_id) REFERENCES modification_notifications(id)
        )
        ''')
        
        conn.commit()
        # Table contracts
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contracts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                liaison_id INTEGER NOT NULL,
                client_email TEXT NOT NULL,
                contract_content BLOB,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                statut_client TEXT DEFAULT 'en attente',
                contract_signe_content BLOB,
                FOREIGN KEY(liaison_id) REFERENCES liaisons(id)
            )
        ''')

        # Tables notifications de modification
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notification_modification (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                liaison_id INTEGER NOT NULL,
                nouvelle_extremite_a TEXT NOT NULL,
                nouvelle_extremite_b TEXT NOT NULL,
                date_demande DATETIME DEFAULT CURRENT_TIMESTAMP,
                statut TEXT DEFAULT 'unread',
                FOREIGN KEY(liaison_id) REFERENCES liaisons(id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notification_modification_technical (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                liaison_id INTEGER NOT NULL,
                nouvelle_extremite_a TEXT NOT NULL,
                nouvelle_extremite_b TEXT NOT NULL,
                date_demande DATETIME DEFAULT CURRENT_TIMESTAMP,
                statut TEXT DEFAULT 'unread',
                FOREIGN KEY(liaison_id) REFERENCES liaisons(id)
            )
        ''')

        print("Tables notifications et contrats créées/vérifiées")

        # Table liaisons
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS liaisons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                nom TEXT,
                email TEXT,
                telephone TEXT,
                adresse TEXT,
                extremite_a TEXT,
                extremite_b TEXT,
                institution TEXT,
                siret TEXT,
                type_liaison TEXT,
                temporaire TEXT,
                redondance TEXT,
                date_creation TEXT DEFAULT CURRENT_TIMESTAMP,
                faisabilitee TEXT,
                FOREIGN KEY(user_id) REFERENCES users2(id)
            )
        ''')
        print("Table liaisons créée/vérifiée")

        cursor.execute("PRAGMA table_info(liaisons)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'faisabilitee_modification' not in columns:
            cursor.execute("ALTER TABLE liaisons ADD COLUMN faisabilitee_modification TEXT DEFAULT 'en attente'")
            print("Colonne 'faisabilitee_modification' ajoutée à la table liaisons")
            cursor.execute("UPDATE liaisons SET faisabilitee_modification = 'en attente' WHERE faisabilitee_modification IS NULL")

        cursor.execute("UPDATE liaisons SET faisabilitee_modification = 'en attente' WHERE faisabilitee_modification IS NULL OR faisabilitee = 'non'")
        print("Les valeurs NULL et 'non' dans faisabilitee ont été remplacées par 'en attente'")
        cursor.execute("PrAGMA table_info(liaisons)")
        if 'demande_de_resiliation' not in columns:
                cursor.execute("ALTER TABLE liaisons ADD COLUMN demande_de_resiliation TEXT DEFAULT 'non'")
        print("Colonne 'demande_de_resiliation' ajoutée à la table liaisons")
        conn.commit()
        print("Toutes les tables ont été créées et mises à jour avec succès.")

    except sqlite3.Error as e:
        print(f"ERREUR SQLite lors de la création des tables: {e}")
    finally:
        if conn:
            conn.close()

            
@app.route('/')
def index():
    return render_template('index.html')
@app.route('/demande_modification', methods=['POST'])
def demande_modification():
    liaison_id = request.form['liaison_id']
    nouvelle_extremite_a = request.form['extremite_a']
    nouvelle_extremite_b = request.form['extremite_b']

    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO notification_modification 
        (liaison_id, nouvelle_extremite_a, nouvelle_extremite_b) 
        VALUES (?, ?, ?)
    ''', (liaison_id, nouvelle_extremite_a, nouvelle_extremite_b))
    conn.commit()
    conn.close()
    
    flash("Demande de modification envoyée avec succès!", "success")
    return redirect(url_for('modify'))  

@app.route('/espaceContracts')
def espacefacture():
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
        user = cursor.fetchone()

        if user:
            user_id = user[0]
            cursor.execute("""
                SELECT l.id, l.extremite_a, l.extremite_b, l.institution, 
                       l.faisabilitee as statut, c.id as contract_id, c.statut_client
                FROM liaisons l
                LEFT JOIN contracts c ON l.id = c.liaison_id
                WHERE l.user_id = ?
            """, (user_id,))
            
            columns = [column[0] for column in cursor.description]
            demandes = [dict(zip(columns, row)) for row in cursor.fetchall()]
        else:
            demandes = []

        conn.close()
        return render_template('espacecontract.html', demandes=demandes)

    except Exception as e:
        flash("Votre session est expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response

@app.route('/tableau')
def tableau():
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
        user = cursor.fetchone()

        if user:
            user_id = user[0]
            cursor.execute("SELECT id, extremite_a, extremite_b, institution, siret, type_liaison, temporaire, redondance, date_creation FROM liaisons WHERE user_id = ?", (user_id,))
            demandes = cursor.fetchall()
        else:
            demandes = []

        conn.close()
        return render_template('tabledemande.html', demandes=demandes)

    except Exception as e:
        flash("Votre session est expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response
@app.route('/nvdemande', methods=['GET', 'POST'])
def nvdemande():
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()
    except Exception:
        flash("Session expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response
    if request.method == 'POST':
        data = request.form
        nom = data.get('nom')
        email = data.get('email')
        telephone = data.get('telephone')
        adresse = data.get('adresse')
        extremite_a = data.get('extremite_a')
        extremite_b = data.get('extremite_b')
        institution = data.get('institution')
        siret = data.get('siret')
        type_liaison = data.get('type_liaison')
        temporaire = data.get('temporaire')
        redondance = data.get('redondance')
        try:
            conn = sqlite3.connect('users2.db')
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
            user = cursor.fetchone()
            if user:
                user_id = user[0]
                cursor.execute('''
                    INSERT INTO liaisons (
                        user_id, nom, email, telephone, adresse, extremite_a, extremite_b,
                        institution, siret, type_liaison, temporaire, redondance
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, nom, email, telephone, adresse, extremite_a, extremite_b,
                      institution, siret, type_liaison, temporaire, redondance))
                conn.commit()
                liaison_id = cursor.lastrowid
                print(f"Liaison ID : {liaison_id}")
                try:
                    message = f"Nouvelle demande de {nom} ({institution})"
                    print(f"Tentative d'ajout de la notification : {message}")
                    cursor.execute('''
                        INSERT INTO notifications (user_id, message, status, liaison_id)
                        VALUES (?, ?, 'unread', ?)
                    ''', (user_id, message, liaison_id))
                    conn.commit()
                    print("Notification ajoutée avec succès")
                    socketio.emit('new_notification', {
                        'message': message, 
                        'user_id': user_id,
                        'liaison_id': liaison_id
                    }, namespace='/')
                except sqlite3.Error as notif_err:
                    print(f"Erreur lors de l'ajout de la notification: {notif_err}")
                    flash("Erreur lors de la création de la notification", "danger")
                flash("Demande enregistrée avec succès", "success")
            else:
                flash("Utilisateur introuvable", "danger")
        except sqlite3.Error as db_err:
            flash("Erreur lors de l'enregistrement.", "danger")
        finally:
            conn.close()
        return redirect(url_for('about'))
    return render_template('nvdemande.html')
@app.route('/modifier', methods=['GET', 'POST'])
def modify():
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()
    except Exception:
        flash("Votre session est expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
    user = cursor.fetchone()

    if user:
            user_id = user[0]
            cursor.execute("SELECT id, extremite_a, extremite_b, institution, siret, type_liaison, temporaire, redondance, date_creation FROM liaisons WHERE user_id = ?", (user_id,))
            demandes = cursor.fetchall()
    else:
            demandes = []

    conn.close()
    return render_template('modifierliaison.html', demandes=demandes)

@app.route('/log', methods=['GET', 'POST'])
def log():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM users2 WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[0], password):
            access_token = create_access_token(identity=username)

            response = make_response(redirect(url_for('about')))
            set_access_cookies(response,access_token,max_age=60*60*20)
            return response
        else:
            flash('Nom d’utilisateur ou mot de passe incorrect', 'danger')

    return render_template('log.html')



@app.route('/view_contract/<int:contract_id>')
def view_contract(contract_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute("SELECT contract_content FROM contracts WHERE id = ?", (contract_id,))
        contract_data = cursor.fetchone()
        conn.close()
        
        if contract_data and contract_data[0]:
            response = make_response(contract_data[0])
            response.headers['Content-Type'] = 'application/pdf'
            response.headers['Content-Disposition'] = f'inline; filename=contract_{contract_id}.pdf'
            return response
        else:
            flash("Contrat introuvable", "danger")
            return redirect(url_for('espacefacture'))
    except Exception as e:
        flash(f"Erreur: {str(e)}", "danger")
        return redirect(url_for('espacefacture'))
    
@app.route('/espacefacture')
def factures(): 
    return render_template('espacefacture.html')   
        
@app.route('/about')
def about():
    try:
        verify_jwt_in_request(locations=["cookies"])
        user = get_jwt_identity()
        return render_template('about.html', user=user)
    except Exception:
       response = redirect(url_for('log'))
       response.delete_cookie('access_token_cookie') 
       flash("Votre session a expiré. Veuillez vous reconnecter.", "danger")
       return response
@app.route('/logout')
def logout():
    response = redirect(url_for('log')) 
    response.delete_cookie('access_token_cookie')
    flash("Déconnexion réussie", "success")
    return response
@app.route('/check_session')
def check_session():
    try:
        verify_jwt_in_request(locations=["cookies"])
        return '', 204  
    except:
        return '', 401  
@app.route('/messages')
def messages():
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
        user = cursor.fetchone()

        if user:
            user_id = user[0]
            
            cursor.execute("""
                SELECT l.id, l.extremite_a, l.extremite_b, l.institution, 
                       l.faisabilitee as statut, d.id as devis_id, 
                       d.statut as devis_statut, d.statut_confirmation
                FROM liaisons l
                LEFT JOIN devis d ON l.id = d.liaison_id
                WHERE l.user_id = ?
            """, (user_id,))
            
            columns = [column[0] for column in cursor.description]
            demandes = [dict(zip(columns, row)) for row in cursor.fetchall()]
        else:
            demandes = []

        conn.close()
        return render_template('messages.html', demandes=demandes)

    except Exception as e:
        flash("Votre session est expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response
from flask import jsonify
@app.route('/view_devis_pdf/<int:devis_id>')
def view_devis_pdf(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT pdf_content FROM devis WHERE id = ?", (devis_id,))
        pdf_data = cursor.fetchone()
        conn.close()
        
        if not pdf_data or not pdf_data[0]:
            return jsonify({'success': False, 'message': 'PDF introuvable'}), 404
            
        response = make_response(pdf_data[0])
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'inline; filename=devis_{devis_id}.pdf'
        return response
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    
@app.route('/view_signed_devis_pdf/<int:devis_id>')
def view_signed_devis_pdf(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT pdf_signe_content FROM devis WHERE id = ?", (devis_id,))
        pdf_data = cursor.fetchone()
        conn.close()
        
        if not pdf_data or not pdf_data[0]:
            return jsonify({'success': False, 'message': 'PDF signé introuvable'}), 404
            
        response = make_response(pdf_data[0])
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'inline; filename=devis_signe_{devis_id}.pdf'
        return response
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500   
@app.route('/resilier')
def resilier(): 
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()
    except Exception:
        flash("Votre session est expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
    user = cursor.fetchone()

    if user:
        user_id = user[0]
        cursor.execute("""
            SELECT id, extremite_a, extremite_b, institution, siret, type_liaison, 
                   temporaire, redondance, date_creation, demande_de_resiliation 
            FROM liaisons 
            WHERE user_id = ?
        """, (user_id,))
        demandes = cursor.fetchall()
    else:
        demandes = []

    conn.close()
    return render_template('resilier.html', demandes=demandes)
@app.route('/demande_resiliation', methods=['POST'])
def demande_resiliation():
    try:
        verify_jwt_in_request(locations=["cookies"])
        username = get_jwt_identity()
    except Exception:
        flash("Votre session est expirée. Veuillez vous reconnecter.", "danger")
        response = redirect(url_for('log'))
        response.delete_cookie('access_token_cookie')
        return response

    liaison_id = request.form.get('liaison_id')
    
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM users2 WHERE username = ?", (username,))
    user = cursor.fetchone()
    
    if user:
        user_id = user[0]
        cursor.execute("""
            UPDATE liaisons 
            SET demande_de_resiliation = 'demandée' 
            WHERE id = ? AND user_id = ?
        """, (liaison_id, user_id))
        conn.commit()
        flash("Votre demande de résiliation a été envoyée avec succès.", "success")
    else:
        flash("Utilisateur non trouvé.", "danger")
    
    conn.close()
    return redirect(url_for('resilier'))

@app.route('/sign_contract/<int:contract_id>', methods=['GET', 'POST'])
def sign_contract(contract_id):
    try:
        if request.method == 'POST':
            if 'signed_contract' not in request.files:
                flash("Aucun fichier n'a été uploadé", "danger")
                return redirect(url_for('espacefacture'))
            
            file = request.files['signed_contract']
            if file.filename == '':
                flash("Aucun fichier sélectionné", "danger")
                return redirect(url_for('espacefacture'))
            
            if file and file.filename.endswith('.pdf'):
                pdf_data = file.read()
                
                conn = sqlite3.connect('users2.db')
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE contracts 
                    SET statut_client = 'signé', 
                        contract_signe_content = ?
                    WHERE id = ?
                """, (sqlite3.Binary(pdf_data), contract_id))
                conn.commit()
                conn.close()
                
                flash("Contrat signé avec succès", "success")
            else:
                flash("Format de fichier invalide. Seuls les PDF sont acceptés", "danger")
            
            return redirect(url_for('espacefacture'))
        
        return render_template('sign_contract.html', contract_id=contract_id)
        
    except Exception as e:
        flash(f"Erreur: {str(e)}", "danger")
        return redirect(url_for('espacefacture'))

@app.route('/view_signed_contract/<int:contract_id>')
def view_signed_contract(contract_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute("SELECT contract_signe_content FROM contracts WHERE id = ?", (contract_id,))
        contract_data = cursor.fetchone()
        conn.close()
        
        if contract_data and contract_data[0]:
            response = make_response(contract_data[0])
            response.headers['Content-Type'] = 'application/pdf'
            response.headers['Content-Disposition'] = f'inline; filename=contract_signe_{contract_id}.pdf'
            return response
        else:
            flash("Contrat signé introuvable", "danger")
            return redirect(url_for('espacefacture'))
    except Exception as e:
        flash(f"Erreur: {str(e)}", "danger")
        return redirect(url_for('espacefacture'))     
@app.route('/confirm_devis/<int:devis_id>', methods=['GET', 'POST'])
def confirm_devis(devis_id):
    try:
        if request.method == 'POST':
            action = request.form.get('action')
            
            conn = sqlite3.connect('users2.db')
            cursor = conn.cursor()
            
            if action == 'confirm':
                if 'signed_pdf' not in request.files:
                    flash("Aucun fichier n'a été uploadé", "danger")
                    return redirect(url_for('messages'))
                
                file = request.files['signed_pdf']
                if file.filename == '':
                    flash("Aucun fichier sélectionné", "danger")
                    return redirect(url_for('messages'))
                
                if file and file.filename.endswith('.pdf'):
                    pdf_data = file.read()
                    
                    cursor.execute("""
                        UPDATE devis 
                        SET statut_confirmation = 'confirmé', 
                            pdf_signe_content = ?,
                            date_signature = ?
                        WHERE id = ?
                    """, (sqlite3.Binary(pdf_data), datetime.now().strftime('%Y-%m-%d %H:%M:%S'), devis_id))
                    
                    conn.commit()
                    flash("Devis confirmé et signé avec succès", "success")
                else:
                    flash("Format de fichier invalide. Seuls les PDF sont acceptés", "danger")
            elif action == 'reject':
                cursor.execute("""
                    UPDATE devis 
                    SET statut_confirmation = 'refusé'
                    WHERE id = ?
                """, (devis_id,))
                conn.commit()
                flash("Devis refusé", "warning")
            
            conn.close()
            return redirect(url_for('messages'))
        
        return render_template('confirm_devis.html', devis_id=devis_id)
        
    except Exception as e:
        flash(f"Erreur: {str(e)}", "danger")
        return redirect(url_for('messages'))
    
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()
        
        if not all([username, password, confirm_password]):
            flash("Tous les champs sont obligatoires", "danger")
            return redirect(url_for('register'))

        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, username):
            flash("Format d'email invalide. Utilisez exemple@domaine.com", "danger")
            return redirect(url_for('register'))

        if len(password) < 8:
            flash("Le mot de passe doit contenir au moins 8 caractères", "danger")
            return redirect(url_for('register'))

        if not (any(c.isupper() for c in password) and 
                any(c.islower() for c in password) and 
                any(c.isdigit() for c in password)):
            flash("Le mot de passe doit contenir majuscules, minuscules et chiffres", "danger")
            return redirect(url_for('register'))

        if password != confirm_password:
            flash("Les mots de passe ne correspondent pas", "danger")
            return redirect(url_for('register'))

        try:
            conn = sqlite3.connect('users2.db')
            cursor = conn.cursor()
            hashed_password = generate_password_hash(password)  
            created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute("INSERT INTO users2 (username, password, created_at) VALUES (?, ?, ?)", 
                           (username, hashed_password, created_at))
            conn.commit()
            flash("Inscription réussie ! Vous pouvez maintenant vous connecter.", "success")
            return redirect(url_for('log')) 
        except sqlite3.IntegrityError:
            flash("Ce nom d'utilisateur est déjà utilisé. Veuillez en choisir un autre.", "danger")
            return redirect(url_for('register'))
        finally:
            conn.close()

    return render_template('register.html')

    
    
if __name__ == '__main__':
    init_db()
    socketio.run(app, debug=True)
