# qr_module/qr_routes.py
import os
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, send_file, current_app
from functools import wraps

# Création du Blueprint
qr_bp = Blueprint('qr', __name__, url_prefix='/qr')


def login_required(f):
    """Decorateur pour proteger les routes admin"""
    from flask import session, flash, redirect, url_for
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("admin_logged"):
            flash("Veuillez vous connecter pour acceder a cette page.", "error")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================
# FONCTION D'ENREGISTREMENT
# ============================================================
def register_qr_routes(app, db, Reservation):
    """Enregistre toutes les routes QR sur l'application"""
    
    # Importer les fonctions du module
    from .qr_generator import generate_qr_image, get_qr_image_path, generate_unique_qr_code
    from .qr_scanner import validate_qr_ticket, check_qr_status
    from .pdf_generator import generate_ticket_pdf, get_pdf_path

    # ============================================================
    # FONCTION UTILITAIRE
    # ============================================================
    def auto_generate_qr(reservation):
        """Genere automatiquement un QR code apres reservation"""
        if not reservation.qr_code:
            reservation.qr_code = generate_unique_qr_code()
            db.session.commit()

        return generate_qr_image(
            reservation.qr_code,
            reservation.nom,
            reservation.type_ticket,
            reservation.quantite,
            reservation.total_fcfa
        )

    # ============================================================
    # ROUTES DU BLUEPRINT
    # ============================================================
    
    @qr_bp.route('/generate/<int:reservation_id>')
    @login_required
    def generate_qr(reservation_id):
        try:
            reservation = Reservation.query.get(reservation_id)
            if not reservation:
                flash('Reservation introuvable', 'error')
                return redirect(url_for('admin_clients'))

            if not reservation.qr_code:
                reservation.qr_code = generate_unique_qr_code()
                db.session.commit()

            qr_path = generate_qr_image(
                reservation.qr_code,
                reservation.nom,
                reservation.type_ticket,
                reservation.quantite,
                reservation.total_fcfa
            )

            flash(f'QR code genere pour {reservation.nom}', 'success')
            return redirect(url_for('qr.view_ticket', qr_code=reservation.qr_code))

        except Exception as e:
            flash(f'Erreur: {str(e)}', 'error')
            return redirect(url_for('admin_clients'))

    @qr_bp.route('/ticket/<qr_code>')
    def view_ticket(qr_code):
        reservation = Reservation.query.filter_by(qr_code=qr_code).first()
        if not reservation:
            flash('Ticket introuvable', 'error')
            return redirect(url_for('accueil'))

        qr_path = get_qr_image_path(qr_code)

        if not qr_path:
            qr_path = generate_qr_image(
                reservation.qr_code,
                reservation.nom,
                reservation.type_ticket,
                reservation.quantite,
                reservation.total_fcfa
            )

        return render_template('qr/ticket_qr.html',
                             reservation=reservation,
                             qr_path=qr_path)

    @qr_bp.route('/ticket/<qr_code>/pdf')
    def download_pdf(qr_code):
        reservation = Reservation.query.filter_by(qr_code=qr_code).first()
        if not reservation:
            flash('Ticket introuvable', 'error')
            return redirect(url_for('accueil'))

        qr_path = get_qr_image_path(qr_code)
        pdf_path = get_pdf_path(qr_code)

        if not pdf_path:
            pdf_path = generate_ticket_pdf(qr_code, reservation, qr_path)

        if pdf_path:
            full_path = os.path.join(current_app.root_path, pdf_path.lstrip('/'))
            if os.path.exists(full_path):
                return send_file(
                    full_path,
                    as_attachment=True,
                    download_name=f"Billet_{qr_code}.pdf"
                )

        flash('Erreur lors de la generation du PDF', 'error')
        return redirect(url_for('qr.view_ticket', qr_code=qr_code))

    @qr_bp.route('/admin/scan')
    @login_required
    def admin_scan():
        return render_template('qr/scan_qr.html')

    @qr_bp.route('/admin')
    @login_required
    def admin_qr():
        # ============================================================
        # CORRECTION ICI : Réservation -> Reservation
        # ============================================================
        reservations = Reservation.query.order_by(Reservation.date_reservation.desc()).all()
        return render_template('qr/admin_qr.html', reservations=reservations)

    @qr_bp.route('/api/validate', methods=['POST'])
    def api_validate():
        data = request.get_json()
        qr_code = data.get('qr_code', '')
        result = validate_qr_ticket(qr_code, db, Reservation)
        return jsonify(result)

    @qr_bp.route('/api/check/<qr_code>')
    def api_check(qr_code):
        result = check_qr_status(qr_code, Reservation)
        return jsonify(result)

    @qr_bp.route('/api/generate/<int:reservation_id>')
    def api_generate(reservation_id):
        try:
            reservation = Reservation.query.get(reservation_id)
            if not reservation:
                return jsonify({'success': False, 'message': 'Reservation introuvable'})

            if not reservation.qr_code:
                reservation.qr_code = generate_unique_qr_code()
                db.session.commit()

            qr_path = generate_qr_image(
                reservation.qr_code,
                reservation.nom,
                reservation.type_ticket,
                reservation.quantite,
                reservation.total_fcfa
            )

            return jsonify({
                'success': True,
                'qr_code': reservation.qr_code,
                'qr_image': qr_path
            })

        except Exception as e:
            return jsonify({'success': False, 'message': str(e)})

    # Enregistrer le Blueprint
    app.register_blueprint(qr_bp)

    # Retourner la fonction utilitaire
    return auto_generate_qr