from django import forms
from .models import ProgramFee

class ProgramFeeEditForm(forms.ModelForm):
    class Meta:
        model = ProgramFee
        fields = ['admission_type', 'term_number', 'total_fee_amount']
        widgets = {
            'admission_type': forms.Select(attrs={'class': 'form-control'}),
            'term_number': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Term Number'}),
            'total_fee_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}),
        }
