from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
import sqlite3
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, unset_jwt_cookies
from flask import make_response
import datetime
import socketio
from werkzeug.security import check_password_hash
from flask_socketio import SocketIO
import json
import os

app = Flask(__name__)
DB_PATH = os.path.abspath("C:\\Users\\zaiba\\PROJETAlgTelecom\\venv\\users2.db")

app.secret_key = 'votre_clé_secrète_unique_et_sécurisée'

app.config['JWT_SECRET_KEY'] = 'your_jwt_secret_key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = datetime.timedelta(hours=1)
app.config['JWT_TOKEN_LOCATION'] = ['cookies']
jwt = JWTManager(app)
socketio = SocketIO(app)


def initialize_technic_users():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE technique_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        ''')
        print("Table technique_users créée ou déjà existante.")
        

        cursor.execute('''
            INSERT OR IGNORE INTO technique_users (username, password, created_at)
            SELECT username, password, created_at 
            FROM users2 
            WHERE username LIKE '%@technique-alg-telecom.dz%'
        ''')
        print("Utilisateurs @technique insérés dans la table corporate_users.")
        
        conn.commit()
    except sqlite3.Error as e:
        print(f"Erreur SQLite : {e}")
    finally:
        conn.close()
@app.route('/get_modification_notifications')
def get_modification_notifications():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, liaison_id, nouvelle_extremite_a, nouvelle_extremite_b, date_demande
            FROM notification_modification_technical
            WHERE statut = 'unread'
            ORDER BY date_demande DESC
        ''')
        
        notifications = cursor.fetchall()
        conn.close()
        
        notifications_list = []
        for n in notifications:
            notifications_list.append({
                'id': n[0],
                'liaison_id': n[1],
                'message': f"Modification demandée: de {n[2]} à {n[3]}",
                'date_demande': n[4]
            })
        
        return jsonify(success=True, notifications=notifications_list)
    except Exception as e:
        return jsonify(success=False, error=str(e)), 500
