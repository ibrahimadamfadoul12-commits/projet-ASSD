import os
import io
import csv
import flask
import pulp

from flask import (
    request, render_template, redirect, url_for, Flask,
    flash, jsonify, session, Response, send_file
)
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.units import cm

from ml_module import predire_match, entrainer_modele
from weather_module import obtenir_meteo_actuelle, obtenir_previsions_5jours, coefficient_meteo
from pricing_module import ajuster_prix_categories, entrainer_modele_prix


# ============================================================
# CREATION DE L'APPLICATION
# ============================================================
app = Flask(__name__)

# ============================================================
# CONFIGURATION BASE DE DONNEES - WampServer
# ============================================================
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "stade_mandjafa")

DATABASE_URL = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"

app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ECHO"] = False
app.config["SQLALCHEMY_POOL_SIZE"] = 10
app.config["SQLALCHEMY_MAX_OVERFLOW"] = 20
app.config["SQLALCHEMY_POOL_RECYCLE"] = 3600
app.config["SQLALCHEMY_POOL_TIMEOUT"] = 30

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "cle_secrete_olympiat_ndjamena")

# ============================================================
# INITIALISATION DE LA BASE DE DONNEES
# ============================================================
from models import db, Reservation, ContactMessage

db.init_app(app)  # <-- C'EST ICI QUE db EST INITIALISE

# ============================================================
# CONFIGURATION ADMIN
# ============================================================
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = generate_password_hash(os.getenv("ADMIN_PASSWORD", "admin2026"))


# ============================================================
# CONFIGURATION GENERALE
# ============================================================
CAPACITE_STADE = 30000

INFOS_PLACES_BASE = {
    "Abonne": {
        "prix": 10000,
        "stock_initial": 5000
    },
    "Occasionnel": {
        "prix": 5000,
        "stock_initial": 10000
    },
    "VIP": {
        "prix": 25000,
        "stock_initial": 3000
    },
    "Groupe": {
        "prix": 3000,
        "stock_initial": 12000
    }
}


MATCHS_A_VENIR = [
    {
        "id": 1,
        "domicile": "Tchad",
        "exterieur": "RCA",
        "date": "2026-10-12",
        "classement_dom": 4,
        "classement_ext": 5
    },
    {
        "id": 2,
        "domicile": "Tchad",
        "exterieur": "Algeria",
        "date": "2026-02-20",
        "classement_dom": 4,
        "classement_ext": 2
    },
    {
        "id": 3,
        "domicile": "Tchad",
        "exterieur": "Soudan",
        "date": "2026-02-25",
        "classement_dom": 4,
        "classement_ext": 9
    }
]


# ============================================================
# DECORATEUR D'AUTHENTIFICATION
# ============================================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("admin_logged"):
            flash("Veuillez vous connecter pour acceder a l'administration.", "error")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================
# FONCTIONS UTILITAIRES
# ============================================================
def total_tickets_vendus():
    return db.session.query(db.func.sum(Reservation.quantite)).scalar() or 0


def tickets_vendus_par_categorie(categorie):
    return (
        db.session.query(db.func.sum(Reservation.quantite))
        .filter_by(categorie=categorie)
        .scalar()
        or 0
    )


def calculer_prix_dynamiques():
    meteo = obtenir_meteo_actuelle()
    coef_meteo = coefficient_meteo(meteo.get("condition", "Clear"))

    match = MATCHS_A_VENIR[0]
    prediction = predire_match(match["domicile"], match["exterieur"])

    popularite = prediction.get("popularite", 60) / 100

    try:
        jour_semaine = datetime.strptime(match["date"], "%Y-%m-%d").weekday()
    except Exception:
        jour_semaine = datetime.utcnow().weekday()

    prix_dynamiques = ajuster_prix_categories(
        prix_base_dict=INFOS_PLACES_BASE,
        popularite=popularite,
        meteo_coef=coef_meteo,
        jour_semaine=jour_semaine,
        classement_dom=match.get("classement_dom", 5),
        classement_ext=match.get("classement_ext", 8)
    )

    return prix_dynamiques


def places_avec_stock(prix_dynamiques=None):
    places = {}

    for categorie, infos in INFOS_PLACES_BASE.items():
        vendus = tickets_vendus_par_categorie(categorie)
        stock_restant = infos["stock_initial"] - vendus

        if prix_dynamiques and categorie in prix_dynamiques:
            prix = prix_dynamiques[categorie]["prix_optimise"]
        else:
            prix = infos["prix"]

        places[categorie] = {
            "prix": prix,
            "prix_base": infos["prix"],
            "stock": max(0, stock_restant),
            "stock_initial": infos["stock_initial"]
        }

    return places


