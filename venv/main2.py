
from flask import Flask, render_template, request, redirect, url_for, flash,jsonify
import sqlite3
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, unset_jwt_cookies
from flask import make_response
import datetime
import os
from flask_socketio import SocketIO
from flask_mail import Mail, Message
from flask import request, jsonify
import sqlite3
import smtplib
from email.message import EmailMessage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
logging.basicConfig(level=logging.DEBUG)
app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Remplacez par une clé secrète sécurisée
app.config['JWT_SECRET_KEY'] = 'your_jwt_secret_key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = datetime.timedelta(hours=1)
app.config['JWT_TOKEN_LOCATION'] = ['cookies']

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = 'zaibafadila@gmail.com'  
app.config['MAIL_PASSWORD'] = 'vyoggeokfujgybyg'  
app.config['MAIL_DEFAULT_SENDER'] = 'zaibafadila@gmail.com'



mail = Mail(app)
jwt = JWTManager(app)
DB_PATH = os.path.abspath("C:\\Users\\zaiba\\PROJETAlgTelecom\\venv\\users2.db")
socketio = SocketIO(app, cors_allowed_origins="*")
def initialize_corporate_users():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        
      

        print("Table corporate_users créée ou déjà existante.")

        cursor.execute('''
            INSERT OR IGNORE INTO corporate_users (username, password, created_at)
            SELECT username, password, created_at 
            FROM users2 
            WHERE username LIKE '%@corporate-alg-telecom.dz%'
        ''')
        print("Utilisateurs @corporate insérés dans la table corporate_users.")
        
        conn.commit()
    except sqlite3.Error as e:
        print(f"Erreur SQLite : {e}")
    finally:
        conn.close()


@app.route('/')
def home():
    return render_template('homecorporate.html')