@app.route('/get_read_modification_liaisons')
def get_read_modification_liaisons():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 
                n.id AS notification_id,
                l.id AS liaison_id,
                l.nom,
                l.extremite_a,
                l.extremite_b,
                n.nouvelle_extremite_a,
                n.nouvelle_extremite_b,
                l.type_liaison,
                l.institution,
                n.date_demande,
                n.statut,
                l.faisabilitee_modification  
            FROM notification_modification_technical n
            JOIN liaisons l ON n.liaison_id = l.id
            WHERE n.statut = 'read'
            ORDER BY n.date_demande DESC
        ''')
        rows = cursor.fetchall()
        conn.close()

        result = []
        for row in rows:
            modif = []
            if row[3] != row[5]:
                modif.append(f"Extrémité A: {row[3]} → {row[5]}")
            if row[4] != row[6]:
                modif.append(f"Extrémité B: {row[4]} → {row[6]}")
            modification_demande = " / ".join(modif) if modif else "Aucune modification"

            result.append({
                "notification_id": row[0],
                "liaison_id": row[1],
                "nom": row[2],
                "extremite_a": row[3],
                "extremite_b": row[4],
                "modification_demande": modification_demande,
                "type_liaison": row[7],
                "institution": row[8],
                "date": row[9],
                "statut": row[10],
                "faisabilitee_modification": row[11] 
            })
        return jsonify({"data": result})
    except Exception as e:
        print(f"Erreur dans get_read_modification_liaisons: {str(e)}")
        return jsonify({"error": str(e)}), 500
@app.route('/save_devis', methods=['POST'])
def save_devis():
    try:
        data = request.get_json()
        
        required_fields = [
            'liaison_id', 'notification_id',
            'date_devis', 'validite', 'montant', 'details'
        ]
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({
                    'success': False,
                    'error': f'Champ manquant: {field}'
                }), 400

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        # Calcul du montant total
        total = 0.0
        if 'service_prix[]' in data:
            for price in data['service_prix[]']:
                try:
                    total += float(price)
                except ValueError:
                    pass
        
        # Insertion dans la bonne table
        cursor.execute('''
            INSERT INTO devis_de_modif (
                liaison_id, 
                notification_id,
                date_devis, 
                validite, 
                montant_total, 
                details
            ) VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            data['liaison_id'],
            data['notification_id'],
            data['date_devis'],
            int(data['validite']),
            total,  # Utiliser le total calculé
            data['details']
        ))
        
        conn.commit()
        devis_id = cursor.lastrowid
        conn.close()
        
        return jsonify({
            'success': True,
            'devis_id': devis_id,
            'message': 'Devis enregistré avec succès'
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }), 500
@app.route('/get_devis_details/<int:devis_id>')
def get_devis_details(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM devis_devis_de_modif WHERE id = ?
        ''', (devis_id,))
        
        devis = cursor.fetchone()
        conn.close()
        
        if not devis:
            return jsonify({
                'success': False,
                'error': 'Devis non trouvé'
            }), 404
        
        columns = [
            'id', 'liaison_id', 'notification_id', 'client', 'institution',
            'date_devis', 'validite_jours', 'montant_total', 'details', 'created_at'
        ]
        
        result = dict(zip(columns, devis))
        
        result['services'] = json.loads(result['services'])
        
        return jsonify({
            'success': True,
            'devis': result
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
@app.route('/update_modification_status', methods=['POST'])
def update_modification_status():
    try:
        data = request.json
        notification_id = data.get('notification_id')
        status = data.get('status') 

        if not notification_id or not status:
            return jsonify(success=False, error="Données manquantes"), 400

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute('SELECT liaison_id FROM notification_modification_technical WHERE id = ?', (notification_id,))
        liaison_id_row = cursor.fetchone()
        if not liaison_id_row:
            conn.close()
            return jsonify(success=False, error="Notification non trouvée"), 404

        liaison_id = liaison_id_row[0]

        cursor.execute('''
            UPDATE liaisons 
            SET faisabilitee_modification = ?
            WHERE id = ?
        ''', (status, liaison_id))

        conn.commit()
        conn.close()

        return jsonify(success=True)

    except Exception as e:
        return jsonify(success=False, error=str(e)), 500    
@app.route('/modification_details/<int:notification_id>')
def modification_details(notification_id):
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT n.*, l.* 
        FROM notification_modification_technical n
        JOIN liaisons l ON n.liaison_id = l.id
        WHERE n.id = ?
    ''', (notification_id,))
    
    details = cursor.fetchone()
    conn.close()
    
    if not details:
        return "Notification non trouvée", 404
        
    return render_template('modification_details.html', details=details)
@app.route('/count_modification_notifications')
def count_modification_notifications():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM notification_modification_technical WHERE statut = "unread"')
        result = cursor.fetchone()
        count = result[0] if result else 0
        conn.close()
        return jsonify(count=count)
    except Exception as e:
        print(f"Erreur dans count_modification_notifications: {str(e)}")
        return jsonify(error=str(e)), 500

