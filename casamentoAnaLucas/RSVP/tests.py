from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import PixConfiguracao
from .pix import build_pix_payload, crc16_ccitt


class ListaPresentesPageTests(TestCase):
    def test_lista_presentes_renders_its_page_content(self):
        response = self.client.get(reverse('lista_presentes'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'RSVP/lista_presentes.html')
        self.assertContains(response, 'Lista de Presentes')
        self.assertContains(response, 'Exemplo de presente 1')
        self.assertContains(response, 'A definir')
        self.assertContains(response, 'col-lg-4')
        self.assertContains(response, 'Configure o valor')
        self.assertNotContains(response, 'Alguns momentos merecem ser celebrados')

    def test_homepage_renders_the_wedding_content(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ana &amp; Lucas')


class PixTests(TestCase):
    def test_pix_payload_includes_amount_and_valid_crc(self):
        payload = build_pix_payload(
            'ana@example.com',
            'Ana e Lucas',
            'Curitiba',
            Decimal('25.50'),
            'presente-1',
        )

        self.assertIn('540525.50', payload)
        self.assertEqual(payload[-8:-4], '6304')
        self.assertEqual(payload[-4:], f'{crc16_ccitt(payload[:-4].encode()):04X}')
        self.assertEqual(crc16_ccitt(b'123456789'), 0x29B1)

    @patch('RSVP.views.load_presentes')
    def test_pix_page_renders_qr_for_configured_amount(self, load_presentes):
        load_presentes.return_value = [{
            'id': 'presente-1',
            'titulo': 'Presente de teste',
            'imagem': '/static/images/presente-placeholder.svg',
            'valor': '25.50',
        }]
        PixConfiguracao.objects.create(
            pk=1,
            chave_pix='ana@example.com',
            nome_beneficiario='Ana e Lucas',
            cidade='Curitiba',
        )

        response = self.client.get(reverse('pix_presente', kwargs={'presente_id': 'presente-1'}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'R$ 25,50')
        self.assertContains(response, '540525.50')
        self.assertTrue(response.context['qr_code'].startswith('data:image/png;base64,'))

    def test_pix_configuration_page_requires_staff(self):
        response = self.client.get(reverse('configurar_pix'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    def test_staff_can_save_pix_configuration(self):
        user = get_user_model().objects.create_user(
            username='organizer',
            password='test-password',
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.post(reverse('configurar_pix'), {
            'chave_pix': 'ana@example.com',
            'nome_beneficiario': 'Ana e Lucas',
            'cidade': 'Curitiba',
        })

        self.assertRedirects(response, reverse('configurar_pix'))
        self.assertEqual(PixConfiguracao.objects.get(pk=1).chave_pix, 'ana@example.com')
