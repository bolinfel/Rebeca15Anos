import csv
from io import StringIO

from django.urls import reverse, reverse_lazy
from django.views.generic import TemplateView
from django.http import Http404, HttpResponse
from .models import Convidado, FamiliaResposta, PixConfiguracao
from .forms import PixConfiguracaoForm
from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.template.loader import get_template
from xhtml2pdf import pisa
from django.contrib import messages
from .family_config import load_familias, normalizar_nome
from .gift_config import load_presentes
from .pix import build_pix_payload, make_qr_data_uri, parse_amount

class HomeRSVPView(TemplateView):
    template_name = 'RSVP/home.html'


class CardapioView(TemplateView):
    template_name = 'RSVP/cardapio.html'


class ConfirmacaoPresencaView(TemplateView):
    template_name = 'RSVP/confirmacao.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        familias = load_familias()
        context['query'] = self.request.GET.get('q', '').strip()
        context['resultados'] = []

        familia_id = self.request.GET.get('familia')
        if familia_id:
            familia = next((item for item in familias if item['id'] == familia_id), None)
            if familia is None:
                raise Http404('Família não encontrada')

            resposta = FamiliaResposta.objects.filter(familia_id=familia_id).first()
            context['familia'] = familia
            context['resposta_salva'] = resposta is not None
            context['membros_selecionados'] = (
                set(resposta.membros_presentes) if resposta else set()
            )
        elif context['query']:
            query_normalizada = normalizar_nome(context['query'])
            if query_normalizada:
                for familia in familias:
                    encontrados = [
                        membro['nome']
                        for membro in familia['membros']
                        if query_normalizada in normalizar_nome(membro['nome'])
                    ]
                    if encontrados:
                        context['resultados'].append({
                            'id': familia['id'],
                            'nome': familia['nome'],
                            'encontrados': encontrados,
                        })

                if len(context['resultados']) == 1:
                    familia = next(
                        item for item in familias
                        if item['id'] == context['resultados'][0]['id']
                    )
                    resposta = FamiliaResposta.objects.filter(familia_id=familia['id']).first()
                    context['familia'] = familia
                    context['resposta_salva'] = resposta is not None
                    context['membros_selecionados'] = (
                        set(resposta.membros_presentes) if resposta else set()
                    )

        return context

    def post(self, request, *args, **kwargs):
        familias = load_familias()
        familia_id = request.POST.get('familia_id', '')
        familia = next((item for item in familias if item['id'] == familia_id), None)
        if familia is None:
            raise Http404('Família não encontrada')

        selecionados = set(request.POST.getlist('membros'))
        ids_validos = {membro['id'] for membro in familia['membros']}
        if selecionados - ids_validos:
            return self.render_to_response({
                'familia': familia,
                'membros_selecionados': selecionados,
                'resposta_salva': False,
                'erro': 'A seleção contém alguém que não pertence a esta família.',
            }, status=400)

        membros_presentes = [
            membro['id'] for membro in familia['membros']
            if membro['id'] in selecionados
        ]
        FamiliaResposta.objects.update_or_create(
            familia_id=familia_id,
            defaults={'membros_presentes': membros_presentes},
        )
        messages.success(request, 'Confirmação da família registrada.')
        return redirect(f"{reverse('confirmacao_presenca')}?familia={familia_id}")


class ListaPresentesView(TemplateView):
    template_name = 'RSVP/lista_presentes.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        presentes = load_presentes()
        for presente in presentes:
            amount = parse_amount(presente['valor'])
            presente['valor_formatado'] = format_brl(amount) if amount else presente['valor']
            presente['pix_url'] = (
                reverse_lazy('pix_presente', kwargs={'presente_id': presente['id']})
                if amount else None
            )
        context['presentes'] = presentes
        return context

class PixPagamentoView(TemplateView):
    template_name = 'RSVP/pix.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        presente_id = self.kwargs['presente_id']
        presente = next(
            (item for item in load_presentes() if item['id'] == presente_id),
            None,
        )
        if presente is None:
            raise Http404('Presente não encontrado')

        context['presente'] = presente
        amount = parse_amount(presente['valor'])
        if amount is None:
            context['erro'] = 'O valor deste presente ainda não foi configurado.'
            return context

        context['valor_formatado'] = format_brl(amount)
        configuracao = PixConfiguracao.objects.filter(pk=1).first()
        if configuracao is None:
            context['erro'] = 'A chave Pix ainda não foi configurada.'
            return context

        try:
            payload = build_pix_payload(
                configuracao.chave_pix,
                configuracao.nome_beneficiario,
                configuracao.cidade,
                amount,
                presente['id'],
            )
        except ValueError as error:
            context['erro'] = str(error)
            return context

        context['pix_payload'] = payload
        context['qr_code'] = make_qr_data_uri(payload)
        return context

# Mixin para garantir que apenas a aniversariante (admin) acesse
class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff

