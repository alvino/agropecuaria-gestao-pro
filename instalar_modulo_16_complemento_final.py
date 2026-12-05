"""Instalador incremental para o Módulo 16, etapa 16.13. Sem acesso ao banco."""
from pathlib import Path
from datetime import datetime
import shutil
import subprocess

BRANCH = 'desenvolvimento/modulo-16-compras-vendas'


def git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()


if not Path('manage.py').is_file():
    raise SystemExit('Execute na raiz do projeto Django.')
if git('branch','--show-current') != BRANCH:
    raise SystemExit('Execute na branch '+BRANCH)
if git('diff','--name-only','--diff-filter=U') or Path(git('rev-parse','--git-path','MERGE_HEAD')).exists():
    raise SystemExit('Conclua o merge antes da instalação.')

changes = {}


def read(p):
    if p in changes:
        return changes[p]
    if not Path(p).is_file():
        raise SystemExit('Arquivo obrigatório ausente: '+p)
    return Path(p).read_text(encoding='utf-8')


def patch(p, old, new, marker=None):
    s = read(p)
    if (marker or new) in s:
        return
    if s.count(old) != 1:
        raise SystemExit(f'Trecho incompatível em {p}: {old[:160]}')
    changes[p] = s.replace(old, new, 1)


required = {
    'apps/compras_vendas/models.py': ('from .parcelas_models import',),
    'apps/compras_vendas/comercial_final_services.py': ('def validar_parcelas', 'def rateio_aquisicao'),
    'apps/compras_vendas/compras_services.py': ('validar_parcelas(c)', 'cancelar_parcelas(c)', "_comercial=('compra',c.pk)"),
    'apps/compras_vendas/vendas_services.py': ('validar_parcelas(v)', 'cancelar_parcelas(v)', "_comercial=('venda',v.pk)"),
    'apps/estoque/complemento_services.py': ('verificar_estorno(original,', 'destino.produto.ativo'),
    'apps/animais/situacao_services.py': ('verificar_reativacao(animal)', 'def encerrar_lotes'),
    'apps/estoque/management/commands/auditar_estoque_homologacao.py': ('auditoria_homologacao',),
    'apps/compras_vendas/auditoria_comercial.py': ('def auditar',),
    'apps/usuarios/perfis.py': ('CV4_LEITURA','CV3_GESTAO','CV2_GESTAO','estoque.change_categoria','estoque.change_unidade','estoque.change_produto','estoque.change_almoxarifado'),
    'apps/compras_vendas/complemento_final_services.py': ('def preparar_reversao', 'def calcular_rateio'),
    'apps/compras_vendas/test_complemento_final.py': ('class ComplementoFinalTests',),
}
for p, markers in required.items():
    s=read(p)
    if not all(m in s for m in markers):
        raise SystemExit('Pré-requisito incompatível: '+p)

# Nova situação específica de compra anulada; nunca simula morte ou transferência.
p='apps/animais/models.py'
patch(p, '        TRANSFERIDO = "transferido", "Transferido"',
      '        TRANSFERIDO = "transferido", "Transferido"\n\n        COMPRA_CANCELADA = "compra_cancelada", "Compra cancelada"')
patch(p, '        SAIDA_TRANSFERENCIA = "saida_transferencia", "Saída por transferência"',
      '        SAIDA_TRANSFERENCIA = "saida_transferencia", "Saída por transferência"\n\n        CANCELAMENTO_COMPRA = "cancelamento_compra", "Cancelamento de compra"')
