import json
import re
import unicodedata
from pathlib import Path


def load_familias():
    config_path = Path(__file__).with_name('familias.json')
    with config_path.open(encoding='utf-8') as config_file:
        familias = json.load(config_file)

    if not isinstance(familias, list):
        raise ValueError(f'{config_path} must contain a JSON list of families')

    family_ids = set()
    for family_index, familia in enumerate(familias, start=1):
        if not isinstance(familia, dict):
            raise ValueError(f'Family {family_index} in {config_path} must be a JSON object')
        if not all(key in familia for key in ('id', 'nome', 'membros')):
            raise ValueError(f'Family {family_index} in {config_path} needs id, nome and membros')
        if not isinstance(familia['id'], str) or not re.fullmatch(r'[A-Za-z0-9-]{1,25}', familia['id']):
            raise ValueError(f'Family {family_index} in {config_path} has an invalid id')
        if familia['id'] in family_ids:
            raise ValueError(f'Family id {familia["id"]!r} is duplicated in {config_path}')
        if not isinstance(familia['nome'], str) or not familia['nome'].strip():
            raise ValueError(f'Family {familia["id"]!r} in {config_path} needs a name')
        if not isinstance(familia['membros'], list):
            raise ValueError(f'Family {familia["id"]!r} in {config_path} needs a members list')

        member_ids = set()
        for member_index, membro in enumerate(familia['membros'], start=1):
            if not isinstance(membro, dict) or not all(key in membro for key in ('id', 'nome')):
                raise ValueError(
                    f'Member {member_index} in family {familia["id"]!r} needs id and nome'
                )
            member_id = membro['id']
            if not isinstance(member_id, str) or not re.fullmatch(r'[A-Za-z0-9-]{1,25}', member_id):
                raise ValueError(
                    f'Member {member_index} in family {familia["id"]!r} has an invalid id'
                )
            if member_id in member_ids:
                raise ValueError(
                    f'Member id {member_id!r} is duplicated in family {familia["id"]!r}'
                )
            if not isinstance(membro['nome'], str) or not membro['nome'].strip():
                raise ValueError(
                    f'Member {member_index} in family {familia["id"]!r} needs a name'
                )
            member_ids.add(member_id)

        family_ids.add(familia['id'])

    return familias


def normalizar_nome(nome):
    normalized = unicodedata.normalize('NFD', nome)
    without_accents = ''.join(
        character for character in normalized
        if unicodedata.category(character) != 'Mn'
    )
    return ' '.join(without_accents.casefold().split())
