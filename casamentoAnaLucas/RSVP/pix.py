import base64
from decimal import Decimal, InvalidOperation
from io import BytesIO
import re
import unicodedata

import qrcode
from qrcode.constants import ERROR_CORRECT_M


def parse_amount(value):
    try:
        amount = Decimal(str(value).replace(',', '.'))
    except (InvalidOperation, ValueError):
        return None

    if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
        return None
    if amount > Decimal('999999999.99'):
        return None
    return amount.quantize(Decimal('0.01'))


def _tlv(tag, value):
    length = len(value.encode('utf-8'))
    if length > 99:
        raise ValueError(f'Pix field {tag} exceeds the 99-byte limit')
    return f'{tag}{length:02d}{value}'


def _merchant_text(value, max_length, field_name):
    normalized = unicodedata.normalize('NFKD', value)
    normalized = normalized.encode('ascii', 'ignore').decode('ascii').upper()
    normalized = re.sub(r"[^A-Z0-9 .,'&/-]", '', normalized)
    normalized = ' '.join(normalized.split())
    if not normalized:
        raise ValueError(f'{field_name} must contain a supported character')
    if len(normalized) > max_length:
        raise ValueError(f'{field_name} must be at most {max_length} characters')
    return normalized


def crc16_ccitt(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_pix_payload(pix_key, merchant_name, merchant_city, amount, transaction_id):
    if not pix_key:
        raise ValueError('A Pix key is required')
    if len(pix_key.encode('utf-8')) > 77:
        raise ValueError('The Pix key must be at most 77 bytes')
    amount = parse_amount(amount)
    if amount is None:
        raise ValueError('The Pix amount must be positive with at most two decimal places')
    if not transaction_id or len(transaction_id) > 25:
        raise ValueError('The transaction ID must contain between 1 and 25 characters')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', transaction_id):
        raise ValueError('The transaction ID contains unsupported characters')

    merchant_name = _merchant_text(merchant_name, 25, 'Merchant name')
    merchant_city = _merchant_text(merchant_city, 15, 'Merchant city')

    merchant_account = _tlv('00', 'br.gov.bcb.pix') + _tlv('01', pix_key)
    additional_data = _tlv('05', transaction_id)
    payload = (
        '000201'
        '010211'
        + _tlv('26', merchant_account)
        + '52040000'
        + '5303986'
        + _tlv('54', f'{amount:.2f}')
        + '5802BR'
        + _tlv('59', merchant_name)
        + _tlv('60', merchant_city)
        + _tlv('62', additional_data)
        + '6304'
    )
    checksum = crc16_ccitt(payload.encode('utf-8'))
    return f'{payload}{checksum:04X}'


def make_qr_data_uri(payload):
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, box_size=8, border=4)
    qr.add_data(payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color='black', back_color='white')
    output = BytesIO()
    image.save(output, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