# Modelos de itens: vínculos de compensação, pesagem e rateio congelado.
for tipo in ('compra','venda'):
    p=f'apps/compras_vendas/{tipo}s_models.py'
    s=read(p)
    a=f'class Item{tipo.title()}Animal(models.Model):'
    b=f'class Item{tipo.title()}Insumo(models.Model):'
    if s.count(a)!=1 or s.count(b)!=1:
        raise SystemExit('Modelos incompatíveis: '+p)
    if 'pesagem_comercial = models.OneToOneField' not in s:
        ini=s.index(a); fim=s.index(b)
        sub=s[ini:fim]
        anchor='    class Meta:'
        if sub.count(anchor)!=1: raise SystemExit('Meta incompatível: '+p)
        campos=(f"    reversao = models.OneToOneField('animais.MovimentacaoAnimal', null=True, blank=True, on_delete=models.PROTECT, related_name='reversao_{tipo}_comercial')\n"
                f"    pesagem_comercial = models.OneToOneField('pesagens.Pesagem', null=True, blank=True, on_delete=models.PROTECT, related_name='pesagem_{tipo}_comercial')\n")
        if tipo=='compra': campos+="    rateio_despesas = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(ZERO)])\n"
        sub=sub.replace(anchor,campos+anchor)
        changes[p]=s[:ini]+sub+s[fim:]
    if tipo=='compra':
        s=read(p); ini=s.index(b); fim=s.index('class DespesaComercial(')
        sub=s[ini:fim]
        if 'rateio_despesas = models.DecimalField' not in sub:
            sub=sub.replace('    class Meta:',"    rateio_despesas = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(ZERO)])\n    class Meta:",1)
            changes[p]=s[:ini]+sub+s[fim:]

# Ajuste contábil de entradas comerciais. Todos os outros movimentos mantêm comportamento original.
p='apps/estoque/services.py'
patch(p, "dias=None,observacoes=''):", "dias=None,observacoes='',_item_compra_id=None):")
patch(p, "    bloquear(usuario,cliente_id,'estoque.add_movimento')\n", "    bloquear(usuario,cliente_id,'estoque.add_movimento')\n    if _item_compra_id is not None and tipo != 'entrada':\n        raise ValidationError('Custo de aquisição somente em entrada comercial.')\n")
anchor='        valor=(q*custo).quantize(Q6,rounding=ROUND_HALF_UP)\n'
patch(p,anchor,anchor+'''        if _item_compra_id is not None:
            from apps.compras_vendas.complemento_final_services import custo_entrada_comercial
            valor = custo_entrada_comercial(item_id=_item_compra_id, usuario=usuario, cliente_id=cliente_id,
                propriedade_id=propriedade_id, produto_id=produto_id, almoxarifado_id=almoxarifado_id,
                quantidade=q, custo_unitario=custo, lote_fabricacao=lote_fabricacao, validade=validade)
''')

for tipo, var, situacao in [('compra','c','Compra.Situacao.CANCELADA'),('venda','v',"'cancelada'")]:
    p=f'apps/compras_vendas/{tipo}s_services.py'
    patch(p,'def confirmar(*,pk,**ctx):','def confirmar(*,pk,registrar_pesagens=False,**ctx):')
    if tipo=='compra':
        patch(p,'    validar_parcelas(c)\n',"    validar_parcelas(c)\n    from .complemento_final_services import gravar_rateio, registrar_pesagem\n    gravar_rateio(c)\n    evento(c,ctx['usuario'],'custos_rateados')\n")
        patch(p,"        x.animal=a; x.save(update_fields=['animal'])\n", "        x.animal=a; x.save(update_fields=['animal'])\n        if registrar_pesagens: registrar_pesagem(x,a,c,ctx)\n")
        patch(p,"custo_unitario=x.custo_unitario,observacoes=str(c))","custo_unitario=x.custo_unitario,observacoes=str(c),_item_compra_id=x.pk)")
    else:
        patch(p,'    validar_parcelas(v)\n','    validar_parcelas(v)\n    from .complemento_final_services import registrar_pesagem\n')
        anchor='        baixar_animal(responsavel=u,cliente_id=cid,propriedade_id=pid,animal_id=a.pk,nova_situacao=Animal.Situacao.VENDIDO,data=v.data,motivo=str(v))'
        patch(p,anchor,'        if registrar_pesagens: registrar_pesagem(x,a,v,ctx)\n'+anchor)
    patch(p,'def cancelar(*,pk,motivo,**ctx):','def cancelar(*,pk,motivo,reverter_animais=False,**ctx):')
    antigo=("        if c.animais.exists(): raise ValidationError('Compra com animais incorporados requer regularização assistida; cancelamento automático bloqueado.')" if tipo=='compra' else
            "        if v.animais.exists(): raise ValidationError('Venda de animais confirmada exige regularização assistida; não há reversão automática.')")
    anchor=f"    if {var}.situacao=="+('Compra.Situacao.CONFIRMADA:' if tipo=='compra' else "'confirmada':")
    # O cancelamento comum continua bloqueando animais; a reversão é opt-in.
    patch(p,anchor+'\n'+antigo,'''    from .complemento_final_services import preparar_reversao, efetivar_reversao, validar_estornos_sem_dependencias
    planos = []
'''+anchor+f'''
        if {var}.animais.exists():
            if reverter_animais is not True: raise ValidationError('Confirme explicitamente a reversão de animais.')
            planos = preparar_reversao({var},ctx,compra={tipo=='compra'})
            validar_estornos_sem_dependencias({var})'''+('''
        elif c.insumos.filter(rateio_despesas__gt=0).exists():
            validar_estornos_sem_dependencias(c)''' if tipo=='compra' else ''))
    # Estado cancelado antes de reativar, mas ainda dentro do atomic original.
    old=f"    {var}.situacao={situacao}; {var}.save(update_fields=['situacao']); evento({var},ctx['usuario'],'cancelada',motivo.strip()); return {var}"
    new=f"    {var}.situacao={situacao}; {var}.save(update_fields=['situacao'])\n    if planos: efetivar_reversao({var},ctx,planos,motivo.strip(),compra={tipo=='compra'})\n    evento({var},ctx['usuario'],'cancelada',motivo.strip()); return {var}"
    patch(p,old,new)

