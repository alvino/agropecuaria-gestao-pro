from django import forms
from .models import PessoaComercial
from .services import CAMPOS
class PessoaForm(forms.ModelForm):
    class Meta:
        model=PessoaComercial
        fields=CAMPOS
        widgets={'observacoes':forms.Textarea(attrs={'rows':3})}
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for campo in self.fields.values():
            campo.widget.attrs['class']='form-check-input' if isinstance(campo.widget,forms.CheckboxInput) else 'form-select' if isinstance(campo.widget,forms.Select) else 'form-control'
        self.fields['documento'].max_length=18
        self.fields['documento'].validators=[]
        self.fields['documento'].widget.attrs['maxlength']=18
    def clean_documento(self):
        import re
        return re.sub(r'[.\-/\s]','',self.cleaned_data.get('documento') or '') or None
