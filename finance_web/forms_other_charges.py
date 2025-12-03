from django import forms
from .models import OtherCharges
from cambridge.models import Student

class OtherChargesForm(forms.ModelForm):
    admission = forms.ModelChoiceField(
        queryset=Student.objects.all(),
        widget=forms.Select(attrs={'class': 'form-control select2', 'data-live-search': 'true'}),
        label='Student (Admission Number)'
    )
    class Meta:
        model = OtherCharges
        fields = ['admission', 'charge_type', 'amount']
        widgets = {
            'charge_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Charge Type'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}),
        }
