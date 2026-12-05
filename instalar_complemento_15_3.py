from pathlib import Path
import ast
import subprocess


def main():
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip() != 'desenvolvimento/modulo-15-estoque':
        raise SystemExit('Execute na branch desenvolvimento/modulo-15-estoque.')
    changes = {}
    def read(p): return changes.get(p, Path(p).read_text(encoding='utf-8'))
    def patch(p, old, new):
        s=read(p)
        if new in s: return
        if s.count(old)!=1: raise SystemExit('Trecho incompatível: '+p+' — '+old[:70])
        changes[p]=s.replace(old,new,1)
    p='apps/estoque/models.py'
    if 'from .integracoes_models import VinculoInsumo' not in read(p):
        changes[p]=read(p).rstrip()+'\n\nfrom .integracoes_models import VinculoInsumo\n'
    p='apps/estoque/integracoes_models.py'
    patch(p,"aplicacao = models.OneToOneField(","aplicacao = models.ForeignKey(")
    for line in ("            models.UniqueConstraint(fields=['protocolo','produto'],name='est_vinculo_protocolo_prod'),\n", "            models.UniqueConstraint(fields=['manejo','produto'],name='est_vinculo_manejo_prod'),\n"):
        if line in read(p): changes[p]=read(p).replace(line,'',1)
    p='apps/estoque/integracoes_services.py'
    patch(p,"if VinculoInsumo.objects.filter(**filtro).exists():", "if VinculoInsumo.objects.filter(**filtro).exclude(movimento_id__in=Movimento.objects.filter(estorno_de__isnull=False).values('estorno_de_id')).exists():")
    patch(p,"r=selectors.resumo(**ctx); r['abaixo']=len(alertas(**ctx)['baixos']); return r", "from .final_services import contar_minimos\n    r=selectors.resumo(**ctx); r['abaixo']=contar_minimos(**ctx); return r")
    p='apps/estoque/integracoes_views.py'
    patch(p,"form=BaixaForm(request.POST if request.method=='POST' else None,ctx=ctx)","from .final_services import origem_inicial\n    inicial=origem_inicial(ctx,request.GET) if request.method=='GET' else {}\n    form=BaixaForm(request.POST if request.method=='POST' else None,ctx=ctx,initial=inicial)")
    p='apps/estoque/views.py'
    bad="if tipo: qs=qs.filter(tipo=tipo,pode_movimentar=possui_permissao(request.user,'estoque.add_movimento',cliente_id=contexto(request)['cliente_id']))"
    if bad in read(p): patch(p,bad,'if tipo: qs=qs.filter(tipo=tipo)')
    bad="    dados['pode_baixa_vinculada']=possui_permissao(request.user,'estoque.add_movimento',cliente_id=ctx['cliente_id'])"
    if bad in read(p) and 'def exibir(request,template,**dados):\n    ctx=contexto(request)' not in read(p):
        patch(p,'def exibir(request,template,**dados):\n'+bad,'def exibir(request,template,**dados):\n    ctx=contexto(request)\n'+bad)
    p='apps/estoque/complemento_services.py'
    patch(p,'    if destino:\n        destino.quantidade',"    if destino:\n        if not destino.produto.ativo or not destino.almoxarifado.ativo or not destino.produto.categoria.ativo or not destino.produto.unidade.ativo:\n            raise ValidationError('Reative os cadastros antes de devolver estoque.')\n        destino.quantidade")
    for p,var,block in [('templates/sanidade/detalhe.html','registro','sanidade_content'),('templates/pastagens/detalhe.html','registro','pastagens_content'),('templates/reproducao/detalhe.html','protocolo','content')]:
        s=read(p); tag='{% load estoque_integracao %}{% atalho_insumo '+var+' %}'
        if tag not in s:
            if '{% block '+block+' %}' not in s: raise SystemExit('Bloco incompatível: '+p)
            i=s.rfind('{% endblock %}')
            if i<0: raise SystemExit('Template incompatível: '+p)
            changes[p]=s[:i]+tag+'\n'+s[i:]
    for p,s in changes.items():
        if p.endswith('.py'): ast.parse(s,filename=p)
    for p,s in changes.items():
        if Path(p).read_text(encoding='utf-8')!=s:
            Path(p).write_text(s,encoding='utf-8'); print('Atualizado:',p)
    print('Complemento 3 aplicado. Revise git diff e gere a migração estoque.')
if __name__=='__main__': main()
