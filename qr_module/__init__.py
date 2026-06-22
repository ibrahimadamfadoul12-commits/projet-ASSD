# qr_module/__init__.py
from .qr_generator import generate_qr_image, get_qr_image_path, generate_unique_qr_code
from .qr_scanner import validate_qr_ticket, check_qr_status
from .pdf_generator import generate_ticket_pdf, get_pdf_path
from .qr_routes import register_qr_routes

# auto_generate_qr est retourne par register_qr_routes

__all__ = [
    'generate_qr_image',
    'get_qr_image_path',
    'generate_unique_qr_code',
    'validate_qr_ticket',
    'check_qr_status',
    'generate_ticket_pdf',
    'get_pdf_path',
    'register_qr_routes'
]