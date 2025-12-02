from flask import Flask, render_template, request, redirect, url_for, flash, send_file
import sqlite3
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, unset_jwt_cookies
from flask import make_response, g
import os
from datetime import timedelta, datetime
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from io import BytesIO
import random
import string
from flask_mail import Mail, Message
app = Flask(__name__)
DB_PATH = os.path.abspath("C:\\Users\\zaiba\\PROJETAlgTelecom\\venv\\users2.db")
app.secret_key = 'your_secret_key'
app.config['JWT_SECRET_KEY'] = 'your_jwt_secret_key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=20)
app.config['JWT_TOKEN_LOCATION'] = ['cookies']
app.config['JWT_COOKIE_CSRF_PROTECT'] = False 
app.config['JWT_COOKIE_SECURE'] = False 
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = 'zaibafadila@gmail.com'  
app.config['MAIL_PASSWORD'] = 'vyoggeokfujgybyg'  
app.config['MAIL_DEFAULT_SENDER'] = 'zaibafadila@gmail.com'

mail = Mail(app)

jwt = JWTManager(app)

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error):
    if hasattr(g, 'db'):
        g.db.close()

def init_db():
    """Initialise la base de données avec les tables nécessaires"""
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS factures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liaison_id INTEGER NOT NULL,
            date_creation TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            montant REAL NOT NULL,
            numero_facture TEXT NOT NULL UNIQUE,
            pdf_content BLOB,
            FOREIGN KEY (liaison_id) REFERENCES liaisons(id)
        )
    ''')
    
    db.commit()

def generate_invoice_number():
    """Génère un numéro de facture unique"""
    prefix = "FACT-AT-"
    date_part = datetime.now().strftime("%Y%m%d")
    random_part = ''.join(random.choices(string.digits, k=6))
    return f"{prefix}{date_part}-{random_part}"

def create_pdf_facture(liaison_data):
    """Crée un PDF de facture et retourne son contenu binaire"""
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    
    styles = getSampleStyleSheet()
    
    p.setFont("Helvetica-Bold", 20)
    p.drawCentredString(width/2, height - 50, "Algérie Télécom")
    p.setFont("Helvetica", 12)
    p.drawCentredString(width/2, height - 70, "Service Commercial")
    p.drawCentredString(width/2, height - 90, "Alger Centre, Alger")
    p.drawCentredString(width/2, height - 110, "Tél: +213 21 66 66 66")
    
    invoice_number = generate_invoice_number()
    p.setFont("Helvetica-Bold", 16)
    p.drawString(400, height - 50, "FACTURE")
    p.setFont("Helvetica", 12)
    p.drawString(400, height - 70, f"N°: {invoice_number}")
    p.drawString(400, height - 90, f"Date: {datetime.now().strftime('%d/%m/%Y')}")
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, height - 150, "Client:")
    p.setFont("Helvetica", 12)
    p.drawString(50, height - 170, f"{liaison_data['client']}")
    p.drawString(50, height - 190, f"{liaison_data['adresse']}")
    p.drawString(50, height - 210, f"Tél: {liaison_data['telephone']}")
    p.drawString(50, height - 230, f"Email: {liaison_data['email']}")
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, height - 270, "Détails de la facture")
    
    data = [
        ['Description', 'Quantité', 'Prix unitaire', 'Total'],
        ['Installation liaison fibre optique', '1', f"€{liaison_data['montant']:.2f}", f"€{liaison_data['montant']:.2f}"]
    ]
    
    table = Table(data, colWidths=[250, 70, 90, 90])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    table.wrapOn(p, width - 100, height)
    table.drawOn(p, 50, height - 350)
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(400, height - 380, f"Total: €{liaison_data['montant']:.2f}")
    
    p.setFont("Helvetica", 10)
    p.drawString(50, height - 420, "Conditions de paiement: 30 jours net")
    p.drawString(50, height - 440, "TVA non applicable, article 293 B du CGI")
    
    p.setFont("Helvetica", 10)
    p.drawString(400, height - 500, "Pour Algérie Télécom")
    p.drawString(400, height - 520, "Le Service Commercial")
    
    p.showPage()
    p.save()
    
    buffer.seek(0)
    pdf_content = buffer.getvalue()
    buffer.close()
    
    return pdf_content, invoice_number

@app.route('/generer_facture/<int:liaison_id>')
def generer_facture(liaison_id):
    try:
        db = get_db()
        cursor = db.cursor()
        
        cursor.execute('''
            SELECT 
                liaisons.id AS liaison_id,
                liaisons.nom AS client,
                liaisons.email,
                liaisons.telephone,
                liaisons.adresse,
                liaisons.dossier_number,
                devis.montant
            FROM liaisons
            LEFT JOIN devis ON devis.liaison_id = liaisons.id
            WHERE liaisons.id = ?
        ''', (liaison_id,))
        
        liaison = cursor.fetchone()
        
        if not liaison:
            flash("Liaison non trouvée", "danger")
            return redirect(url_for('commercial'))
        
        liaison_data = {
            'client': liaison['client'],
            'email': liaison['email'],
            'telephone': liaison['telephone'],
            'adresse': liaison['adresse'],
            'dossier': liaison['dossier_number'],
            'montant': liaison['montant'] or 0.0
        }
        
        pdf_content, invoice_number = create_pdf_facture(liaison_data)
        
        cursor.execute('''
            INSERT INTO factures (liaison_id, montant, numero_facture, pdf_content)
            VALUES (?, ?, ?, ?)
        ''', (liaison_id, liaison_data['montant'], invoice_number, sqlite3.Binary(pdf_content)))
        db.commit()
        
        # Envoi de l'email au client
        try:
            msg = Message(
                subject=f"Votre facture {invoice_number} - Algérie Télécom",
                recipients=[liaison_data['email']],
                sender=app.config['MAIL_DEFAULT_SENDER']
            )
            msg.body = f"""Bonjour {liaison_data['client']},
            
Votre facture n° {invoice_number} d'un montant de €{liaison_data['montant']:.2f} est prête.

Vous trouverez la facture en pièce jointe.

Cordialement,
Le service commercial d'Algérie Télécom
"""
            msg.attach(
                filename=f"facture_{invoice_number}.pdf",
                content_type="application/pdf",
                data=pdf_content
            )
            mail.send(msg)
            flash("Facture générée et envoyée par email avec succès", "success")
        except Exception as email_error:
            app.logger.error(f"Erreur d'envoi d'email: {str(email_error)}")
            flash("Facture générée mais échec de l'envoi par email", "warning")
        
        return send_file(
            BytesIO(pdf_content),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'facture_{invoice_number}.pdf'
        )
    
    except Exception as e:
        app.logger.error(f"Erreur lors de la génération de la facture: {str(e)}")
        flash("Une erreur s'est produite lors de la génération de la facture", "danger")
        return redirect(url_for('commercial'))
@app.route('/telecharger_facture/<int:facture_id>')
def telecharger_facture(facture_id):
    try:
        db = get_db()
        cursor = db.cursor()
        
        cursor.execute('''
            SELECT numero_facture, pdf_content FROM factures WHERE id = ?
        ''', (facture_id,))
        
        facture = cursor.fetchone()
        
        if not facture:
            flash("Facture non trouvée", "danger")
            return redirect(url_for('commercial'))
        
        return send_file(
            BytesIO(facture['pdf_content']),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'facture_{facture["numero_facture"]}.pdf'
        )
    
    except Exception as e:
        app.logger.error(f"Erreur lors du téléchargement de la facture: {str(e)}")
        flash("Une erreur s'est produite lors du téléchargement de la facture", "danger")
        return redirect(url_for('commercial'))

@app.route('/')
def home():
    return render_template('homecommercial.html')

@app.route('/log', methods=['GET', 'POST'])
def log():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if not username.endswith('@commercial-alg-telecom.dz'):
            flash("Seuls les utilisateurs @commercial peuvent se connecter", "danger")
            return redirect(url_for('log'))

        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT password FROM commercial_users WHERE username = ?", (username,))
        user = cursor.fetchone()

        if user and check_password_hash(user['password'], password):
            access_token = create_access_token(identity=username)
            response = make_response(redirect(url_for('commercial')))
            response.set_cookie('access_token', access_token, httponly=True, secure=True)
            flash("Connexion réussie", "success")
            return response
        else:
            flash("Nom d'utilisateur ou mot de passe incorrect", "danger")
            return redirect(url_for('log'))

    return render_template('logcommercial.html')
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
@app.route('/commercial')
def commercial():
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute('''
            SELECT 
                liaisons.id AS liaison_id,
                liaisons.nom AS client,
                liaisons.email,
                liaisons.telephone,
                liaisons.adresse,
                liaisons.dossier_number,
                liaisons.date_creation AS date_liaison,
                devis.id AS devis_id,
                devis.montant,
                devis.date_creation AS date_devis,
                devis.statut,
                factures.id AS facture_id,   -- Ajout de l'id de la facture
                CASE WHEN factures.id IS NOT NULL THEN 1 ELSE 0 END AS facture_generee
            FROM liaisons
            LEFT JOIN devis ON devis.liaison_id = liaisons.id
            LEFT JOIN factures ON factures.liaison_id = liaisons.id  -- Jointure avec factures
            WHERE liaisons.dossier_number IS NOT NULL AND liaisons.dossier_number != ''
            ORDER BY liaisons.date_creation DESC
        ''')
        
        liaisons = cursor.fetchall()
        
        factures = []
        for liaison in liaisons:
            facture = {
                'id': liaison['liaison_id'],
                'client': liaison['client'],
                'dossier': liaison['dossier_number'],
                'date': liaison['date_liaison'],
                'montant': liaison['montant'] or 0.0,
                'statut': liaison['statut'] or 'inconnu',
                'email': liaison['email'],
                'telephone': liaison['telephone'],
                'adresse': liaison['adresse'],
                'facture_generee': liaison['facture_generee'],  # Indicateur si facture générée
                'facture_id': liaison['facture_id']  # ID de la facture
            }
            factures.append(facture)
        
        total_invoices = len(factures)
        total_amount = sum(f['montant'] for f in factures) if factures else 0
        pending_amount = sum(f['montant'] for f in factures if f['statut'] and f['statut'].lower() == 'en attente') if factures else 0
        
        return render_template('commercial.html', 
                               factures=factures,
                               total_invoices=total_invoices,
                               total_amount=total_amount,
                               pending_amount=pending_amount)
    
    except Exception as e:
        app.logger.error(f"Erreur lors de la récupération des données: {str(e)}")
        flash("Une erreur s'est produite lors du chargement des données", "danger")
        return render_template('commercial.html', 
                               factures=[],
                               total_invoices=0,
                               total_amount=0,
                               pending_amount=0)
if __name__ == '__main__':
    app.run(debug=True, port=5004)