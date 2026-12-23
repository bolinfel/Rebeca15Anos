import json
import re
from pathlib import Path


def load_presentes():
    config_path = Path(__file__).with_name('presentes.json')
    with config_path.open(encoding='utf-8') as config_file:
        presentes = json.load(config_file)

    if not isinstance(presentes, list):
        raise ValueError(f'{config_path} must contain a JSON list of gifts')

    required_fields = {'id', 'titulo', 'imagem', 'valor'}
    known_ids = set()
    for index, presente in enumerate(presentes, start=1):
        if not isinstance(presente, dict):
            raise ValueError(f'Gift {index} in {config_path} must be a JSON object')
        missing_fields = required_fields - presente.keys()
        if missing_fields:
            missing = ', '.join(sorted(missing_fields))
            raise ValueError(f'Gift {index} in {config_path} is missing: {missing}')
        if not all(isinstance(presente[field], str) for field in required_fields):
            raise ValueError(f'Gift {index} in {config_path} must use text values')

        gift_id = presente['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,25}', gift_id):
            raise ValueError(f'Gift {index} in {config_path} has an invalid id')
        if gift_id in known_ids:
            raise ValueError(f'Gift id {gift_id!r} is duplicated in {config_path}')
        known_ids.add(gift_id)

    return presentes
