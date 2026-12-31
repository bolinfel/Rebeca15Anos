from django.urls import path
from .views import (
    ConfigurarPixView,
    CardapioView,
    ConfirmacaoPresencaView,
    HomeRSVPView,
    ListaPresentesView,
    PixPagamentoView,
    DashboardView,
    DesenvolvedorView,
    ExportarConfirmadosCSVView,
    exportar_pdf_convidados,
)

urlpatterns = [
    path('', HomeRSVPView.as_view(), name='home'),
    path('cardapio/', CardapioView.as_view(), name='cardapio'),
    path('confirmar-presenca/', ConfirmacaoPresencaView.as_view(), name='confirmacao_presenca'),
    path('presentes/', ListaPresentesView.as_view(), name='lista_presentes'),
    path('presentes/<slug:presente_id>/pix/', PixPagamentoView.as_view(), name='pix_presente'),
    path('configurar-pix/', ConfigurarPixView.as_view(), name='configurar_pix'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('dashboard/pdf/', exportar_pdf_convidados, name='exportar_pdf'),
    path('desenvolvedor/', DesenvolvedorView.as_view(), name='desenvolvedor'),
    path(
        'desenvolvedor/exportar-csv/',
        ExportarConfirmadosCSVView.as_view(),
        name='exportar_confirmados_csv',
    ),
]