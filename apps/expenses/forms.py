from django import forms
from .models import Expense
from apps.dashboard.language import display
class ExpenseForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields['category']
        field.choices = [(value, display(label)) for value, label in field.choices]

    class Meta: model=Expense; fields=('category','amount','date','note'); widgets={'date':forms.DateInput(attrs={'type':'date'}),'amount':forms.NumberInput(attrs={'min':'0.01','step':'0.01'})}