class ConfigurarPixView(AdminRequiredMixin, TemplateView):
    template_name = 'RSVP/configurar_pix.html'
    login_url = '/admin/login/'

    def get(self, request, *args, **kwargs):
        configuracao = PixConfiguracao.objects.filter(pk=1).first()
        if configuracao is None:
            configuracao = PixConfiguracao(pk=1)
        return self.render_to_response({'form': PixConfiguracaoForm(instance=configuracao)})

    def post(self, request, *args, **kwargs):
        configuracao = PixConfiguracao.objects.filter(pk=1).first()
        if configuracao is None:
            configuracao = PixConfiguracao(pk=1)

        form = PixConfiguracaoForm(request.POST, instance=configuracao)
        if form.is_valid():
            form.save()
            messages.success(request, 'Configuração Pix salva.')
            return redirect('configurar_pix')

        return self.render_to_response({'form': form})

class DashboardView(AdminRequiredMixin, TemplateView):
    template_name = 'RSVP/dashboard.html'

    def post(self, request, *args, **kwargs):
        # Lógica para Deletar
        if 'btn_excluir' in request.POST:
            convidado_id = request.POST.get('convidado_id')
            convidado = get_object_or_404(Convidado, id=convidado_id)
            convidado.delete()
            messages.success(request, "Convidado removido com sucesso!")
        
        # Lógica para Editar (Simples)
        elif 'btn_editar' in request.POST:
            convidado_id = request.POST.get('convidado_id')
            convidado = get_object_or_404(Convidado, id=convidado_id)
            convidado.primeiro_nome = request.POST.get('primeiro_nome')
            convidado.ultimo_nome = request.POST.get('ultimo_nome')
            convidado.telefone = request.POST.get('telefone')
            convidado.email = request.POST.get('email')
            convidado.save()
            messages.success(request, f"Dados de {convidado.primeiro_nome} atualizados!")

        return redirect('dashboard') # Ajuste para o nome da sua url

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        convidados = Convidado.objects.all().prefetch_related('acompanhantes').order_by('-id')
        
        context['convidados'] = convidados
        familias = {familia['id']: familia for familia in load_familias()}
        respostas_familias = []
        respostas = list(FamiliaResposta.objects.order_by('familia_id'))
        for resposta in respostas:
            familia = familias.get(resposta.familia_id)
            nomes = {
                membro['id']: membro['nome']
                for membro in familia['membros']
            } if familia else {}
            respostas_familias.append({
                'familia_nome': familia['nome'] if familia else resposta.familia_id,
                'nomes_presentes': [
                    nomes.get(membro_id, membro_id)
                    for membro_id in resposta.membros_presentes
                ],
                'respondido_em': resposta.respondido_em,
            })
        context['respostas_familias'] = respostas_familias
        context['total_geral'] = sum(
            len(resposta.membros_presentes) for resposta in respostas
        )
        return context


def get_confirmed_attendees():
    familias = {familia['id']: familia for familia in load_familias()}
    attendees = []
    for resposta in FamiliaResposta.objects.order_by('familia_id'):
        familia = familias.get(resposta.familia_id)
        nomes = {
            membro['id']: membro['nome']
            for membro in familia['membros']
        } if familia else {}
        attendees.extend(
            {
                'familia_nome': familia['nome'] if familia else resposta.familia_id,
                'nome': nomes.get(membro_id, membro_id),
                'respondido_em': resposta.respondido_em,
            }
            for membro_id in resposta.membros_presentes
        )
    return attendees


class DesenvolvedorView(AdminRequiredMixin, TemplateView):
    template_name = 'RSVP/desenvolvedor.html'
    login_url = '/admin/login/'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['confirmados'] = get_confirmed_attendees()
        return context


class ExportarConfirmadosCSVView(AdminRequiredMixin, TemplateView):
    login_url = '/admin/login/'

    def get(self, request, *args, **kwargs):
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(['Família', 'Nome', 'Data da confirmação'])
        for attendee in get_confirmed_attendees():
            writer.writerow([
                attendee['familia_nome'],
                attendee['nome'],
                attendee['respondido_em'].strftime('%d/%m/%Y %H:%M'),
            ])

        response = HttpResponse(
            '\ufeff' + output.getvalue(),
            content_type='text/csv; charset=utf-8',
        )
        response['Content-Disposition'] = 'attachment; filename="convidados_confirmados.csv"'
        return response


def exportar_pdf_convidados(request):
    if not request.user.is_staff:
        return HttpResponse("Acesso negado", status=403)

    convidados = Convidado.objects.all().prefetch_related('acompanhantes')
    template_path = 'RSVP/pdf_template.html'
    context = {'convidados': convidados}
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="lista_convidados_rebeca.pdf"'
    
    template = get_template(template_path)
    html = template.render(context)

    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
       return HttpResponse('Erro ao gerar PDF', status=500)
    return response


def format_brl(amount):
    formatted = f'{amount:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return f'R$ {formatted}'