# ============================================================
# ROUTES PUBLIQUES
# ============================================================
@app.route("/")
def accueil():
    total_vendus = total_tickets_vendus()
    dispo = CAPACITE_STADE - total_vendus

    meteo = obtenir_meteo_actuelle()
    previsions = obtenir_previsions_5jours()

    predictions_matchs = []
    for match in MATCHS_A_VENIR:
        prediction = predire_match(match["domicile"], match["exterieur"])
        prediction["date"] = match["date"]
        prediction["classement_dom"] = match.get("classement_dom", "-")
        prediction["classement_ext"] = match.get("classement_ext", "-")
        predictions_matchs.append(prediction)

    total_matchs = 47

    return render_template(
        "Index.html",
        dispo=dispo,
        total_vendus=total_vendus,
        meteo=meteo,
        previsions=previsions,
        predictions_matchs=predictions_matchs,
        total_matchs=total_matchs
    )


@app.route("/reservation", methods=["GET", "POST"])
def reservation():
    prix_dynamiques = calculer_prix_dynamiques()
    places = places_avec_stock(prix_dynamiques)

    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        email = request.form.get("email", "").strip()
        type_ticket = request.form.get("type_ticket", "").strip()

        try:
            quantite = int(request.form.get("quantite", 1))
        except ValueError:
            quantite = 1

        if not nom or not email or not type_ticket:
            flash("Veuillez remplir tous les champs obligatoires.", "error")
            return redirect(url_for("reservation"))

        if type_ticket not in places:
            flash("Categorie de ticket invalide.", "error")
            return redirect(url_for("reservation"))

        if quantite <= 0:
            flash("La quantite doit etre superieure a zero.", "error")
            return redirect(url_for("reservation"))

        stock_disponible = places[type_ticket]["stock"]

        if quantite > stock_disponible:
            flash("Stock insuffisant pour cette categorie.", "error")
            return redirect(url_for("reservation"))

        prix_unitaire = places[type_ticket]["prix"]
        total = prix_unitaire * quantite

        nouvelle_reservation = Reservation(
            nom=nom,
            email=email,
            type_ticket=type_ticket,
            categorie=type_ticket,
            quantite=quantite,
            prix_unitaire=prix_unitaire,
            total_fcfa=total
        )

        db.session.add(nouvelle_reservation)
        db.session.commit()

        # ============================================================
        # GENERATION AUTOMATIQUE DU QR CODE
        # ============================================================
        from qr_module.qr_generator import generate_qr_image, generate_unique_qr_code
        
        # Generer un code QR unique
        if not nouvelle_reservation.qr_code:
            nouvelle_reservation.qr_code = generate_unique_qr_code()
            db.session.commit()
        
        # Generer l'image QR
        qr_path = generate_qr_image(
            nouvelle_reservation.qr_code,
            nouvelle_reservation.nom,
            nouvelle_reservation.type_ticket,
            nouvelle_reservation.quantite,
            nouvelle_reservation.total_fcfa
        )

        flash(f"Merci {nom}, votre reservation est confirmee.", "success")
        return redirect(url_for("qr.view_ticket", qr_code=nouvelle_reservation.qr_code))

    return render_template(
        "Réservation.html",
        places=places,
        prix_dynamiques=prix_dynamiques
    )


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        numero = request.form.get("numero", "").strip()
        email = request.form.get("email", "").strip()
        msg = request.form.get("message", "").strip()

        if not nom or not email or not msg:
            flash("Veuillez remplir les champs obligatoires.", "error")
            return redirect(url_for("contact"))

        nouveau_message = ContactMessage(
            nom=nom,
            numero=numero,
            email=email,
            message=msg
        )

        db.session.add(nouveau_message)
        db.session.commit()

        flash("Message envoye avec succes a l'administration du stade.", "success")
        return redirect(url_for("contact"))

    return render_template("Contact.html")


@app.route("/services")
def services():
    return render_template("Service.html")