@app.route('/transmit_to_technical', methods=['POST'])
def transmit_to_technical():
    try:
        data = request.get_json()
        notification_id = data.get('notification_id')

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM notifications WHERE id = ?', (notification_id,))
        notification = cursor.fetchone()
        
        if not notification:
            return jsonify({'success': False, 'message': 'Notification introuvable'})

        cursor.execute('''
            SELECT l.id, l.nom, l.date_creation
            FROM liaisons l
            JOIN notifications n ON n.liaison_id = l.id
            WHERE n.id = ?
        ''', (notification_id,))
        liaison = cursor.fetchone()

        if not liaison:
            return jsonify({'success': False, 'message': 'Liaison introuvable'})

        message = f"Nouvelle demande technique - Client: {liaison[1]} - Date: {liaison[2]}"
        cursor.execute('''
            INSERT INTO technical_notifications (liaison_id, message, status)
            VALUES (?, ?, 'unread')
        ''', (liaison[0], message))

        cursor.execute('''
            UPDATE notifications SET status = 'read' WHERE id = ?
        ''', (notification_id,))

        conn.commit()
        
        cursor.execute('SELECT * FROM technical_notifications WHERE liaison_id = ?', (liaison[0],))
        inserted = cursor.fetchone()
        
        if not inserted:
            return jsonify({'success': False, 'message': 'Échec de l\'insertion'})

        socketio.emit('new_technical_notification', {
            'liaison_id': liaison[0],
            'client': liaison[1],
            'date': liaison[2]
        }, namespace='/technical')

        return jsonify({
            'success': True,
            'message': 'Demande transmise au service technique',
            'technical_id': inserted[0]
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()
@app.route('/signaturedevis')
def signaturedevis():
    return render_template('signaturedevis.html')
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
    
    
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from io import BytesIO
import os

@app.route('/generate_pdf/<int:devis_id>')
def generate_pdf(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT d.id, l.nom, l.email, l.telephone, l.adresse, 
                   d.date_creation, d.montant, d.duree_validite, 
                   d.conditions_paiement, d.details, d.statut,
                   l.extremite_a, l.extremite_b, l.type_liaison,
                   l.institution, l.siret
            FROM devis d
            JOIN liaisons l ON d.liaison_id = l.id
            WHERE d.id = ?
        ''', (devis_id,))
        
        devis = cursor.fetchone()
        conn.close()

        if not devis:
            return jsonify({'success': False, 'message': 'Devis introuvable'}), 404

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, 
                              rightMargin=72, leftMargin=72,
                              topMargin=72, bottomMargin=72)
        try:
            font_path = os.path.join(app.static_folder, 'fonts', 'arial.ttf')
            pdfmetrics.registerFont(TTFont('Arial', font_path))
        except:
            print("Utilisation des polices par défaut")

        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name='Justify', alignment=4))
        logo_path = os.path.join(app.static_folder, 'assets', 'images1', 'logo-at.png')
        logo = Image(logo_path, width=2*inch, height=1*inch)
        elements = []
        elements.append(logo)
        elements.append(Spacer(1, 24))
        title = f"<b>DEVIS N°{devis[0]}</b>"
        elements.append(Paragraph(title, styles['Title']))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("<b>Algérie Télécom</b>", styles['Normal']))
        elements.append(Paragraph("Siège social: Alger Centre", styles['Normal']))
        elements.append(Paragraph("Tél: +213 21 00 00 00", styles['Normal']))
        elements.append(Spacer(1, 24))
        client_info = [
            ["<b>Client</b>", f"{devis[1]}"],
            ["<b>Institution</b>", f"{devis[14]}"],
            ["<b>Adresse</b>", f"{devis[4]}"],
            ["<b>Téléphone</b>", f"{devis[3]}"],
            ["<b>Email</b>", f"{devis[2]}"],
            ["<b>SIRET</b>", f"{devis[15]}"],
        ]
        client_table = Table(client_info, colWidths=[100, 300])
        client_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('TEXTCOLOR', (0,0), (-1,-1), colors.black),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        elements.append(client_table)
        elements.append(Spacer(1, 24))
        elements.append(Paragraph("<b>Détails de la liaison</b>", styles['Heading2']))
        liaison_info = [
            ["Type de liaison", devis[12]],
            ["Point A", devis[11]],
            ["Point B", devis[12]],
            ["Date de création", devis[5]],
            ["Durée de validité", devis[7]],
        ]
        liaison_table = Table(liaison_info, colWidths=[150, 350])
        liaison_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e3a8a')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#f7fafc')),
            ('GRID', (0,0), (-1,-1), 1, colors.lightgrey),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        elements.append(liaison_table)
        elements.append(Spacer(1, 24))
        elements.append(Paragraph("<b>Conditions financières</b>", styles['Heading2']))
        finance_info = [
            ["Montant total", f"{devis[6]} DA"],
            ["Conditions de paiement", devis[8]],
        ]
        finance_table = Table(finance_info, colWidths=[150, 350])
        finance_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e3a8a')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#f7fafc')),
            ('GRID', (0,0), (-1,-1), 1, colors.lightgrey),
        ]))
        elements.append(finance_table)
        elements.append(Spacer(1, 24))
        if devis[9]:
            elements.append(Paragraph("<b>Détails supplémentaires</b>", styles['Heading2']))
            elements.append(Paragraph(devis[9], styles['Justify']))
            elements.append(Spacer(1, 24))
        elements.append(Spacer(1, 48))
        signature_line = Table([[Paragraph("<u>Signature du client</u>", styles['Normal']), 
                               Paragraph(f"Fait à Alger, le {datetime.datetime.now().strftime('%d/%m/%Y')}", styles['Normal'])]],
                             colWidths=[200, 200])
        elements.append(signature_line)
        elements.append(Spacer(1, 36))
        elements.append(Paragraph("<i>Ce document constitue un devis officiel d'Algérie Télécom</i>", styles['Italic']))
        doc.build(elements)
        buffer.seek(0)
        response = make_response(buffer.getvalue())
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'inline; filename=devis_{devis[0]}.pdf'
        return response
    except Exception as e:
        print(f"Erreur génération PDF: {str(e)}")
        return jsonify({'success': False, 'message': f"Erreur lors de la génération du PDF: {str(e)}"}), 500
@app.route('/view_devis_pdf/<int:devis_id>')
def view_devis_pdf(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute("SELECT pdf_signe_content FROM devis WHERE id = ?", (devis_id,))
        pdf_data = cursor.fetchone()
        conn.close()

        if pdf_data and pdf_data[0]:
            response = make_response(pdf_data[0])
            response.headers['Content-Type'] = 'application/pdf'
            response.headers['Content-Disposition'] = f'inline; filename=devis_{devis_id}.pdf'
            return response
        else:
            return jsonify({'success': False, 'message': 'PDF non disponible'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
def update_devis_table():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("PRAGMA table_info(devis)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'date_signature' not in columns:
            cursor.execute("ALTER TABLE devis ADD COLUMN date_signature TEXT")
            conn.commit()
            print("Colonne 'date_signature' ajoutée à la table devis")
            
        conn.close()
    except Exception as e:
        print(f"Erreur lors de la mise à jour de la table devis: {e}")

update_devis_table()    
@app.route('/sign_devis/<int:devis_id>', methods=['POST'])
def sign_devis(devis_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT d.id, l.nom, l.email, d.date_creation, d.montant, 
                   d.duree_validite, d.conditions_paiement, d.details,
                   l.extremite_a, l.extremite_b, l.type_liaison
            FROM devis d
            JOIN liaisons l ON d.liaison_id = l.id
            WHERE d.id = ?
        ''', (devis_id,))
        
        devis_info = cursor.fetchone()
        
        if not devis_info:
            return jsonify({'success': False, 'message': 'Devis introuvable'}), 404

        pdf_response = generate_pdf(devis_id)
        pdf_data = pdf_response.data

        cursor.execute("""
            UPDATE devis 
            SET statut = 'signé', 
                date_signature = CURRENT_TIMESTAMP,
                pdf_content = ?
            WHERE id = ?
        """, (sqlite3.Binary(pdf_data), devis_id))
        conn.commit()
        conn.close()
        msg = Message(
            subject=f"Votre devis Algérie Télécom - N°{devis_info[0]}",
            recipients=[devis_info[2]],  
            body=f"""Bonjour {devis_info[1]},

Votre devis pour la liaison {devis_info[10]} entre {devis_info[8]} et {devis_info[9]} a été signé et est maintenant valide.

Détails du devis:
- Référence: {devis_info[0]}
- Date: {devis_info[3]}
- Montant: {devis_info[4]} DA
- Durée de validité: {devis_info[5]}
- Conditions de paiement: {devis_info[6]}

Vous pouvez visualiser et télécharger le devis signé depuis votre espace client.

Cordialement,
L'équipe Algérie Télécom
"""
        )
        msg.attach(
            filename=f"devis_{devis_info[0]}.pdf",
            content_type="application/pdf",
            data=pdf_data
        )
        mail.send(msg)
        return jsonify({
            'success': True,
            'message': 'Devis signé avec succès et email envoyé au client',
            'pdf_url': f'/view_devis_pdf/{devis_id}'
        })
    except Exception as e:
        print(f"Erreur lors de la signature du devis: {str(e)}")
        return jsonify({'success': False, 'message': str(e)}), 500
@socketio.on('connect')
def handle_connect():
    print(f"Client connecté avec SID : {request.sid}")
def envoyer_mail(destinataire, sujet, contenu):
    try:
        msg = Message(
            subject=sujet,
            recipients=[destinataire],
            body=contenu
        )
        mail.send(msg)
        print(f"Email envoyé avec succès à {destinataire}")
        return True
    except Exception as e:
        print(f"ERREUR - Impossible d'envoyer l'email : {e}")
        return False

@app.route('/notify_client/<int:liaison_id>', methods=['POST'])
def notify_client(liaison_id):
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    cursor.execute("SELECT nom, email, faisabilitee FROM liaisons WHERE id = ?", (liaison_id,))
    liaison = cursor.fetchone()
    conn.close()

    if not liaison:
        print("Liaison introuvable pour l'ID", liaison_id)
        return jsonify({'success': False, 'error': 'Liaison introuvable'}), 404

    nom, email, status = liaison
    print(f"[DEBUG] Envoi email à {email}, faisabilitee: {status}")

    sujet = "Statut de votre demande de liaison spécialisée"
    if status == "validé":
        corps = f"Bonjour {nom},\n\nVotre demande de liaison spécialisée a été validée."
    elif status == "refusé":
        corps = f"Bonjour {nom},\n\nNous regrettons de vous informer que votre demande de liaison spécialisée a été refusée."
    else:
        print("Statut invalide pour l'email :", status)
        return jsonify({'success': False, 'error': 'Statut de demande inconnu'}), 400

    try:
        envoyer_mail(email, sujet, corps)
        print("[DEBUG] Email envoyé avec succès.")
        return jsonify({'success': True})
    except Exception as e:
        print("[ERREUR EMAIL]", e)
        return jsonify({'success': False, 'error': 'Échec de l\'envoi de l\'email'}), 500


@app.route('/notifications')
def notifications():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute("SELECT message FROM notifications WHERE status = 'unread'")
        notifications = [row[0] for row in cursor.fetchall()]
        conn.close()
        return {'notifications': notifications}
    except Exception as e:
        return {'error': str(e)}, 500

@app.route('/clear_notifications', methods=['POST'])
def clear_notifications():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        

        conn.commit()
        conn.close()
        return {'success': True}
    except Exception as e:
        return {'error': str(e)}, 500


@app.route('/log', methods=['GET', 'POST'])
def log():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if not username.endswith('@corporate-alg-telecom.dz'):
            flash("Seuls les utilisateurs @corporate peuvent se connecter", "danger")
            return redirect(url_for('log'))

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM corporate_users WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user and user[0] == password:
            access_token = create_access_token(identity=username)

            response = make_response(redirect(url_for('corporate')))
            response.set_cookie('access_token', access_token, httponly=True, secure=True)

            flash("Connexion réussie", "success")
            return response
        else:
            flash("Nom d'utilisateur ou mot de passe incorrect", "danger")
            return redirect(url_for('log'))

    return render_template('logcorporate.html')
@app.route('/contracts')
def contracts():
    return render_template('contracts.html')
@app.route('/clientsnd')
def clientsnd():
    return render_template('clientnd.html')
@app.route('/corporate')
def corporate():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT n.id, n.status, n.created_at, 
                   l.nom, l.email, l.telephone, l.adresse, 
                   l.extremite_a, l.extremite_b, l.institution, 
                   l.siret, l.type_liaison, l.temporaire, l.redondance,l.faisabilitee
            FROM notifications n
            JOIN liaisons l ON n.liaison_id = l.id
            WHERE n.status = 'read'
            ORDER BY n.created_at DESC
        ''')
        
        demandes = cursor.fetchall()
        conn.close()
        
        return render_template('corporate.html', demandes=demandes)
        
    except Exception as e:
        print(f"Erreur: {e}")
        return render_template('corporate.html', demandes=[])

@app.route('/get_demandes')
def get_demandes():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT n.id as notification_id, n.status, n.created_at, 
                   l.nom, l.email, l.telephone, l.adresse, 
                   l.extremite_a, l.extremite_b, l.institution, 
                   l.siret, l.type_liaison, l.temporaire, l.redondance,l.faisabilitee
            FROM notifications n
            JOIN liaisons l ON n.liaison_id = l.id
            ORDER BY n.created_at DESC
        ''')
        
        demandes = []
        for row in cursor.fetchall():
            demandes.append({
                'notification_id': row[0],
                'status': row[1],
                'created_at': row[2],
                'nom': row[3],
                'email': row[4],
                'telephone': row[5],
                'adresse': row[6],
                'extremite_a': row[7],
                'extremite_b': row[8],
                'institution': row[9],
                'siret': row[10],
                'type_liaison': row[11],
                'temporaire': row[12],
                'redondance': row[13]
                
            })
            
        conn.close()
        return jsonify({'demandes': demandes})
        
    except Exception as e:
        print(f"Erreur: {e}")
        return jsonify({'error': str(e)}), 500
def update_devis_table():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("PRAGMA table_info(devis)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'pdf_content' not in columns:
            cursor.execute("ALTER TABLE devis ADD COLUMN pdf_content BLOB")
            conn.commit()
            print("Colonne 'pdf_content' ajoutée à la table devis")
            
        conn.close()
    except Exception as e:
        print(f"Erreur lors de la mise à jour de la table devis: {e}")
@app.route('/get_notifications')
def get_notifications():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, message, created_at FROM notifications WHERE status = 'unread'")
        notifications = [{'id': row[0], 'message': row[1], 'created_at': row[2]} for row in cursor.fetchall()]
        conn.close()
        return jsonify({'notifications': notifications})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
from flask import request, jsonify, flash

@app.route('/transmit_modification_to_technical', methods=['POST'])
def transmit_modification_to_technical():
    data = request.get_json()
    notification_id = data.get('notification_id')
    if not notification_id:
        return jsonify(success=False, message="ID manquant"), 400

    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()

    # Récupérer la notification d'origine
    cursor.execute("""
        SELECT liaison_id, nouvelle_extremite_a, nouvelle_extremite_b
        FROM notification_modification
        WHERE id = ?
    """, (notification_id,))
    notif = cursor.fetchone()
    if not notif:
        conn.close()
        return jsonify(success=False, message="Notification introuvable"), 404

    liaison_id, nouvelle_extremite_a, nouvelle_extremite_b = notif

    # Insérer dans la table technique
    cursor.execute("""
        INSERT INTO notification_modification_technical
        (liaison_id, nouvelle_extremite_a, nouvelle_extremite_b)
        VALUES (?, ?, ?)
    """, (liaison_id, nouvelle_extremite_a, nouvelle_extremite_b))

    # Mettre à jour le statut de la notification d'origine
    cursor.execute("""
        UPDATE notification_modification
        SET statut = 'read'
        WHERE id = ?
    """, (notification_id,))

    conn.commit()
    conn.close()
    return jsonify(success=True, message="Notification transmise au service technique") 
@app.route('/demandes_de_modification')
def demandes_de_modification():
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT nm.id, nm.date_demande, l.nom, l.email, l.telephone, l.adresse,
               l.extremite_a, l.extremite_b,
               'A: ' || nm.nouvelle_extremite_a || ' → B: ' || nm.nouvelle_extremite_b AS modification,
               l.institution, l.siret, l.type_liaison, l.temporaire, l.redondance
        FROM notification_modification nm
        JOIN liaisons l ON nm.liaison_id = l.id
        WHERE nm.statut = 'read'
        ORDER BY nm.date_demande DESC
    ''')
    
    demandes = cursor.fetchall()
    conn.close()
    
    return render_template('corporatemodification.html', demandes=demandes)
@app.route('/get_modification_notifications')
def get_modification_notifications():
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, liaison_id, nouvelle_extremite_a, nouvelle_extremite_b, date_demande
        FROM notification_modification
        WHERE statut = 'unread'
    ''')
    notifications = cursor.fetchall()
    conn.close()
    
    return jsonify(notifications=[{
        'id': n[0],
        'liaison_id': n[1],
        'nouvelle_extremite_a': n[2],
        'nouvelle_extremite_b': n[3],
        'date_demande': n[4]
    } for n in notifications])
@app.route('/mark_notification_read/<int:notification_id>', methods=['POST'])
def mark_notification_read(notification_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE notification_modification
            SET statut = 'read'
            WHERE id = ?
        ''', (notification_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Notification marquée comme lue'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
@app.route('/modification_details/<int:notification_id>')
def modification_details(notification_id):
    conn = sqlite3.connect('users2.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM notification_modification
        WHERE id = ?
    ''', (notification_id,))
    notification = cursor.fetchone()
    
    # Marquer comme lue
    cursor.execute('''
        UPDATE notification_modification
        SET statut = 'read'
        WHERE id = ?
    ''', (notification_id,))
    conn.commit()
    conn.close()
    
    return render_template('modification_details.html', notification=notification)

@app.route('/get_confirmed_requests')
def get_confirmed_requests():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.id, l.nom, l.extremite_a, l.extremite_b, l.type_liaison, 
                   l.institution, l.date_creation, d.id AS devis_id, d.montant,
                   l.dossier_number
            FROM liaisons l
            JOIN devis d ON l.id = d.liaison_id
            WHERE d.statut_confirmation = 'confirmé'
        ''')
        
        requests = []
        for row in cursor.fetchall():
            requests.append({
                'id': row[0],
                'client': row[1],
                'extremite_a': row[2],
                'extremite_b': row[3],
                'type_liaison': row[4],
                'institution': row[5],
                'date': row[6],
                'devis_id': row[7],
                'montant': row[8],
                 'dossier_number': row[9]
            })
            
        conn.close()
        return jsonify({'requests': requests})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    
    
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib import colors
from reportlab.lib.units import inch
import datetime

@app.route('/generate_contract_pdf/<int:liaison_id>')
def generate_contract_pdf(liaison_id):
    try:
        # Récupérer les données de la liaison et du devis
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.id, l.nom, l.email, l.telephone, l.adresse, 
                   l.extremite_a, l.extremite_b, l.type_liaison,
                   l.institution, l.siret, d.montant, d.conditions_paiement
            FROM liaisons l
            JOIN devis d ON l.id = d.liaison_id
            WHERE l.id = ?
        ''', (liaison_id,))
        
        liaison = cursor.fetchone()
        conn.close()

        if not liaison:
            return jsonify({'success': False, 'message': 'Liaison introuvable'}), 404

        # Création du PDF en mémoire
        buffer = BytesIO()
        
        # Configuration du document
        doc = SimpleDocTemplate(buffer, pagesize=letter, 
                              rightMargin=72, leftMargin=72,
                              topMargin=72, bottomMargin=72)
        
        # Création d'un nouveau set de styles pour éviter les conflits
        styles = getSampleStyleSheet()
        
        # Définition de styles personnalisés avec des noms uniques
        styles.add(ParagraphStyle(name='JustifyCustom', alignment=4))
        styles.add(ParagraphStyle(name='CenterCustom', alignment=1))
        styles.add(ParagraphStyle(name='ContractTitleCustom', 
                                 fontSize=16, 
                                 alignment=1, 
                                 spaceAfter=12,
                                 fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle(name='SectionTitleCustom', 
                                 fontSize=12, 
                                 spaceBefore=12, 
                                 spaceAfter=6,
                                 fontName='Helvetica-Bold'))
        
        logo_path = os.path.join(app.static_folder, 'assets', 'images1', 'logo-at.png')
        logo = Image(logo_path, width=2*inch, height=1*inch)
        
        date_debut = datetime.datetime.now().strftime('%d/%m/%Y')
        date_fin = (datetime.datetime.now() + datetime.timedelta(days=365)).strftime('%d/%m/%Y')
        
        elements = []
        
        elements.append(logo)
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("CONTRAT DE LIAISON SPÉCIALISÉE", styles['ContractTitleCustom']))
        elements.append(Spacer(1, 24))
        
        elements.append(Paragraph("<b>ENTRE</b>", styles['Normal']))
        elements.append(Paragraph("Algérie Télécom, société de droit algérien", styles['Normal']))
        elements.append(Paragraph("Siège social: Alger Centre", styles['Normal']))
        elements.append(Paragraph("Représentée par son Directeur Général", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ET</b>", styles['Normal']))
        elements.append(Paragraph(f"{liaison[1]}", styles['Normal']))
        elements.append(Paragraph(f"Institution: {liaison[8]}", styles['Normal']))
        elements.append(Paragraph(f"Adresse: {liaison[4]}", styles['Normal']))
        elements.append(Paragraph(f"SIRET: {liaison[9]}", styles['Normal']))
        elements.append(Paragraph("Représenté par: _________________________", styles['Normal']))
        elements.append(Spacer(1, 24))
        
        elements.append(Paragraph("<b>PRÉAMBULE</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("Algérie Télécom propose des services de liaisons spécialisées et le Client souhaite bénéficier de ces services.", styles['Normal']))
        elements.append(Paragraph("Les parties conviennent de ce qui suit:", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 1 - OBJET</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph(f"Le présent contrat a pour objet la fourniture par Algérie Télécom au Client d'une liaison spécialisée de type {liaison[7]} entre les points suivants:", styles['Normal']))
        elements.append(Paragraph(f"- Extrémité A: {liaison[5]}", styles['Normal']))
        elements.append(Paragraph(f"- Extrémité B: {liaison[6]}", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 2 - DURÉE</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph(f"Le présent contrat est conclu pour une durée de douze (12) mois à compter de la date de signature.", styles['Normal']))
        elements.append(Paragraph(f"Date de début: {date_debut}", styles['Normal']))
        elements.append(Paragraph(f"Date de fin: {date_fin}", styles['Normal']))
        elements.append(Paragraph("Le contrat sera renouvelé tacitement par période d'un an sauf résiliation par l'une des parties par lettre recommandée avec accusé de réception trois mois avant la date d'échéance.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 3 - PRIX ET PAIEMENT</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph(f"Le prix de la prestation est fixé à {liaison[10]} DA (Dinars Algériens) hors taxes.", styles['Normal']))
        elements.append(Paragraph(f"Conditions de paiement: {liaison[11]}", styles['Normal']))
        elements.append(Paragraph("Tout retard de paiement entraînera l'application de pénalités de retard au taux légal en vigueur.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 4 - ENGAGEMENTS</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("<b>4.1 Engagements du Client</b>", styles['Normal']))
        elements.append(Paragraph("- Utiliser la liaison conformément à sa destination et aux lois en vigueur", styles['Normal']))
        elements.append(Paragraph("- Payer les factures dans les délais convenus", styles['Normal']))
        elements.append(Paragraph("- Informer Algérie Télécom de tout changement affectant les informations fournies", styles['Normal']))
        
        elements.append(Paragraph("<b>4.2 Engagements d'Algérie Télécom</b>", styles['Normal']))
        elements.append(Paragraph("- Fournir un service continu et de qualité conformément aux standards du secteur", styles['Normal']))
        elements.append(Paragraph("- Maintenir une disponibilité du service d'au moins 99.9%", styles['Normal']))
        elements.append(Paragraph("- Intervenir dans les meilleurs délais en cas de panne", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 5 - RÉSILIATION</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("En cas de manquement grave aux obligations contractuelles par l'une des parties, le contrat pourra être résilié de plein droit après mise en demeure restée sans effet pendant 30 jours.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 6 - CONFIDENTIALITÉ</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("Les parties s'engagent à garder confidentielles toutes les informations échangées dans le cadre de ce contrat.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Spacer(1, 48))
        signature_table = Table([
            [Paragraph("Pour Algérie Télécom,", styles['Normal']), 
             Paragraph("Pour le Client,", styles['Normal'])],
            [Spacer(1, 36), Spacer(1, 36)],  
            [Paragraph("Le Directeur Général", styles['Normal']), 
             Paragraph("Le Représentant Légal", styles['Normal'])],
            [Spacer(1, 12), Spacer(1, 12)],
            [Paragraph(f"Fait à Alger, le {date_debut}", styles['Normal']), 
             Paragraph("Fait à _____, le ______", styles['Normal'])]
        ], colWidths=[250, 250])
        
        signature_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ALIGN', (0,0), (0,-1), 'CENTER'),
            ('ALIGN', (1,0), (1,-1), 'CENTER'),
        ]))
        
        elements.append(signature_table)
        
        elements.append(Spacer(1, 36))
        elements.append(Paragraph("<i>Ce document constitue un contrat officiel entre Algérie Télécom et le client</i>", styles['Italic']))
        
        doc.build(elements)
        
        buffer.seek(0)
        response = make_response(buffer.getvalue())
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'inline; filename=contrat_liaison_{liaison_id}.pdf'
        
        return response

    except Exception as e:
        print(f"Erreur génération contrat PDF: {str(e)}")
        return jsonify({'success': False, 'message': f"Erreur lors de la génération du contrat: {str(e)}"}), 500


def envoyer_mail_avec_piece(destinataire, sujet, contenu, piece_jointe=None, nom_piece=None):
    try:
        msg = Message(
            subject=sujet,
            recipients=[destinataire],
            body=contenu
        )
        
        if piece_jointe and nom_piece:
            msg.attach(
                filename=nom_piece,
                content_type="application/pdf",
                data=piece_jointe
            )
        
        mail.send(msg)
        print(f"Email avec pièce jointe envoyé à {destinataire}")
        return True
    except Exception as e:
        print(f"ERREUR - Impossible d'envoyer l'email : {e}")
        return False
@app.route('/create_contract/<int:liaison_id>', methods=['POST'])
def create_contract(liaison_id):
    try:
        pdf_bytes = generate_contract_pdf_bytes(liaison_id)
        
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT l.nom, l.email 
            FROM liaisons l 
            WHERE id = ?
        ''', (liaison_id,))
        client = cursor.fetchone()
        
        if not client:
            return jsonify({'success': False, 'message': 'Client introuvable'}), 404
        
        cursor.execute('''
            INSERT INTO contracts (liaison_id, client_email, contract_content)
            VALUES (?, ?, ?)
        ''', (liaison_id, client[1], sqlite3.Binary(pdf_bytes)))
        conn.commit()
        
        sujet = "Votre contrat de liaison spécialisée - Algérie Télécom"
        contenu = f"""Bonjour {client[0]},

Veuillez trouver ci-joint votre contrat de liaison spécialisée signé avec Algérie Télécom.

Nous vous remercions pour votre confiance et restons à votre disposition pour toute information complémentaire.

Cordialement,
Le service technique d'Algérie Télécom
"""
        
        envoyer_mail_avec_piece(
            destinataire=client[1],
            sujet=sujet,
            contenu=contenu,
            piece_jointe=pdf_bytes,
            nom_piece=f"Contrat_Liaison_{liaison_id}.pdf"
        )
        
        cursor.execute("UPDATE liaisons SET statut = 'traité' WHERE id = ?", (liaison_id,))
        conn.commit()
        conn.close()
        
        response = make_response(pdf_bytes)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename=contrat_liaison_{liaison_id}.pdf'
        return response
    
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
def generate_contract_pdf_bytes(liaison_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT l.id, l.nom, l.email, l.telephone, l.adresse, 
                   l.extremite_a, l.extremite_b, l.type_liaison,
                   l.institution, l.siret
            FROM liaisons l
            WHERE l.id = ?
        ''', (liaison_id,))
        
        liaison = cursor.fetchone()
        conn.close()

        if not liaison:
            raise Exception('Liaison introuvable')

        buffer = BytesIO()
        
        doc = SimpleDocTemplate(buffer, pagesize=letter, 
                              rightMargin=72, leftMargin=72,
                              topMargin=72, bottomMargin=72)
        
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name='JustifyCustom', alignment=4))
        styles.add(ParagraphStyle(name='CenterCustom', alignment=1))
        styles.add(ParagraphStyle(name='ContractTitleCustom', 
                                 fontSize=16, 
                                 alignment=1, 
                                 spaceAfter=12,
                                 fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle(name='SectionTitleCustom', 
                                 fontSize=12, 
                                 spaceBefore=12, 
                                 spaceAfter=6,
                                 fontName='Helvetica-Bold'))
        
        logo_path = os.path.join(app.static_folder, 'assets', 'images1', 'logo-at.png')
        logo = Image(logo_path, width=2*inch, height=1*inch)
        
        date_debut = datetime.datetime.now().strftime('%d/%m/%Y')
        date_fin = (datetime.datetime.now() + datetime.timedelta(days=365)).strftime('%d/%m/%Y')
        
        elements = []
        
        elements.append(logo)
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("CONTRAT DE LIAISON SPÉCIALISÉE", styles['ContractTitleCustom']))
        elements.append(Spacer(1, 24))
        
        elements.append(Paragraph("<b>ENTRE</b>", styles['Normal']))
        elements.append(Paragraph("Algérie Télécom, société de droit algérien", styles['Normal']))
        elements.append(Paragraph("Siège social: Alger Centre", styles['Normal']))
        elements.append(Paragraph("Représentée par son Directeur Général", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ET</b>", styles['Normal']))
        elements.append(Paragraph(f"{liaison[1]}", styles['Normal']))
        elements.append(Paragraph(f"Institution: {liaison[8]}", styles['Normal']))
        elements.append(Paragraph(f"Adresse: {liaison[4]}", styles['Normal']))
        elements.append(Paragraph(f"SIRET: {liaison[9]}", styles['Normal']))
        elements.append(Paragraph("Représenté par: _________________________", styles['Normal']))
        elements.append(Spacer(1, 24))
        
        elements.append(Paragraph("<b>PRÉAMBULE</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("Algérie Télécom propose des services de liaisons spécialisées et le Client souhaite bénéficier de ces services.", styles['Normal']))
        elements.append(Paragraph("Les parties conviennent de ce qui suit:", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 1 - OBJET</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph(f"Le présent contrat a pour objet la fourniture par Algérie Télécom au Client d'une liaison spécialisée de type {liaison[7]} entre les points suivants:", styles['Normal']))
        elements.append(Paragraph(f"- Extrémité A: {liaison[5]}", styles['Normal']))
        elements.append(Paragraph(f"- Extrémité B: {liaison[6]}", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 2 - DURÉE</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph(f"Le présent contrat est conclu pour une durée de douze (12) mois à compter de la date de signature.", styles['Normal']))
        elements.append(Paragraph(f"Date de début: {date_debut}", styles['Normal']))
        elements.append(Paragraph(f"Date de fin: {date_fin}", styles['Normal']))
        elements.append(Paragraph("Le contrat sera renouvelé tacitement par période d'un an sauf résiliation par l'une des parties par lettre recommandée avec accusé de réception trois mois avant la date d'échéance.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 3 - PRIX ET PAIEMENT</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("Le prix de la prestation sera déterminé selon le devis accepté par les deux parties.", styles['Normal']))
        elements.append(Paragraph("Les conditions de paiement seront spécifiées dans le devis correspondant.", styles['Normal']))
        elements.append(Paragraph("Tout retard de paiement entraînera l'application de pénalités de retard au taux légal en vigueur.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 4 - ENGAGEMENTS</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("<b>4.1 Engagements du Client</b>", styles['Normal']))
        elements.append(Paragraph("- Utiliser la liaison conformément à sa destination et aux lois en vigueur", styles['Normal']))
        elements.append(Paragraph("- Payer les factures dans les délais convenus", styles['Normal']))
        elements.append(Paragraph("- Informer Algérie Télécom de tout changement affectant les informations fournies", styles['Normal']))
        
        elements.append(Paragraph("<b>4.2 Engagements d'Algérie Télécom</b>", styles['Normal']))
        elements.append(Paragraph("- Fournir un service continu et de qualité conformément aux standards du secteur", styles['Normal']))
        elements.append(Paragraph("- Maintenir une disponibilité du service d'au moins 99.9%", styles['Normal']))
        elements.append(Paragraph("- Intervenir dans les meilleurs délais en cas de panne", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 5 - RÉSILIATION</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("En cas de manquement grave aux obligations contractuelles par l'une des parties, le contrat pourra être résilié de plein droit après mise en demeure restée sans effet pendant 30 jours.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph("<b>ARTICLE 6 - CONFIDENTIALITÉ</b>", styles['SectionTitleCustom']))
        elements.append(Paragraph("Les parties s'engagent à garder confidentielles toutes les informations échangées dans le cadre de ce contrat.", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        elements.append(Spacer(1, 48))
        signature_table = Table([
            [Paragraph("Pour Algérie Télécom,", styles['Normal']), 
             Paragraph("Pour le Client,", styles['Normal'])],
            [Spacer(1, 36), Spacer(1, 36)],
            [Paragraph("Le Directeur Général", styles['Normal']), 
             Paragraph("Le Représentant Légal", styles['Normal'])],
            [Spacer(1, 12), Spacer(1, 12)],
            [Paragraph(f"Fait à Alger, le {date_debut}", styles['Normal']), 
             Paragraph("Fait à _____, le ______", styles['Normal'])]
        ], colWidths=[250, 250])
        
        signature_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ALIGN', (0,0), (0,-1), 'CENTER'),
            ('ALIGN', (1,0), (1,-1), 'CENTER'),
        ]))
        
        elements.append(signature_table)
        
        elements.append(Spacer(1, 36))
        elements.append(Paragraph("<i>Ce document constitue un contrat officiel entre Algérie Télécom et le client</i>", styles['Italic']))
        
        doc.build(elements)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        return pdf_bytes

    except Exception as e:
        raise Exception(f"Erreur génération contrat PDF: {str(e)}")        

@app.route('/get_faisabilitee/<int:liaison_id>', methods=['GET'])
def get_faisabilitee(liaison_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        cursor.execute('SELECT faisabilitee FROM liaisons WHERE id = ?', (liaison_id,))
        result = cursor.fetchone()
        conn.close()

        if result:
            return jsonify({
                'success': True, 
                'faisabilitee': result[0],
            })
        else:
            return jsonify({'success': False, 'error': 'Liaison introuvable'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
    
    
import random
import string

@app.route('/assign_dossier_number/<int:liaison_id>', methods=['POST'])
def assign_dossier_number(liaison_id):
    try:
        year = datetime.datetime.now().strftime('%Y')
        random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        dossier_number = f"LS-{year}-{random_part}"

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT nom, email, type_liaison, extremite_a, extremite_b 
            FROM liaisons 
            WHERE id = ?
        ''', (liaison_id,))
        liaison = cursor.fetchone()
        
        if not liaison:
            return jsonify({'success': False, 'message': 'Liaison introuvable'}), 404
        
        nom_client, email_client, type_liaison, extremite_a, extremite_b = liaison

        cursor.execute("UPDATE liaisons SET dossier_number = ? WHERE id = ?", 
                      (dossier_number, liaison_id))
        
        conn.commit()
        
        sujet = f"Votre dossier de liaison spécialisée - {dossier_number}"
        contenu = f"""Bonjour {nom_client},

Nous vous informons qu'un numéro de dossier a été attribué à votre demande de liaison spécialisée.

Détails de votre demande:
- Référence dossier: {dossier_number}
- Type de liaison: {type_liaison}
- Point A: {extremite_a}
- Point B: {extremite_b}

Votre demande est maintenant en cours de traitement par notre service technique. 
Vous serez informé des prochaines étapes de l'installation.

Vous pouvez consulter l'état d'avancement de votre dossier à tout moment depuis votre espace client.

Cordialement,
Le service Corporate d'Algérie Télécom
"""

        envoyer_mail(email_client, sujet, contenu)
        
        conn.close()
        
        return jsonify({
            'success': True,
            'dossier_number': dossier_number,
            'message': 'Numéro de dossier attribué et email envoyé au client'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500 
@app.route('/send_email', methods=['POST'])
def send_email():
    try:
        data = request.get_json()
        recipient = data.get("to", "default@example.com")
        msg = Message(
            subject="Test d'envoi",
            recipients=[recipient],
            body="Ceci est un email envoyé depuis un bouton."
        )
        mail.send(msg)
        return "Email envoyé avec succès", 200
    except Exception as e:
        return str(e), 500
@app.route('/transmit_notification', methods=['POST'])
def transmit_notification():
    try:
        data = request.get_json()
        notification_id = data.get('notification_id')

        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()

        cursor.execute("UPDATE notifications SET status = 'read' WHERE id = ?", (notification_id,))
        conn.commit()

        return jsonify({'success': True, 'message': 'Notification transmise avec succès'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()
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

def resiliation():
    return render_template("resiliationcorporate.html")
@app.route('/mark_request_processed/<int:liaison_id>', methods=['POST'])
def mark_request_processed(liaison_id):
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("UPDATE liaisons SET statut = 'traité' WHERE id = ?", (liaison_id,))
        
        conn.commit()
        conn.close()
        return jsonify({'success': True})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
def update_notifications_table():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("PRAGMA table_info(notifications)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'status' not in columns:
            cursor.execute("ALTER TABLE notifications ADD COLUMN status TEXT DEFAULT 'unread'")
            conn.commit()
            print("Colonne 'status' ajoutée à la table notifications")
            
        conn.close()
    except Exception as e:
        print(f"Erreur lors de la mise à jour de la table notifications: {e}")
def update_liaisons_table():
    try:
        conn = sqlite3.connect('users2.db')
        cursor = conn.cursor()
        
        cursor.execute("PRAGMA table_info(liaisons)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'dossier_number' not in columns:
            cursor.execute("ALTER TABLE liaisons ADD COLUMN dossier_number TEXT")
            conn.commit()
            print("Colonne 'dossier_number' ajoutée à la table liaisons")
            
        conn.close()
    except Exception as e:
        print(f"Erreur lors de la mise à jour de la table liaisons: {e}")
if __name__ == '__main__':
    initialize_corporate_users()
    update_devis_table()
    update_liaisons_table()
    socketio.run(app, debug=True, port=5001)
    update_notifications_table()