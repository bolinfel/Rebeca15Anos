from django.urls import path
from .views import (
    ConfigurarPixView,
    ConfirmacaoPresencaView,
    HomeRSVPView,
    ListaPresentesView,
    PixPagamentoView,
    DashboardView,
    exportar_pdf_convidados,
)

urlpatterns = [
    path('', HomeRSVPView.as_view(), name='home'),
    path('confirmar-presenca/', ConfirmacaoPresencaView.as_view(), name='confirmacao_presenca'),
    path('presentes/', ListaPresentesView.as_view(), name='lista_presentes'),
    path('presentes/<slug:presente_id>/pix/', PixPagamentoView.as_view(), name='pix_presente'),
    path('configurar-pix/', ConfigurarPixView.as_view(), name='configurar_pix'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('dashboard/pdf/', exportar_pdf_convidados, name='exportar_pdf'),
]