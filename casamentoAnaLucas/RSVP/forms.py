from django import forms
from .models import Convidado, PixConfiguracao

class RSVPForm(forms.ModelForm):
    qtd_acompanhantes = forms.IntegerField(
        label="Quantos acompanhantes?", 
        min_value=0,
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control rounded-pill', 'id': 'id_qtd_acompanhantes'})
    )

    class Meta:
        model = Convidado
        fields = ['primeiro_nome', 'email', 'telefone']
        widgets = {
            'primeiro_nome': forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Nome completo'}),
            'email': forms.EmailInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'seu@email.com'}),
            'telefone': forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': '(00) 00000-0000', 'type': 'tel'}),
        }


class PixConfiguracaoForm(forms.ModelForm):
    class Meta:
        model = PixConfiguracao
        fields = ['chave_pix', 'nome_beneficiario', 'cidade']
        labels = {
            'chave_pix': 'Chave Pix',
            'nome_beneficiario': 'Nome do recebedor',
            'cidade': 'Cidade do recebedor',
        }
        help_texts = {
            'chave_pix': 'Informe a chave Pix que receberá os pagamentos.',
            'nome_beneficiario': 'Máximo de 25 caracteres.',
            'cidade': 'Máximo de 15 caracteres.',
        }
        widgets = {
            'chave_pix': forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'off'}),
            'nome_beneficiario': forms.TextInput(attrs={'class': 'form-control'}),
            'cidade': forms.TextInput(attrs={'class': 'form-control'}),
        }