# Rateio apresentado: mesmo algoritmo da contabilização. Sem reescrever legado.
p='apps/compras_vendas/comercial_final_services.py'; s=read(p)
if 'return rateio_exibicao(compra)' not in s:
    marker='def rateio_aquisicao(compra):'
    if s.count(marker)!=1 or s[s.index(marker):].count('\ndef ')!=0:
        raise SystemExit('Função de rateio incompatível; não substituirei outros serviços.')
    changes[p]=s[:s.index(marker)]+'''def rateio_aquisicao(compra):
    """Prévia gerencial; compras novas congelam rateio na confirmação."""
    from .complemento_final_services import rateio_exibicao
    return rateio_exibicao(compra)
'''

# Ampliação da auditoria existente, sem retirar verificações dos pacotes anteriores.
p='apps/compras_vendas/auditoria_comercial.py'
patch(p,'from .comercial_final_services import valor_parcelavel','from .comercial_final_services import valor_parcelavel\nfrom .complemento_final_services import calcular_rateio, valor_entrada, validar_reversao_auditoria, validar_pesagem_auditoria')
patch(p,"            if obj.situacao=='cancelada' and confirmado and obj.animais.all(): erro('cancelamento_animal_nao_suportado',obj)",'''            if tipo=='compra':
                itens_rateio = [("animal",x) for x in obj.animais.all()] + [("insumo",x) for x in obj.insumos.all()]
                gravados = [x for _,x in itens_rateio if x.rateio_despesas is not None]
                if gravados or 'custos_rateados' in acoes:
                    esperado_rateio = {(r['tipo'],r['id']):r['rateio'] for r in calcular_rateio(obj)}
                    if not confirmado or 'custos_rateados' not in acoes or len(gravados)!=len(itens_rateio) or any(x.rateio_despesas != esperado_rateio[(t,x.pk)] for t,x in itens_rateio): erro('rateio_aquisicao_divergente',obj)
''')
patch(p,'            for x in obj.animais.all():\n','''            for x in obj.animais.all():
                if not validar_reversao_auditoria(obj,x,tipo,confirmado): erro('reversao_animal_inconsistente',obj,x.pk)
                if not validar_pesagem_auditoria(obj,x,confirmado): erro('pesagem_comercial_inconsistente',obj,x.pk)
''')
patch(p,"m.valor!=(x.quantidade*x.custo_unitario).quantize(Decimal('.000001'),rounding=ROUND_HALF_UP)","m.valor!=valor_entrada(x)")

# Detecta estado de compra cancelada sem reversão comercial correspondente.
patch(p,"    return {'documentos':docs,'erros':len(achados),'achados':achados}","""    from apps.animais.models import Animal
    from .compras_models import ItemCompraAnimal
    validos = ItemCompraAnimal.objects.filter(compra__situacao='cancelada', animal__isnull=False, reversao__isnull=False).values('animal_id')
    orfaos = Animal.objects.filter(situacao='compra_cancelada').exclude(pk__in=validos)
    if cliente_id is not None: orfaos = orfaos.filter(propriedade__cliente_id=cliente_id)
    for pk in orfaos.values_list('pk',flat=True): achados.append({'codigo':'animal_compra_cancelada_sem_reversao','id':pk})
    return {'documentos':docs,'erros':len(achados),'achados':achados}""")

