from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import services
from .constants import INTERVALO_MINIMO_DIAGNOSTICO_DIAS
from .models import AnimalProtocoloIATF, DiagnosticoGestacao, InseminacaoIATF, ProtocoloIATF


@transaction.atomic
def registrar_diagnosticos_coletivos(*, usuario, cliente_id, protocolo_id,
        inseminacoes_ids, resultado, data_diagnostico=None,
        metodo=DiagnosticoGestacao.Metodo.ULTRASSONOGRAFIA,
        medico_veterinario='', observacoes='', propriedade_id=None,
        intervalo_minimo_dias=INTERVALO_MINIMO_DIAGNOSTICO_DIAS):
    """Grava avaliações efetivamente realizadas com os mesmos dados comuns."""
    ctx = dict(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id,
               propriedade_id=propriedade_id)
    protocolo = services._bloquear_protocolo(**ctx)
    services._exigir_permissoes(usuario, cliente_id, 'animais.view_animal',
        'reproducao.view_animalprotocoloiatf', 'reproducao.view_inseminacaoiatf',
        'reproducao.view_diagnosticogestacao', 'reproducao.add_diagnosticogestacao')
    if protocolo.situacao != ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO:
        raise ValidationError('O protocolo não está aguardando diagnóstico.')
    ids = services._normalizar_animais_ids(inseminacoes_ids)
    registros = list(InseminacaoIATF.objects.select_for_update().filter(
        pk__in=ids, participante__protocolo=protocolo,
        participante__situacao=AnimalProtocoloIATF.Situacao.INSEMINADA,
        participante__animal__propriedade_id=protocolo.propriedade_id).order_by('pk'))
    if len(registros) != len(ids):
        raise ValidationError('Existem inseminações indisponíveis no protocolo.')
    list(AnimalProtocoloIATF.objects.select_for_update().filter(
        pk__in=[i.participante_id for i in registros]).order_by('pk'))
    services._bloquear_animais(protocolo=protocolo,
        animais_ids=sorted({i.participante.animal_id for i in registros}))
    data = timezone.localdate() if data_diagnostico is None else data_diagnostico
    resultados = []
    for i in registros:
        try:
            resultados.append(services.registrar_diagnostico(**ctx,
                inseminacao_id=i.pk, resultado=resultado, data_diagnostico=data,
                metodo=metodo, medico_veterinario=medico_veterinario,
                observacoes=observacoes, intervalo_minimo_dias=intervalo_minimo_dias))
        except ValidationError as erro:
            raise ValidationError([f'{i.participante.animal.identificacao}: {m}'
                                   for m in erro.messages]) from erro
    return resultados