# ============================================================
# OPTIMISATION
# ============================================================
def optimiser(capacite, prix_abonne, prix_occasionnel, prix_vip, prix_groupe):
    x_abonne = pulp.LpVariable(
        "Abonne",
        lowBound=0,
        upBound=INFOS_PLACES_BASE["Abonne"]["stock_initial"],
        cat="Integer"
    )

    x_occasionnel = pulp.LpVariable(
        "Occasionnel",
        lowBound=0,
        upBound=INFOS_PLACES_BASE["Occasionnel"]["stock_initial"],
        cat="Integer"
    )

    x_vip = pulp.LpVariable(
        "VIP",
        lowBound=0,
        upBound=INFOS_PLACES_BASE["VIP"]["stock_initial"],
        cat="Integer"
    )

    x_groupe = pulp.LpVariable(
        "Groupe",
        lowBound=0,
        upBound=INFOS_PLACES_BASE["Groupe"]["stock_initial"],
        cat="Integer"
    )

    probleme = pulp.LpProblem("Maximiser_Revenu", pulp.LpMaximize)

    probleme += (
        x_abonne * prix_abonne
        + x_occasionnel * prix_occasionnel
        + x_vip * prix_vip
        + x_groupe * prix_groupe
    )

    probleme += x_abonne + x_occasionnel + x_vip + x_groupe <= capacite

    probleme.solve(pulp.PULP_CBC_CMD(msg=0))

    revenu_simplexe = pulp.value(probleme.objective)

    allocation_simplexe = {
        "Abonne": int(x_abonne.value() or 0),
        "Occasionnel": int(x_occasionnel.value() or 0),
        "VIP": int(x_vip.value() or 0),
        "Groupe": int(x_groupe.value() or 0)
    }

    places = [
        ("Abonne", prix_abonne, INFOS_PLACES_BASE["Abonne"]["stock_initial"]),
        ("Occasionnel", prix_occasionnel, INFOS_PLACES_BASE["Occasionnel"]["stock_initial"]),
        ("VIP", prix_vip, INFOS_PLACES_BASE["VIP"]["stock_initial"]),
        ("Groupe", prix_groupe, INFOS_PLACES_BASE["Groupe"]["stock_initial"])
    ]

    places.sort(key=lambda x: x[1], reverse=True)

    reste = capacite
    revenu_glouton = 0
    allocation_glouton = {}

    for nom, prix, max_places in places:
        prendre = min(reste, max_places)
        allocation_glouton[nom] = prendre
        revenu_glouton += prendre * prix
        reste -= prendre

    return {
        "simplexe_revenu": revenu_simplexe,
        "allocation_simplexe": allocation_simplexe,
        "glouton_revenu": revenu_glouton,
        "allocation_glouton": allocation_glouton
    }


