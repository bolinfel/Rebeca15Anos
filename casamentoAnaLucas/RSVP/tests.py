from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import FamiliaResposta, PixConfiguracao
from .family_config import normalizar_nome
from .gift_config import load_presentes
from .pix import build_pix_payload, crc16_ccitt, parse_amount


class ListaPresentesPageTests(TestCase):
    def test_lista_presentes_renders_its_page_content(self):
        response = self.client.get(reverse('lista_presentes'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'RSVP/lista_presentes.html')
        self.assertContains(response, 'Lista de Presentes')
        presentes = load_presentes()
        self.assertEqual(len(response.context['presentes']), len(presentes))
        for presente in presentes:
            self.assertContains(response, presente['titulo'])
        if presentes:
            self.assertContains(response, 'col-lg-4')
        if any(parse_amount(presente['valor']) for presente in presentes):
            self.assertContains(response, 'Gerar Pix')
        if any(not parse_amount(presente['valor']) for presente in presentes):
            self.assertContains(response, 'Configure o valor')
        self.assertNotContains(response, 'Alguns momentos merecem ser celebrados')

    def test_homepage_renders_the_wedding_content(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ana &amp; Lucas')
        self.assertContains(response, reverse('confirmacao_presenca'))
        self.assertContains(response, f'href="{reverse("cardapio")}"')
        self.assertContains(response, f'href="{reverse("lista_presentes")}"')
        self.assertContains(response, 'Ver lista de presentes')
        self.assertContains(
            response,
            'https://casamentoanalucas.com.br/static/images/whatsapp-preview-1200x630.jpg',
        )
        self.assertContains(response, 'property="og:image:width" content="1200"')
        self.assertContains(response, 'property="og:image:height" content="630"')

    def test_cardapio_page_displays_the_menu_image(self):
        response = self.client.get(reverse('cardapio'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'RSVP/cardapio.html')
        self.assertContains(response, 'images/cardapio.jpeg')
        self.assertContains(response, 'alt="Cardápio do casamento"')


class ConfirmacaoPresencaTests(TestCase):
    def test_name_normalization_ignores_accents(self):
        self.assertEqual(normalizar_nome('João da Silva'), normalizar_nome('joao da silva'))

    def test_search_finds_family_without_case_sensitivity(self):
        response = self.client.get(reverse('confirmacao_presenca'), {'q': 'NOME DO CONVIDADO 1'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['familia']['id'], 'familia-exemplo-1')
        self.assertContains(response, 'Nome do convidado 1')
        self.assertContains(response, 'Nome do convidado 2')

    @patch('RSVP.views.load_familias')
    def test_duplicate_name_offers_matching_families(self, load_familias):
        load_familias.return_value = [
            {
                'id': 'familia-a',
                'nome': 'Família A',
                'membros': [{'id': 'membro-a', 'nome': 'Alex Silva'}],
            },
            {
                'id': 'familia-b',
                'nome': 'Família B',
                'membros': [{'id': 'membro-b', 'nome': 'Alex Souza'}],
            },
        ]

        response = self.client.get(reverse('confirmacao_presenca'), {'q': 'Alex'})

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('familia', response.context)
        self.assertEqual(len(response.context['resultados']), 2)

    def test_family_page_lists_every_member(self):
        response = self.client.get(
            reverse('confirmacao_presenca'),
            {'familia': 'familia-exemplo-1'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Nome do convidado 1')
        self.assertContains(response, 'Nome do convidado 2')

    def test_family_response_saves_only_selected_members(self):
        response = self.client.post(reverse('confirmacao_presenca'), {
            'familia_id': 'familia-exemplo-1',
            'membros': ['convidado-exemplo-2'],
        })

        self.assertRedirects(
            response,
            f"{reverse('confirmacao_presenca')}?familia=familia-exemplo-1",
        )
        answer = FamiliaResposta.objects.get(familia_id='familia-exemplo-1')
        self.assertEqual(answer.membros_presentes, ['convidado-exemplo-2'])

    def test_family_cannot_submit_member_from_another_family(self):
        response = self.client.post(reverse('confirmacao_presenca'), {
            'familia_id': 'familia-exemplo-1',
            'membros': ['convidado-exemplo-3'],
        })

        self.assertEqual(response.status_code, 400)
        self.assertFalse(FamiliaResposta.objects.exists())

    def test_family_can_confirm_that_nobody_will_attend(self):
        self.client.post(reverse('confirmacao_presenca'), {
            'familia_id': 'familia-exemplo-1',
        })

        answer = FamiliaResposta.objects.get(familia_id='familia-exemplo-1')
        self.assertEqual(answer.membros_presentes, [])

    def test_dashboard_summarizes_family_responses_for_staff(self):
        FamiliaResposta.objects.create(
            familia_id='familia-exemplo-1',
            membros_presentes=['convidado-exemplo-2'],
        )
        user = get_user_model().objects.create_user(
            username='organizer',
            password='test-password',
            is_staff=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Nome do convidado 2')
        self.assertEqual(response.context['total_geral'], 1)

    @patch('RSVP.views.load_familias')
    def test_developer_page_shows_confirmed_attendees_and_allows_staff_csv_download(
        self,
        load_familias,
    ):
        load_familias.return_value = [{
            'id': 'familia-exemplo-1',
            'nome': 'Família Exemplo',
            'membros': [
                {'id': 'convidado-exemplo-1', 'nome': 'Nome do convidado 1'},
                {'id': 'convidado-exemplo-2', 'nome': 'Nome do convidado 2'},
            ],
        }]
        FamiliaResposta.objects.create(
            familia_id='familia-exemplo-1',
            membros_presentes=['convidado-exemplo-2'],
        )
        user = get_user_model().objects.create_user(
            username='organizer',
            password='test-password',
            is_staff=True,
        )
        self.client.force_login(user)

        page = self.client.get(reverse('desenvolvedor'))

        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Nome do convidado 2')
        self.assertNotContains(page, 'Nome do convidado 1')

        export = self.client.get(reverse('exportar_confirmados_csv'))

        self.assertEqual(export.status_code, 200)
        self.assertEqual(export['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn(
            'attachment; filename="convidados_confirmados.csv"',
            export['Content-Disposition'],
        )
        self.assertIn('Nome do convidado 2', export.content.decode('utf-8-sig'))
        self.assertNotIn('Nome do convidado 1', export.content.decode('utf-8-sig'))

    def test_developer_page_requires_staff(self):
        response = self.client.get(reverse('desenvolvedor'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)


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