# Views e templates existentes: seleção explícita, sem novas rotas.
for tipo in ('compra','venda'):
    p=f'apps/compras_vendas/{tipo}s_views.py'
    patch(p,'from apps.usuarios.permissions import possui_permissao','from apps.usuarios.permissions import possui_permissao, administrador_de_cliente')
    anchor="    return render(request,'compras_vendas/'+template+'.html',dados)"
    patch(p,anchor,'''    dados['pode_reverter_animais'] = administrador_de_cliente(request.user,ctx['cliente_id']) and dados['pode_cancelar']
    dados['pode_pesagem_comercial'] = all(possui_permissao(request.user,p,cliente_id=ctx['cliente_id']) for p in ('pesagens.view_pesagem','pesagens.add_pesagem'))
'''+anchor)
    patch(p,'    try: s.confirmar(**ctx,pk=pk)',"    try: s.confirmar(**ctx,pk=pk,registrar_pesagens=request.POST.get('registrar_pesagens')=='1')")
    patch(p,"    try: s.cancelar(**ctx,pk=pk,motivo=request.POST.get('motivo',''))", "    try: s.cancelar(**ctx,pk=pk,motivo=request.POST.get('motivo',''),reverter_animais=request.POST.get('reverter_animais')=='1')")
    p=f'templates/compras_vendas/{tipo}_detalhe.html'
    anchor=f'<button class="btn btn-success">Confirmar {tipo}</button>'
    patch(p,anchor,'{% if pode_pesagem_comercial %}<div class="form-check mb-2"><input class="form-check-input" type="checkbox" id="registrar_pesagens" name="registrar_pesagens" value="1"><label class="form-check-label" for="registrar_pesagens">Registrar peso vivo informado em Pesagens (não sobrescreve registros)</label></div>{% endif %}'+anchor)
    old=f'<p class="form-text">{tipo.title()}s confirmadas com animais não podem ser canceladas automaticamente.</p>'
    new=f'''{{% if {tipo}.situacao == 'confirmada' and {tipo}.animais.exists and pode_reverter_animais %}}<div class="alert alert-warning"><p>Reversão somente no mesmo dia, sem dependências posteriores. Histórico e pesagens permanecem registrados.</p><div class="form-check"><input class="form-check-input" type="checkbox" id="reverter_animais" name="reverter_animais" value="1"><label class="form-check-label" for="reverter_animais">Confirmo a reversão e que a situação física dos animais e os documentos fiscais/sanitários foram regularizados</label></div></div>{{% else %}}<p class="form-text">Reversões de animais confirmados exigem Administrador e validação de dependências.</p>{{% endif %}}'''
    patch(p,old,new)
    # Exibe vínculos por item no detalhe, sem mudar colunas.
    if tipo=='compra':
        anchor="{{ x.animal_id|default_if_none:'—' }}"
    else:
        anchor="{{ x.baixa_id|default_if_none:'—' }}"
    patch(p,anchor,anchor+'{% if x.pesagem_comercial_id %}<small class="d-block">Pesagem #{{ x.pesagem_comercial_id }}</small>{% endif %}{% if x.reversao_id %}<small class="d-block">Reversão #{{ x.reversao_id }}</small>{% endif %}')

# Exibe custos congelados ou indica quando o documento é legado.
patch('apps/compras_vendas/compras_views.py',"compra=c,rateio=rateio_aquisicao(c))","compra=c,rateio=rateio_aquisicao(c),rateio_contabil=c.eventos.filter(acao='custos_rateados').exists())")
patch('templates/compras_vendas/rateio_final.html','Rateio gerencial de despesas','Rateio de despesas de aquisição')
patch('templates/compras_vendas/rateio_final.html','Proporcional ao valor dos itens; não modifica custos do estoque.','{% if rateio_contabil %}Rateio congelado na confirmação. A parcela de insumos integra o valor de entrada do estoque; a de animais fica registrada no item comercial.{% else %}Prévia gerencial (rascunho ou documento legado sem capitalização).{% endif %}')
patch('templates/compras_vendas/rateio_final.html','Custo gerencial','Custo de aquisição')
patch('apps/compras_vendas/protecao_comercial.py','def verificar_reativacao(animal):','def verificar_reativacao(animal):\n    if animal.situacao == \'compra_cancelada\':\n        raise ValidationError(\'Animal de compra cancelada: reativação independente bloqueada.\')')