@app.route('/transmit_modification_notification', methods=['POST'])
def transmit_modification_notification():
    try:
        data = request.json
        notification_id = data.get('notification_id')
        
        if not notification_id:
            return jsonify(success=False, error="ID de notification manquant"), 400
        
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('UPDATE notification_modification_technical SET statut = "read" WHERE id = ?', (notification_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify(success=True)
    except Exception as e:
        print(f"Erreur dans transmit_modification_notification: {str(e)}")
        return jsonify(success=False, error=str(e)), 500

def create_modification_notification(liaison_id, nouvelle_extremite_a, nouvelle_extremite_b):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id FROM notification_modification_technical 
            WHERE liaison_id = ? AND statut = 'unread'
        ''', (liaison_id,))
        existing = cursor.fetchone()
        
        if existing:
            cursor.execute('''
                UPDATE notification_modification_technical 
                SET nouvelle_extremite_a = ?, nouvelle_extremite_b = ?, date_demande = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (nouvelle_extremite_a, nouvelle_extremite_b, existing[0]))
        else:
            cursor.execute('''
                INSERT INTO notification_modification_technical 
                (liaison_id, nouvelle_extremite_a, nouvelle_extremite_b) 
                VALUES (?, ?, ?)
            ''', (liaison_id, nouvelle_extremite_a, nouvelle_extremite_b))
        
        conn.commit()
        conn.close()
        
        socketio.emit('new_modification_notification', {})
        return True
    except Exception as e:
        print(f"Erreur lors de la création de la notification: {str(e)}")
        return False
@app.route('/transmit_notification', methods=['POST'])
def transmit_notification():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
            
        notification_id = data.get('notification_id')
        if not notification_id:
            return jsonify({'success': False, 'message': 'Notification ID is required'}), 400

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute('SELECT id FROM technical_notifications WHERE id = ?', (notification_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Notification not found'}), 404
        data = request.get_json()
        notification_id = data.get('notification_id')

        if not notification_id:
            return jsonify({'success': False, 'message': 'Notification ID manquant'}), 400

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE technical_notifications 
            SET status = 'read' 
            WHERE id = ?
        ''', (notification_id,))

        cursor.execute('''
            SELECT 
                l.id, l.nom, l.email, l.telephone, l.adresse,
                l.extremite_a, l.extremite_b, l.institution, l.siret,
                l.type_liaison, l.temporaire, l.redondance, l.date_creation
            FROM liaisons l
            JOIN technical_notifications tn ON tn.liaison_id = l.id
            WHERE tn.id = ?
        ''', (notification_id,))
        
        liaison = cursor.fetchone()
        
        conn.commit()
        conn.close()

        if liaison:
            return jsonify({
                'success': True,
                'message': 'Notification marquée comme lue',
                'liaison': {
                    'id': liaison[0],
                    'client': liaison[1],
                    'email': liaison[2],
                    'telephone': liaison[3],
                    'adresse': liaison[4],
                    'extremite_a': liaison[5],
                    'extremite_b': liaison[6],
                    'institution': liaison[7],
                    'siret': liaison[8],
                    'type_liaison': liaison[9],
                    'temporaire': liaison[10],
                    'redondance': liaison[11],
                    'date': liaison[12]
                }
            })
        else:
            return jsonify({'success': False, 'message': 'Liaison introuvable'})

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
@app.route('/')
def home():
    return render_template('techniquehome.html')
@app.route('/update_liaison_status', methods=['POST'])
def update_liaison_status():
    data = request.get_json()
    request_id = data['request_id']
    status = data['status']
    
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE liaisons 
            SET faisabilitee = ? 
            WHERE id = ?
        ''', (status, request_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/get_pending_requests')
def get_pending_requests():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.id, l.nom as client, l.extremite_a, l.extremite_b, 
                   l.type_liaison, l.institution, l.date_creation as date
            FROM liaisons l
            JOIN technical_notifications tn ON tn.liaison_id = l.id
            WHERE tn.status = 'unread'  
            ORDER BY l.date_creation DESC
        ''')
        
        requests = [{
            'id': row[0],
            'client': row[1],
            'extremite_a': row[2],
            'extremite_b': row[3], 
            'type_liaison': row[4],
            'institution': row[5],
            'date': row[6]
        } for row in cursor.fetchall()]
        
        conn.close()
        return jsonify({'requests': requests})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@app.route('/technique')
def technique():
    return render_template('technique.html')
@app.route('/modification')
def modification():
    return render_template('modification.html')

@app.route('/validate_request', methods=['POST'])
def validate_request():
    try:
        data = request.get_json()
        request_id = data.get('request_id')
        status = data.get('status', 'approved')  
        
        if not request_id:
            return jsonify({'success': False, 'error': 'Request ID is required'}), 400
        
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE technical_notifications 
            SET status = ?
            WHERE liaison_id = ?
        ''', (status, request_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@socketio.on('connect', namespace='/technical')
def handle_technical_connect():
    print("Client technique connecté:", request.sid)

def emit_new_request(liaison_id):
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT l.id, l.nom, l.date_creation 
        FROM liaisons l WHERE l.id = ?
    ''', (liaison_id,))
    liaison = cursor.fetchone()
    conn.close()
    
    if liaison:
        socketio.emit('new_technical_notification', {
            'liaison_id': liaison[0],
            'client': liaison[1],
            'date': liaison[2]
        }, namespace='/technical')
@app.route('/get_validated_requests')
def get_validated_requests():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.id, l.nom as client, l.extremite_a, l.extremite_b, 
                   l.type_liaison, l.institution, l.date_creation as date,
                   l.faisabilitee
            FROM liaisons l
            WHERE l.faisabilitee = 'validé'
            ORDER BY l.date_creation DESC
        ''')
        
        requests = [{
            'id': row[0],
            'client': row[1],
            'extremite_a': row[2],
            'extremite_b': row[3], 
            'type_liaison': row[4],
            'institution': row[5],
            'date': row[6],
            'status': row[7]
        } for row in cursor.fetchall()]
        
        conn.close()
        return jsonify({'requests': requests})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@app.route('/get_notifications', methods=['GET'])
def get_notifications():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, message, created_at 
            FROM technical_notifications
            WHERE status = 'unread'
        ''')
        notifications = [{'id': row[0], 'message': row[1], 'created_at': row[2]} for row in cursor.fetchall()]
        conn.close()

        return jsonify({'notifications': notifications})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@app.route('/devis')
def devis():
    return render_template('devis.html')
# Exemple Flask (Python)
@app.route('/get_read_liaisons')
def get_read_liaisons():
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT l.id, l.nom, l.extremite_a, l.extremite_b, l.type_liaison, l.institution, l.date_creation, l.faisabilitee
        FROM liaisons l
        JOIN technical_notifications tn ON l.id = tn.liaison_id
        WHERE tn.status = 'read'
    ''')
    rows = cursor.fetchall()
    conn.close()

    result = []
    for row in rows:
        result.append({
            'id': row[0],
            'client': row[1],
            'extremite_a': row[2],
            'extremite_b': row[3],
            'type_liaison': row[4],
            'institution': row[5],
            'date': row[6],
            'faisabilitee': row[7]  
        })

    return jsonify(result)

@app.route('/log', methods=['GET', 'POST'])
def log():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if not username.endswith('@technique-alg-telecom.dz'):
            flash("Seuls les utilisateurs @technique peuvent se connecter", "danger")
            return redirect(url_for('log'))

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM technique_users WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user:
            db_password = user[0]
            try:
                if check_password_hash(db_password, password):
                    access_token = create_access_token(identity=username)
                    response = make_response(redirect(url_for('technique')))
                    response.set_cookie('access_token', access_token, httponly=True, secure=True)
                    flash("Connexion réussie", "success")
                    return response
                else:
                    flash("Mot de passe incorrect", "danger")
            except ValueError:
                flash("Le mot de passe de cet utilisateur n’est pas encore sécurisé (non haché)", "warning")
        else:
            flash("Nom d'utilisateur incorrect", "danger")

        return redirect(url_for('log'))

    return render_template('logtechnique.html')
@app.route('/create_devis', methods=['POST'])
def create_devis():
    try:
        data = request.get_json()
        
        required_fields = ['liaison_id', 'montant', 'duree_validite', 'conditions_paiement']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'success': False, 'error': f'Le champ {field} est requis'}), 400
        
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO devis (
                liaison_id, 
                montant, 
                duree_validite, 
                conditions_paiement, 
                details
            ) VALUES (?, ?, ?, ?, ?)
        ''', (
            data['liaison_id'],
            data['montant'],
            data['duree_validite'],
            data['conditions_paiement'],
            data.get('details', '')
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
@app.route('/get_devis')
def get_devis():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT d.id, l.nom, d.date_creation, d.montant, 
                   d.duree_validite, d.conditions_paiement, d.details, d.statut
            FROM devis d
            JOIN liaisons l ON d.liaison_id = l.id
            ORDER BY d.date_creation DESC
        ''')
        
        devis = []
        for row in cursor.fetchall():
            devis.append({
                'id': row[0],
                'client': row[1],
                'date_creation': row[2],
                'montant': row[3],
                'duree_validite': row[4],
                'conditions_paiement': row[5],
                'details': row[6],
                'statut': row[7]
            })
            
        conn.close()
        return jsonify({'devis': devis})
        
    except Exception as e:
        print(f"Erreur: {e}")
        return jsonify({'error': str(e)}), 500
    
