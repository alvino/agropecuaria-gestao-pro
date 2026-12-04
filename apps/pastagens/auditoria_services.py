"""Auditoria administrativa somente leitura. Não é um seletor de usuário."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade
from apps.propriedades.contexto import normalizar_id
from apps.lotes.models import MovimentacaoLote
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem


def auditar_pastagens(*, cliente_id=None, propriedade_id=None, limite=20):
    if type(limite) is not int or not 0 <= limite <= 10000:
        raise ValidationError('Limite deve estar entre 0 e 10000.')
    props = Propriedade.objects.all()
    if cliente_id is not None:
        cliente_id = normalizar_id(cliente_id)
        if not cliente_id or not Cliente.objects.filter(pk=cliente_id).exists():
            raise ValidationError('Cliente inválido.')
        props = props.filter(cliente_id=cliente_id)
    if propriedade_id is not None:
        propriedade_id = normalizar_id(propriedade_id)
        if not propriedade_id or not props.filter(pk=propriedade_id).exists():
            raise ValidationError('Propriedade fora do escopo.')
        props = props.filter(pk=propriedade_id)
    pastos = Pasto.objects.filter(propriedade__in=props).select_related('propriedade__cliente','forrageira')
    piquetes = Piquete.objects.filter(pasto__in=pastos).select_related('pasto__propriedade__cliente','forrageira')
    forrageiras = Forrageira.objects.all()
    if cliente_id is not None: forrageiras = forrageiras.filter(cliente_id=cliente_id)
    if propriedade_id is not None:
        forrageiras = forrageiras.filter(Q(pk__in=pastos.values('forrageira_id'))|Q(pk__in=piquetes.values('forrageira_id')))
    ocupacoes = OcupacaoPastagem.objects.filter(pasto__in=pastos).select_related('pasto__propriedade__cliente','piquete','lote')
    avaliacoes = AvaliacaoPastagem.objects.filter(pasto__in=pastos).select_related('piquete')
    manejos = ManejoPastagem.objects.filter(pasto__in=pastos).select_related('piquete')
    totais = {n: qs.count() for n,qs in [('forrageiras',forrageiras),('pastos',pastos),('piquetes',piquetes),('ocupacoes',ocupacoes),('avaliacoes',avaliacoes),('manejos',manejos)]}
    contagem=Counter(); gravidade=Counter(); achados=[]; hoje=timezone.localdate()
    def registrar(codigo, obj, nivel='erro'):
        contagem[codigo]+=1; gravidade[nivel]+=1
        if len(achados)<limite:
            achados.append(dict(codigo=codigo, nivel=nivel, modelo=obj._meta.label_lower, id=obj.pk))
    def contexto_ativo(p): return p.ativa and p.cliente.ativo
    def parametros(a):
        if a.area_hectares <= 0: registrar('area_invalida',a)
        if a.capacidade_ua_ha is None: registrar('capacidade_nao_informada',a,'alerta') if a.ativo else None
        elif a.capacidade_ua_ha <= 0: registrar('capacidade_invalida',a)
        if a.descanso_previsto_dias is not None and not 0<=a.descanso_previsto_dias<=3650: registrar('descanso_invalido',a)
    nomes=set()
    for f in forrageiras.select_related('cliente').order_by('pk').iterator():
        chave=(f.cliente_id,f.nome.strip().casefold(),f.cultivar.strip().casefold())
        if not f.nome.strip(): registrar('forrageira_sem_nome',f)
        if chave in nomes: registrar('forrageira_duplicada',f)
        nomes.add(chave)
        if f.ativo and not f.cliente.ativo: registrar('forrageira_cliente_inativo',f)
    somas=defaultdict(Decimal); nomes=set()
    for q in piquetes.order_by('pk').iterator():
        parametros(q); p=q.pasto
        chave=(q.pasto_id,q.nome.strip().casefold())
        if not q.nome.strip() or chave in nomes: registrar('nome_piquete_invalido',q)
        nomes.add(chave)
        if q.forrageira and q.forrageira.cliente_id!=p.propriedade.cliente_id: registrar('forrageira_externa',q)
        if q.ativo:
            somas[p.pk]+=q.area_hectares
            if not p.ativo or p.modo!='subdividido' or not contexto_ativo(p.propriedade): registrar('piquete_contexto_invalido',q)
    nomes=set(); area_props=defaultdict(Decimal)
    for p in pastos.order_by('pk').iterator():
        parametros(p)
        chave=(p.propriedade_id,p.nome.strip().casefold())
        if not p.nome.strip() or chave in nomes: registrar('nome_pasto_invalido',p)
        nomes.add(chave)
        if p.modo not in ('direto','subdividido'): registrar('modo_invalido',p)
        if p.forrageira and p.forrageira.cliente_id!=p.propriedade.cliente_id: registrar('forrageira_externa',p)
        if somas[p.pk]>p.area_hectares: registrar('subdivisao_excedida',p)
        if p.ativo:
            area_props[p.propriedade_id]+=p.area_hectares
            if not contexto_ativo(p.propriedade): registrar('pasto_contexto_invalido',p)
    for p in props.order_by('pk').iterator():
        if p.area_hectares is not None and area_props[p.pk]>p.area_hectares: registrar('area_pastos_superior_propriedade',p,'alerta')
    # Intervalos semiabertos [entrada, saída). Mesma data é duração zero.
    finais_lote={}; finais_area={}; abertos=set(); lotes_abertos=set()
    for o in ocupacoes.order_by('data_entrada','pk').iterator():
        p=o.pasto; q=o.piquete
        if o.lote.propriedade_id!=p.propriedade_id: registrar('lote_propriedade_divergente',o)
        if q and q.pasto_id!=p.pk: registrar('piquete_pasto_divergente',o)
        if o.data_entrada>hoje or (o.data_saida and o.data_saida>hoje): registrar('ocupacao_futura',o)
        if o.data_saida and o.data_saida<o.data_entrada: registrar('intervalo_invertido',o)
        if bool(o.data_saida)!=bool(o.responsavel_saida_id): registrar('responsavel_saida_invalido',o)
        if o.data_saida is None:
            lotes_abertos.add(o.lote_id)
            if o.lote_id in abertos: registrar('lote_aberto_duplicado',o)
            abertos.add(o.lote_id)
            if not o.lote.ativo: registrar('lote_inativo_ocupado',o)
            if not p.ativo or (q and not q.ativo) or not contexto_ativo(p.propriedade): registrar('area_inativa_ocupada',o)
            if (p.modo=='subdividido')!=bool(q): registrar('modo_ocupacao_invalido',o)
        if o.data_saida is not None and o.data_saida<=o.data_entrada: continue
        fim=o.data_saida or date.max
        if finais_lote.get(o.lote_id,date.min)>o.data_entrada: registrar('sobreposicao_lote',o)
        finais_lote[o.lote_id]=max(fim,finais_lote.get(o.lote_id,date.min))
        tipo=bool(q)
        if finais_area.get((p.pk,not tipo),date.min)>o.data_entrada: registrar('sobreposicao_direto_piquete',o)
        chave=(p.pk,tipo); finais_area[chave]=max(fim,finais_area.get(chave,date.min))
    # Vínculos atuais dos lotes ocupantes: detectar divergências que invalidam UA consolidadas.
    animais_vistos=set()
    for m in MovimentacaoLote.objects.filter(lote_id__in=lotes_abertos,data_saida__isnull=True).select_related('animal','lote').order_by('pk').iterator():
        if m.animal_id in animais_vistos: registrar('animal_vinculo_duplicado',m)
        animais_vistos.add(m.animal_id)
        if m.animal.propriedade_id!=m.lote.propriedade_id or m.animal.situacao!='ativo' or m.data_entrada>hoje: registrar('animal_vinculo_inconsistente',m)
    for qs,campo in [(avaliacoes,'data_avaliacao'),(manejos,'data_manejo')]:
        for r in qs.order_by('pk').iterator():
            if r.piquete and r.piquete.pasto_id!=r.pasto_id: registrar('registro_piquete_divergente',r)
            if getattr(r,campo)>hoje: registrar('registro_futuro',r)
            if isinstance(r,AvaliacaoPastagem):
                if r.condicao not in AvaliacaoPastagem.Condicao.values: registrar('condicao_invalida',r)
                if (r.altura_cm is not None and r.altura_cm<=0) or (r.massa_seca_kg_ha is not None and r.massa_seca_kg_ha<0): registrar('medicao_invalida',r)
            elif r.tipo not in ManejoPastagem.Tipo.values or not r.descricao.strip(): registrar('manejo_invalido',r)
    return dict(escopo=dict(cliente_id=cliente_id,propriedade_id=propriedade_id),data_referencia=hoje.isoformat(),totais=totais,contagem=dict(sorted(contagem.items())),erros=gravidade['erro'],alertas=gravidade['alerta'],achados=achados,amostra_truncada=sum(gravidade.values())>len(achados))