# ============================================================
# AUTHENTIFICATION ADMIN
# ============================================================
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if username == ADMIN_USERNAME and check_password_hash(ADMIN_PASSWORD_HASH, password):
            session["admin_logged"] = True
            session["admin_username"] = username
            flash("Connexion reussie.", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("Identifiants incorrects.", "error")
            return redirect(url_for("admin_login"))

    return render_template("Admin_Login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("Vous etes deconnecte.", "success")
    return redirect(url_for("admin_login"))


# ============================================================
# TABLEAU DE BORD ADMIN
# ============================================================
@app.route("/admin-stade-ndjamena")
@login_required
def admin_dashboard():
    revenu = db.session.query(db.func.sum(Reservation.total_fcfa)).scalar() or 0
    total_vendus = total_tickets_vendus()
    dispo = CAPACITE_STADE - total_vendus

    abonne_count = tickets_vendus_par_categorie("Abonne")
    occasionnel_count = tickets_vendus_par_categorie("Occasionnel")
    vip_count = tickets_vendus_par_categorie("VIP")
    groupe_count = tickets_vendus_par_categorie("Groupe")

    nb_messages_non_lus = ContactMessage.query.filter_by(lu=False).count()
    nb_reservations_attente = Reservation.query.filter_by(statut="en_attente").count()

    prix_dynamiques = calculer_prix_dynamiques()

    resultats = optimiser(
        capacite=CAPACITE_STADE,
        prix_abonne=prix_dynamiques["Abonne"]["prix_optimise"],
        prix_occasionnel=prix_dynamiques["Occasionnel"]["prix_optimise"],
        prix_vip=prix_dynamiques["VIP"]["prix_optimise"],
        prix_groupe=prix_dynamiques["Groupe"]["prix_optimise"]
    )

    evolution = (
        db.session.query(
            db.func.date(Reservation.date_reservation),
            db.func.sum(Reservation.quantite)
        )
        .group_by(db.func.date(Reservation.date_reservation))
        .order_by(db.func.date(Reservation.date_reservation))
        .all()
    )

    dates = [str(e[0]) for e in evolution]
    quantites = [int(e[1]) for e in evolution]

    predictions_matchs = []
    for match in MATCHS_A_VENIR:
        prediction = predire_match(match["domicile"], match["exterieur"])
        prediction["date"] = match["date"]
        prediction["classement_dom"] = match.get("classement_dom", "-")
        prediction["classement_ext"] = match.get("classement_ext", "-")
        predictions_matchs.append(prediction)

    return render_template(
        "Admin.html",
        revenu=revenu,
        total_vendus=total_vendus,
        dispo=dispo,
        abonne_count=abonne_count,
        occasionnel_count=occasionnel_count,
        vip_count=vip_count,
        groupe_count=groupe_count,
        simplexe_revenu=resultats["simplexe_revenu"],
        allocation_simplexe=resultats["allocation_simplexe"],
        glouton_revenu=resultats["glouton_revenu"],
        allocation_glouton=resultats["allocation_glouton"],
        prix_dynamiques=prix_dynamiques,
        dates=dates,
        quantites=quantites,
        nb_messages_non_lus=nb_messages_non_lus,
        nb_reservations_attente=nb_reservations_attente,
        predictions_matchs=predictions_matchs
    )


# ============================================================
# GESTION DES CLIENTS
# ============================================================
@app.route("/admin/clients")
@login_required
def admin_clients():
    recherche = request.args.get("q", "").strip()

    if recherche:
        clients = Reservation.query.filter(
            db.or_(
                Reservation.nom.like(f"%{recherche}%"),
                Reservation.email.like(f"%{recherche}%"),
                Reservation.categorie.like(f"%{recherche}%")
            )
        ).order_by(Reservation.date_reservation.desc()).all()
    else:
        clients = Reservation.query.order_by(Reservation.date_reservation.desc()).all()

    return render_template("Admin_Clients.html", clients=clients, recherche=recherche)


@app.route("/admin/client/<int:id>/valider", methods=["POST"])
@login_required
def valider_reservation(id):
    reservation = Reservation.query.get_or_404(id)
    reservation.statut = "validee"
    db.session.commit()
    flash(f"Reservation #{id} validee.", "success")
    return redirect(url_for("admin_clients"))


@app.route("/admin/client/<int:id>/annuler", methods=["POST"])
@login_required
def annuler_reservation(id):
    reservation = Reservation.query.get_or_404(id)
    reservation.statut = "annulee"
    db.session.commit()
    flash(f"Reservation #{id} annulee.", "success")
    return redirect(url_for("admin_clients"))


@app.route("/admin/client/<int:id>/supprimer", methods=["POST"])
@login_required
def supprimer_reservation(id):
    reservation = Reservation.query.get_or_404(id)
    db.session.delete(reservation)
    db.session.commit()
    flash(f"Reservation #{id} supprimee.", "success")
    return redirect(url_for("admin_clients"))


# ============================================================
# GESTION DES MESSAGES
# ============================================================
@app.route("/admin/messages")
@login_required
def admin_messages():
    messages = ContactMessage.query.order_by(ContactMessage.date_envoi.desc()).all()
    return render_template("Admin_Messages.html", messages=messages)


@app.route("/admin/message/<int:id>/lu", methods=["POST"])
@login_required
def marquer_message_lu(id):
    msg = ContactMessage.query.get_or_404(id)
    msg.lu = True
    db.session.commit()
    flash(f"Message #{id} marque comme lu.", "success")
    return redirect(url_for("admin_messages"))


@app.route("/admin/message/<int:id>/supprimer", methods=["POST"])
@login_required
def supprimer_message(id):
    msg = ContactMessage.query.get_or_404(id)
    db.session.delete(msg)
    db.session.commit()
    flash(f"Message #{id} supprime.", "success")
    return redirect(url_for("admin_messages"))


# ============================================================
# API NOTIFICATIONS TEMPS REEL
# ============================================================
@app.route("/admin/api/notifications")
@login_required
def api_notifications():
    nb_messages_non_lus = ContactMessage.query.filter_by(lu=False).count()
    nb_reservations_attente = Reservation.query.filter_by(statut="en_attente").count()
    total_vendus = total_tickets_vendus()
    revenu = db.session.query(db.func.sum(Reservation.total_fcfa)).scalar() or 0

    derniers_messages = (
        ContactMessage.query
        .filter_by(lu=False)
        .order_by(ContactMessage.date_envoi.desc())
        .limit(5)
        .all()
    )

    dernieres_reservations = (
        Reservation.query
        .order_by(Reservation.date_reservation.desc())
        .limit(5)
        .all()
    )

    return jsonify({
        "nb_messages_non_lus": nb_messages_non_lus,
        "nb_reservations_attente": nb_reservations_attente,
        "total_vendus": total_vendus,
        "revenu": revenu,
        "derniers_messages": [
            {
                "id": m.id,
                "nom": m.nom,
                "email": m.email,
                "message": m.message[:80] + "..." if len(m.message) > 80 else m.message,
                "date": m.date_envoi.strftime("%Y-%m-%d %H:%M")
            } for m in derniers_messages
        ],
        "dernieres_reservations": [
            {
                "id": r.id,
                "nom": r.nom,
                "email": r.email,
                "categorie": r.categorie,
                "quantite": r.quantite,
                "total": r.total_fcfa,
                "statut": r.statut,
                "date": r.date_reservation.strftime("%Y-%m-%d %H:%M")
            } for r in dernieres_reservations
        ]
    })


# ============================================================
# API GRAPHIQUES TEMPS REEL
# ============================================================
@app.route("/admin/api/graphiques")
@login_required
def api_graphiques():
    evolution = (
        db.session.query(
            db.func.date(Reservation.date_reservation),
            db.func.sum(Reservation.quantite),
            db.func.sum(Reservation.total_fcfa)
        )
        .group_by(db.func.date(Reservation.date_reservation))
        .order_by(db.func.date(Reservation.date_reservation))
        .all()
    )

    dates = [str(e[0]) for e in evolution]
    quantites = [int(e[1]) for e in evolution]
    revenus = [int(e[2]) for e in evolution]

    categories = ["Abonne", "Occasionnel", "VIP", "Groupe"]
    ventes_par_categorie = [
        tickets_vendus_par_categorie(cat) for cat in categories
    ]

    revenus_par_categorie = []
    for cat in categories:
        rev = (
            db.session.query(db.func.sum(Reservation.total_fcfa))
            .filter_by(categorie=cat)
            .scalar()
            or 0
        )
        revenus_par_categorie.append(int(rev))

    maintenant = datetime.utcnow()
    debut = maintenant - timedelta(hours=24)

    ventes_heure = (
        db.session.query(
            db.func.hour(Reservation.date_reservation),
            db.func.sum(Reservation.quantite)
        )
        .filter(Reservation.date_reservation >= debut)
        .group_by(db.func.hour(Reservation.date_reservation))
        .all()
    )

    heures = [f"{h[0]}h" for h in ventes_heure]
    quantites_heure = [int(h[1]) for h in ventes_heure]

    statuts = {
        "en_attente": Reservation.query.filter_by(statut="en_attente").count(),
        "validee": Reservation.query.filter_by(statut="validee").count(),
        "annulee": Reservation.query.filter_by(statut="annulee").count()
    }

    return jsonify({
        "evolution": {
            "dates": dates,
            "quantites": quantites,
            "revenus": revenus
        },
        "categories": {
            "labels": categories,
            "ventes": ventes_par_categorie,
            "revenus": revenus_par_categorie
        },
        "heures": {
            "labels": heures,
            "quantites": quantites_heure
        },
        "statuts": statuts
    })


# ============================================================
# EXPORT CSV CLIENTS
# ============================================================
@app.route("/admin/export/clients/csv")
@login_required
def export_clients_csv():
    clients = Reservation.query.order_by(Reservation.date_reservation.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')

    writer.writerow([
        "ID", "Nom", "Email", "Categorie", "Quantite",
        "Prix unitaire", "Total FCFA", "Statut", "Date"
    ])

    for c in clients:
        writer.writerow([
            c.id, c.nom, c.email, c.categorie, c.quantite,
            c.prix_unitaire, c.total_fcfa, c.statut,
            c.date_reservation.strftime("%Y-%m-%d %H:%M")
        ])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment;filename=clients_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.csv"
        }
    )


# ============================================================
# EXPORT CSV MESSAGES
# ============================================================
@app.route("/admin/export/messages/csv")
@login_required
def export_messages_csv():
    messages = ContactMessage.query.order_by(ContactMessage.date_envoi.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')

    writer.writerow(["ID", "Nom", "Email", "Telephone", "Message", "Lu", "Date"])

    for m in messages:
        writer.writerow([
            m.id, m.nom, m.email, m.numero or "",
            m.message, "Oui" if m.lu else "Non",
            m.date_envoi.strftime("%Y-%m-%d %H:%M")
        ])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment;filename=messages_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.csv"
        }
    )