@app.route('/api/liaisons_with_dossier')
def liaisons_with_dossier():
    conn = sqlite3.connect('users2.db')
    conn.row_factory = sqlite3.Row 
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, nom, extremite_a, extremite_b, type_liaison,
               institution, date_creation, statut,dossier_number
        FROM liaisons
        WHERE dossier_number IS NOT NULL AND dossier_number != ''
    """)
    rows = cursor.fetchall()
    conn.close()

    data = [dict(row) for row in rows]
    return jsonify(data)
    
@app.route('/sendstate')
def send_state():
    
    return render_template('sendstate.html')   
@app.route('/statistique')
def statistique():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM liaisons")
        total_creations = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM notification_modification")
        mod1 = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM notification_modification_technical")
        mod2 = cursor.fetchone()[0]
        total_modifications = mod1 + mod2

        cursor.execute("SELECT COUNT(*) FROM liaisons WHERE demande_de_resiliation = 'oui'")
        total_resiliations = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM liaisons WHERE demande_de_resiliation = 'demandée'")
        total_resiliations_demandees = cursor.fetchone()[0]

        cursor.execute("""
            SELECT type_liaison, COUNT(*) 
            FROM liaisons 
            GROUP BY type_liaison
        """)
        types_liaison = cursor.fetchall()

        cursor.execute("""
            SELECT strftime('%Y-%m', date_creation) AS mois, COUNT(*) 
            FROM liaisons 
            WHERE date_creation IS NOT NULL
            GROUP BY mois
            ORDER BY mois DESC
            LIMIT 12
        """)
        demandes_mensuelles = cursor.fetchall()

        cursor.execute("""
            SELECT strftime('%Y', date_creation) AS annee, COUNT(*) 
            FROM liaisons 
            WHERE date_creation IS NOT NULL
            GROUP BY annee
            ORDER BY annee DESC
        """)
        demandes_annuelles = cursor.fetchall()

        cursor.execute("""
            SELECT strftime('%Y-%m', date_creation) AS mois, COUNT(*) 
            FROM liaisons 
            WHERE demande_de_resiliation = 'demandée' 
              AND date_creation IS NOT NULL
            GROUP BY mois
            ORDER BY mois DESC
            LIMIT 12
        """)
        resiliations_mensuelles = cursor.fetchall()

        conn.close()

        return render_template(
            'statistique.html',
            total_creations=total_creations,
            total_modifications=total_modifications,
            total_resiliations=total_resiliations,
            total_resiliations_demandees=total_resiliations_demandees,
            types_liaison=types_liaison,
            demandes_mensuelles=demandes_mensuelles,
            demandes_annuelles=demandes_annuelles,
            resiliations_mensuelles=resiliations_mensuelles
        )

    except sqlite3.Error as e:
        print(f"Erreur SQLite: {e}")
        return "Une erreur est survenue lors de la récupération des statistiques.", 500
 
@app.route('/validate_devis/<int:devis_id>', methods=['POST'])
def validate_devis(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("UPDATE devis SET statut = 'validé' WHERE id = ?", (devis_id,))
        
        cursor.execute("SELECT liaison_id FROM devis WHERE id = ?", (devis_id,))
        liaison_id = cursor.fetchone()[0]
        
        cursor.execute("UPDATE liaisons SET faisabilitee = 'validé' WHERE id = ?", (liaison_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Devis validé avec succès'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500    
def update_database():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technical_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                liaison_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'unread',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (liaison_id) REFERENCES liaisons(id)
            )
        ''')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS devis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liaison_id INTEGER NOT NULL,
            date_creation TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            montant REAL NOT NULL,
            duree_validite TEXT NOT NULL,
            conditions_paiement TEXT NOT NULL,
            details TEXT,
            statut TEXT DEFAULT 'en attente',  
            statut_confirmation TEXT DEFAULT NULL, 
            pdf_content BLOB,
            pdf_signe_content BLOB,
            date_signature TEXT,
            FOREIGN KEY (liaison_id) REFERENCES liaisons(id)
        )
    ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS factures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    liaison_id INTEGER NOT NULL,
    date_creation TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    montant REAL NOT NULL,
    numero_facture TEXT NOT NULL UNIQUE,
    pdf_content BLOB,
    FOREIGN KEY (liaison_id) REFERENCES liaisons(id)
);
        ''')
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Erreur de mise à jour de la base de données: {e}")
if __name__ == '__main__':
    initialize_technic_users()
    update_database()
    
    socketio.run(app, debug=True, port=5002)    
    update_liaison_status()
    