# Pesagens: bloqueia gravações concorrentes sobre animais de compra anulada e
# protege medições comerciais também no save() comum (não em SQL/QuerySet.update).
p='apps/pesagens/models.py'; s=read(p)
if 'def _cv16_pesagem_protegida' not in s:
    start=s.index('class Pesagem(models.Model):'); end=s.index('class FaixaUnidadeAnimal(')
    sub=s[start:end]; anchor='    def __str__(self):'
    if sub.count(anchor)!=1 or '    def save(' in sub:
        raise SystemExit('Modelo Pesagem incompatível; revise a proteção incremental.')
    sub=sub.replace(anchor,'''    def _cv16_pesagem_protegida(self, *args, **kwargs):
        from django.db import transaction, router
        from apps.animais.models import Animal
        from apps.compras_vendas.complemento_final_services import pesagem_vinculada
        using = kwargs.get('using') or router.db_for_write(type(self), instance=self)
        with transaction.atomic(using=using):
            qs = type(self).objects.using(using)
            antigo = qs.filter(pk=self.pk).values_list('animal_id', flat=True).first() if self.pk else None
            ids = {i for i in (antigo, self.animal_id) if i is not None}
            animais = {a.pk:a for a in Animal.objects.using(using).select_for_update().filter(pk__in=ids).order_by('pk')}
            atual = qs.filter(pk=self.pk).values_list('animal_id', flat=True).first() if self.pk else None
            if antigo != atual:
                raise ValidationError('Pesagem alterada simultaneamente; recarregue o registro.')
            if self.pk and pesagem_vinculada(self):
                raise ValidationError('Pesagem vinculada a operação comercial: registro protegido.')
            if self.animal_id in animais and animais[self.animal_id].situacao == 'compra_cancelada':
                raise ValidationError('Animal de compra cancelada não pode receber pesagens.')
            return super().save(*args, **kwargs)

    def save(self, *args, **kwargs):
        return self._cv16_pesagem_protegida(*args, **kwargs)

'''+anchor,1)
    changes[p]=s[:start]+sub+s[end:]

# Pesagens vinculadas ficam imutáveis pela interface normal (FK PROTECT já impede exclusão).
p='apps/pesagens/views.py'; s=read(p)
for nome in ('editar_pesagem','excluir_pesagem'):
    s=read(p); start=s.index(f'def {nome}('); end=s.find('\n@login_required',start); end=len(s) if end==-1 else end
    sub=s[start:end]
    if 'pesagem_vinculada(pesagem)' not in sub:
        # Inserir depois de obter o registro autorizado, imediatamente antes do POST.
        anchor='    if request.method == "POST":'
        if sub.count(anchor)!=1: raise SystemExit('View de pesagem incompatível: '+nome)
        sub=sub.replace(anchor,'''    from apps.compras_vendas.complemento_final_services import pesagem_vinculada
    if pesagem_vinculada(pesagem):
        messages.error(request, "Pesagem vinculada a operação comercial: preserve o registro original.")
        return redirect("pesagens:lista")

'''+anchor,1)
        changes[p]=s[:start]+sub+s[end:]

# Valida tudo antes de qualquer gravação. Não roda migrate nem commit.
for p,s in changes.items():
    if p.endswith('.py'): compile(s,p,'exec')
if changes:
    backup=Path(git('rev-parse','--git-path','cv16_final_backups'))/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        dest=backup/p; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
    try:
        for p,s in changes.items():
            Path(p).write_text(s,encoding='utf-8'); print('Atualizado:',p)
    except Exception:
        for p in changes: shutil.copy2(backup/p,p)
        raise
    print('Backup:',backup)
else:
    print('Integração já aplicada.')
print('Complemento integrado. Execute check, gere migrações de animais e compras_vendas, revise e teste.')