# ============================================================
# EXPORT PDF CLIENTS
# ============================================================
@app.route("/admin/export/clients/pdf")
@login_required
def export_clients_pdf():
    clients = Reservation.query.order_by(Reservation.date_reservation.desc()).all()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=1*cm,
        leftMargin=1*cm,
        topMargin=1*cm,
        bottomMargin=1*cm
    )

    styles = getSampleStyleSheet()
    style_titre = ParagraphStyle(
        'titre',
        parent=styles['Heading1'],
        textColor=colors.HexColor('#10B981'),
        alignment=1,
        fontSize=16
    )

    elements = []
    elements.append(Paragraph("Stade Olympique de Mandjafa N'Djamena", style_titre))
    elements.append(Paragraph("Liste des Reservations", style_titre))
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph(
        f"Genere le : {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
        styles['Normal']
    ))
    elements.append(Spacer(1, 0.5*cm))

    data = [["ID", "Nom", "Email", "Categorie", "Qte", "Total FCFA", "Statut", "Date"]]

    for c in clients:
        data.append([
            str(c.id), c.nom[:20], c.email[:25], c.categorie,
            str(c.quantite), str(c.total_fcfa), c.statut,
            c.date_reservation.strftime("%Y-%m-%d %H:%M")
        ])

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#10B981')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')]),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))

    elements.append(table)
    elements.append(Spacer(1, 1*cm))

    total_reservations = len(clients)
    total_revenus = sum(c.total_fcfa for c in clients)
    elements.append(Paragraph(
        f"<b>Total des reservations :</b> {total_reservations}",
        styles['Normal']
    ))
    elements.append(Paragraph(
        f"<b>Revenu total :</b> {total_revenus} FCFA",
        styles['Normal']
    ))

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"clients_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.pdf",
        mimetype="application/pdf"
    )


