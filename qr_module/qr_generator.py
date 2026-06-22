import os
import secrets
import string
import qrcode
from flask import current_app


def generate_unique_qr_code():
    """
    Génère un code unique de 20 caractères.
    """
    alphabet = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(20))


def generate_qr_image(qr_code, nom, type_ticket, quantite, total_fcfa):
    """
    Génère l'image du QR Code.
    Le QR contient uniquement le code unique.
    """

    try:
        qr_dir = os.path.join(
            current_app.root_path,
            "static",
            "qr_codes"
        )

        os.makedirs(qr_dir, exist_ok=True)

        filename = f"{qr_code}.png"
        filepath = os.path.join(qr_dir, filename)

        # IMPORTANT :
        # Le QR contient uniquement le code unique
        qr_data = qr_code

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=12,
            border=4
        )

        qr.add_data(qr_data)
        qr.make(fit=True)

        img = qr.make_image(
            fill_color="black",
            back_color="white"
        )

        img.save(filepath)

        return f"/static/qr_codes/{filename}"

    except Exception as e:
        print(f"[ERREUR QR] {e}")
        return None


def get_qr_image_path(qr_code):

    filename = f"{qr_code}.png"

    filepath = os.path.join(
        current_app.root_path,
        "static",
        "qr_codes",
        filename
    )

    if os.path.exists(filepath):
        return f"/static/qr_codes/{filename}"

    return None