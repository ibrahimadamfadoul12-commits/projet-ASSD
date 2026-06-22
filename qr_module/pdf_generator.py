# qr_module/pdf_generator.py
import os
from datetime import datetime
from flask import current_app
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_ticket_pdf(qr_code, reservation, qr_path):
    try:
        pdf_dir = os.path.join(current_app.root_path, 'static', 'pdf_tickets')
        os.makedirs(pdf_dir, exist_ok=True)

        filename = f"{qr_code}.pdf"
        filepath = os.path.join(pdf_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=1.5*cm,
            leftMargin=1.5*cm,
            topMargin=1.5*cm,
            bottomMargin=1.5*cm
        )

        styles = getSampleStyleSheet()

        style_titre = ParagraphStyle(
            'titre',
            parent=styles['Heading1'],
            textColor=colors.HexColor('#1a73e8'),
            alignment=TA_CENTER,
            fontSize=18,
            spaceAfter=10
        )

        style_sous_titre = ParagraphStyle(
            'sous_titre',
            parent=styles['Heading2'],
            textColor=colors.HexColor('#0d47a1'),
            alignment=TA_CENTER,
            fontSize=14,
            spaceAfter=15
        )

        elements = []

        elements.append(Paragraph("STADE OLYMPIQUE DE MANDJAFA", style_titre))
        elements.append(Paragraph("N'Djamena - Tchad", style_sous_titre))
        elements.append(Paragraph("Billet d'entree", style_sous_titre))
        elements.append(Spacer(1, 0.5*cm))

        elements.append(Paragraph("-" * 60, styles['Normal']))
        elements.append(Spacer(1, 0.5*cm))

        data = [
            ["Client:", reservation.nom],
            ["Email:", reservation.email],
            ["Categorie:", reservation.type_ticket.upper()],
            ["Quantite:", str(reservation.quantite)],
            ["Prix unitaire:", f"{reservation.prix_unitaire} FCFA"],
            ["Total:", f"{reservation.total_fcfa} FCFA"],
            ["Statut:", "Valide" if not reservation.is_used else "Deja utilise"],
            ["Date:", reservation.date_reservation.strftime('%d/%m/%Y %H:%M')]
        ]

        table = Table(data, colWidths=[4*cm, 8*cm])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))

        elements.append(table)
        elements.append(Spacer(1, 0.5*cm))

        if qr_path:
            try:
                qr_full_path = os.path.join(current_app.root_path, qr_path.lstrip('/'))
                if os.path.exists(qr_full_path):
                    img = Image(qr_full_path, width=4*cm, height=4*cm)
                    img.hAlign = 'CENTER'
                    elements.append(img)
                else:
                    elements.append(Paragraph("QR Code non disponible", styles['Normal']))
            except Exception:
                elements.append(Paragraph("QR Code non disponible", styles['Normal']))
        else:
            elements.append(Paragraph("QR Code non disponible", styles['Normal']))

        elements.append(Spacer(1, 0.3*cm))
        elements.append(Paragraph(f"Code: {qr_code}", styles['Normal']))
        elements.append(Spacer(1, 0.5*cm))

        elements.append(Paragraph("-" * 60, styles['Normal']))
        elements.append(Spacer(1, 0.3*cm))

        elements.append(Paragraph(
            "Ce billet est nominatif et non transfereable. Presentez-le a l'entree du stade.",
            styles['Normal']
        ))
        elements.append(Paragraph(
            f"Genere le: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
            styles['Normal']
        ))

        doc.build(elements)

        return f"/static/pdf_tickets/{filename}"

    except Exception as e:
        print(f"[PDF Generator] Erreur: {e}")
        return None


def get_pdf_path(qr_code):
    filepath = os.path.join(current_app.root_path, 'static', 'pdf_tickets', f"{qr_code}.pdf")
    if os.path.exists(filepath):
        return f"/static/pdf_tickets/{qr_code}.pdf"
    return None