# ============================================================
# EXPORT PDF MESSAGES
# ============================================================
@app.route("/admin/export/messages/pdf")
@login_required
def export_messages_pdf():
    messages = ContactMessage.query.order_by(ContactMessage.date_envoi.desc()).all()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)

    styles = getSampleStyleSheet()
    style_titre = ParagraphStyle(
        'titre',
        parent=styles['Heading1'],
        textColor=colors.HexColor('#10B981'),
        alignment=1,
        fontSize=16
    )

    elements = []
    elements.append(Paragraph("Stade Olympique de Mandjafa N'Djamena", style_titre))
    elements.append(Paragraph("Liste des Messages", style_titre))
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph(
        f"Genere le : {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
        styles['Normal']
    ))
    elements.append(Spacer(1, 0.5*cm))

    for m in messages:
        statut = "Lu" if m.lu else "NON LU"
        elements.append(Paragraph(
            f"<b>De :</b> {m.nom} ({m.email}) - <b>Statut :</b> {statut}",
            styles['Normal']
        ))
        if m.numero:
            elements.append(Paragraph(f"<b>Telephone :</b> {m.numero}", styles['Normal']))
        elements.append(Paragraph(
            f"<b>Date :</b> {m.date_envoi.strftime('%Y-%m-%d %H:%M')}",
            styles['Normal']
        ))
        elements.append(Paragraph(f"<b>Message :</b> {m.message}", styles['Normal']))
        elements.append(Spacer(1, 0.5*cm))

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"messages_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.pdf",
        mimetype="application/pdf"
    )


# ============================================================
# ENTRAINEMENT DES MODELES
# ============================================================
@app.route("/entrainer-modeles")
@login_required
def entrainer_modeles_route():
    try:
        precision_match = entrainer_modele()
        score_prix = entrainer_modele_prix()

        if precision_match is None:
            flash("Modele de match non entraine. Verifiez data/results.csv.", "error")
        else:
            flash(
                f"Modeles entraines. Precision matchs : {precision_match:.2%}. Score prix : {score_prix:.2%}.",
                "success"
            )

    except Exception as e:
        flash(f"Erreur pendant l'entrainement : {str(e)}", "error")

    return redirect(url_for("admin_dashboard"))


# ============================================================
# INTEGRATION DU MODULE QR
# ============================================================
from qr_module import register_qr_routes

auto_generate_qr = register_qr_routes(app, db, Reservation)


# ============================================================
# LANCEMENT
# ============================================================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        print(" Base de donnees MySQL (WampServer) initialisee avec succes")
        print(f" Connexion: {DATABASE_URL}")

    app.run(debug=True, host='0.0.0.0', port=5000)