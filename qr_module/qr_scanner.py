# qr_module/qr_scanner.py
from datetime import datetime


def validate_qr_ticket(qr_code, db, Reservation):
    try:
        if not qr_code:
            return {
                'success': False,
                'message': 'Code QR manquant'
            }

        reservation = Reservation.query.filter_by(qr_code=qr_code).first()

        if not reservation:
            return {
                'success': False,
                'message': 'Ticket invalide - Code non reconnu'
            }

        if reservation.is_used:
            return {
                'success': False,
                'message': 'Ticket deja utilise',
                'used_at': reservation.used_at.strftime('%Y-%m-%d %H:%M:%S') if reservation.used_at else None
            }

        reservation.is_used = True
        reservation.used_at = datetime.utcnow()
        db.session.commit()

        return {
            'success': True,
            'message': 'Ticket valide',
            'ticket': {
                'id': reservation.id,
                'nom': reservation.nom,
                'email': reservation.email,
                'type': reservation.type_ticket,
                'quantite': reservation.quantite,
                'total': reservation.total_fcfa,
                'date': reservation.date_reservation.strftime('%Y-%m-%d %H:%M:%S')
            }
        }

    except Exception as e:
        db.session.rollback()
        return {
            'success': False,
            'message': f'Erreur lors de la validation: {str(e)}'
        }


def check_qr_status(qr_code, Reservation):
    try:
        if not qr_code:
            return {
                'valid': False,
                'message': 'Code QR manquant'
            }

        reservation = Reservation.query.filter_by(qr_code=qr_code).first()

        if not reservation:
            return {
                'valid': False,
                'message': 'Ticket invalide'
            }

        return {
            'valid': True,
            'is_used': reservation.is_used,
            'nom': reservation.nom,
            'type': reservation.type_ticket,
            'quantite': reservation.quantite,
            'total': reservation.total_fcfa,
            'date': reservation.date_reservation.strftime('%Y-%m-%d %H:%M:%S')
        }

    except Exception as e:
        return {
            'valid': False,
            'message': f'Erreur: {str(e)}'
        }