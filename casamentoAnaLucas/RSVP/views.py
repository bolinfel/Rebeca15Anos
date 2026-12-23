from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView
from django.contrib.messages.views import SuccessMessageMixin
from django.http import Http404, HttpResponse
from .models import Convidado, Acompanhante, PixConfiguracao
from .forms import PixConfiguracaoForm, RSVPForm
from django.db import transaction
from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.template.loader import get_template
from xhtml2pdf import pisa
from django.contrib import messages
from .gift_config import load_presentes
from .pix import build_pix_payload, make_qr_data_uri, parse_amount

class HomeRSVPView(SuccessMessageMixin, CreateView):
    model = Convidado
    form_class = RSVPForm
    template_name = 'RSVP/home.html'
    success_url = reverse_lazy('home')
    success_message = "Confirmação realizada com sucesso!"

    def form_valid(self, form):
        # Usamos transaction.atomic para garantir que se um acompanhante falhar, nada seja salvo
        with transaction.atomic():
            # Salva o convidado principal
            self.object = form.save()
            
            # Pega a quantidade de acompanhantes enviada
            qtd = int(self.request.POST.get('qtd_acompanhantes', 0))
            
            from .models import Acompanhante
            for i in range(1, qtd + 1):
                p_nome = self.request.POST.get(f'acomp_primeiro_{i}')
                
                if p_nome:
                    Acompanhante.objects.create(
                        convidado_principal=self.object,
                        primeiro_nome=p_nome,
                    )
            
            return super().form_valid(form)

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
        context['total_convidados'] = convidados.count()
        context['total_acompanhantes'] = Acompanhante.objects.count()
        context['total_geral'] = context['total_convidados'] + context['total_acompanhantes']
        return context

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