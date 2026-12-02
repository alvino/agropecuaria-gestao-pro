from datetime import timedelta
from django.db.models import OuterRef, Subquery, Q
from django.utils import timezone
from . import selectors
from .models import DiagnosticoGestacao, AnimalProtocoloIATF, ProtocoloIATF
from .validators import validar_inteiro_nao_negativo


def agenda_diagnosticos(*, usuario, cliente_id, protocolo_id, propriedade_id=None,
                       busca='', resultado='', prazo='', intervalo_dias=None):
    ctx = dict(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id,
               propriedade_id=propriedade_id)
    selectors._permissoes(usuario, cliente_id, 'reproducao.view_diagnosticogestacao')
    hoje = timezone.localdate()
    ultimo = DiagnosticoGestacao.objects.filter(inseminacao_id=OuterRef('pk'),
        data_diagnostico__lte=hoje).order_by('-data_diagnostico', '-pk')
    qs = selectors.listar_inseminacoes(**ctx).filter(data_inseminacao__lte=hoje).annotate(
        ultimo_resultado=Subquery(ultimo.values('resultado')[:1]),
        ultimo_diagnostico_em=Subquery(ultimo.values('data_diagnostico')[:1]))
    if busca:
        qs = qs.filter(Q(participante__animal__identificacao__icontains=busca) |
                       Q(participante__animal__brinco_visual__icontains=busca) |
                       Q(participante__animal__brinco_eletronico__icontains=busca))
    if resultado == 'sem_diagnostico':
        qs = qs.filter(ultimo_resultado__isnull=True)
    elif resultado == 'pendentes':
        qs = qs.filter(Q(ultimo_resultado__isnull=True) | Q(ultimo_resultado='inconclusivo'))
    elif resultado in DiagnosticoGestacao.Resultado.values:
        qs = qs.filter(ultimo_resultado=resultado)
    elif resultado:
        from django.core.exceptions import ValidationError
        raise ValidationError('Resultado inválido.')
    if intervalo_dias is not None:
        validar_inteiro_nao_negativo(intervalo_dias, campo='Intervalo da agenda')
        if not 1 <= intervalo_dias <= 365:
            from django.core.exceptions import ValidationError
            raise ValidationError('Informe intervalo entre 1 e 365 dias.')
    if prazo:
        if intervalo_dias is None or prazo not in ('atrasadas','hoje','futuras'):
            from django.core.exceptions import ValidationError
            raise ValidationError('Informe um intervalo e um prazo válidos.')
        limite = hoje - timedelta(days=intervalo_dias)
        lookup = {'atrasadas':'lt','hoje':'exact','futuras':'gt'}[prazo]
        qs = qs.filter(ultimo_resultado__isnull=True,
            participante__situacao=AnimalProtocoloIATF.Situacao.INSEMINADA,
            participante__protocolo__situacao=ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO,
            **{f'data_inseminacao__{lookup}':limite})
    return qs.order_by('data_inseminacao','pk')


def resumo_diagnosticos(**ctx):
    qs = agenda_diagnosticos(**ctx)
    positivas = negativas = inconclusivas = sem = 0
    for resultado in qs.values_list('ultimo_resultado', flat=True):
        if resultado == 'positivo': positivas += 1
        elif resultado == 'negativo': negativas += 1
        elif resultado == 'inconclusivo': inconclusivas += 1
        else: sem += 1
    total = positivas + negativas + inconclusivas + sem
    return dict(total=total, positivas=positivas, negativas=negativas,
        inconclusivas=inconclusivas, sem_diagnostico=sem, pendentes=sem+inconclusivas,
        cobertura=selectors._taxa(total-sem,total),
        taxa_prenhez=selectors._taxa(positivas,positivas+negativas),
        taxa_prenhez_inseminadas=selectors._taxa(positivas,total))
