"""Validações sem gravação. Serviços deverão bloquear e revalidar dentro de atomic()."""
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.utils import timezone
from apps.pesagens.services import calcular_unidade_animal
from .constants import MIN_DECIMAL, MAX_DECIMAL, MAX_DESCANSO_DIAS
from .models import Pasto, Piquete, OcupacaoPastagem


def validar_decimal(valor, *, campo='Valor', opcional=False, permitir_zero=False):
    if valor is None and opcional:
        return None
    if isinstance(valor, (bool, float)) or not isinstance(valor, (str, int, Decimal)):
        raise ValidationError(f'{campo}: informe um decimal válido.')
    try:
        d = Decimal(valor)
    except (InvalidOperation, ValueError):
        raise ValidationError(f'{campo}: decimal inválido.')
    if not d.is_finite() or d < (0 if permitir_zero else MIN_DECIMAL) or d > MAX_DECIMAL or d.as_tuple().exponent < -3:
        raise ValidationError(f'{campo}: valor fora dos limites ou mais de três casas decimais.')
    return d


def validar_area(valor):
    return validar_decimal(valor, campo='Área')


def validar_capacidade(valor):
    return validar_decimal(valor, campo='Capacidade UA/ha', opcional=True)


def validar_descanso(dias):
    if dias is None:
        return None
    if type(dias) is not int or not 0 <= dias <= MAX_DESCANSO_DIAS:
        raise ValidationError('Descanso deve ser inteiro entre 0 e 3650 dias.')
    return dias


def validar_data_realizada(valor):
    if not isinstance(valor, date) or isinstance(valor, datetime) or valor > timezone.localdate():
        raise ValidationError('Informe data realizada válida, não futura.')
    return valor


def validar_responsavel(usuario):
    if not getattr(usuario, 'is_authenticated', False) or not usuario.is_active or not usuario.pk:
        raise ValidationError('Responsável inválido ou inativo.')


def validar_forrageira(*, forrageira, propriedade):
    if forrageira is not None and (not forrageira.ativo or forrageira.cliente_id != propriedade.cliente_id):
        raise ValidationError('Forrageira inativa ou de outro cliente.')


def validar_area_operacional(*, pasto, piquete=None, ocupacao=False):
    if not pasto.pk or not pasto.ativo or not pasto.propriedade.ativa or not pasto.propriedade.cliente.ativo:
        raise ValidationError('Área ou contexto inativo.')
    if piquete is not None and (not piquete.pk or not piquete.ativo or piquete.pasto_id != pasto.pk):
        raise ValidationError('Piquete incompatível ou inativo.')
    if ocupacao and ((pasto.modo == Pasto.Modo.SUBDIVIDIDO) != (piquete is not None)):
        raise ValidationError('Destino incompatível com o modo do pasto.')


def validar_subdivisao(*, pasto, area_hectares, piquete_id=None):
    area = validar_area(area_hectares)
    validar_area_operacional(pasto=pasto)
    if pasto.modo != Pasto.Modo.SUBDIVIDIDO:
        raise ValidationError('Pasto deve estar subdividido.')
    qs = pasto.piquetes.filter(ativo=True)
    if piquete_id is not None:
        if not pasto.piquetes.filter(pk=piquete_id).exists():
            raise ValidationError('Piquete de outro pasto.')
        qs = qs.exclude(pk=piquete_id)
    total = qs.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
    if total + area > pasto.area_hectares:
        raise ValidationError('Área excede o saldo do pasto.')
    return pasto.area_hectares - total - area


def validar_entrada(ocupacao):
    if ocupacao.pk or ocupacao.data_saida is not None or ocupacao.responsavel_saida_id is not None:
        raise ValidationError('Entrada deve ser uma nova ocupação aberta.')
    validar_data_realizada(ocupacao.data_entrada)
    validar_responsavel(ocupacao.responsavel)
    validar_area_operacional(pasto=ocupacao.pasto, piquete=ocupacao.piquete, ocupacao=True)
    if not ocupacao.lote.ativo or ocupacao.lote.propriedade_id != ocupacao.pasto.propriedade_id:
        raise ValidationError('Lote inativo ou de outra propriedade.')
    ocupacao.full_clean()


def validar_saida(*, ocupacao, data_saida, responsavel):
    validar_data_realizada(data_saida)
    validar_responsavel(responsavel)
    if not ocupacao.pk or not OcupacaoPastagem.objects.filter(pk=ocupacao.pk,data_saida__isnull=True).exists():
        raise ValidationError('Ocupação inexistente ou encerrada.')
    if data_saida < ocupacao.data_entrada:
        raise ValidationError('Saída anterior à entrada.')
    # Não exigir área/lote ativo para permitir encerramento de pendências.


def validar_avaliacao(registro):
    validar_area_operacional(pasto=registro.pasto, piquete=registro.piquete)
    validar_responsavel(registro.responsavel)
    validar_data_realizada(registro.data_avaliacao)
    validar_decimal(registro.altura_cm, opcional=True, campo='Altura')
    validar_decimal(registro.massa_seca_kg_ha, opcional=True, permitir_zero=True, campo='Massa seca')
    registro.full_clean()


def validar_manejo(registro):
    validar_area_operacional(pasto=registro.pasto, piquete=registro.piquete)
    validar_responsavel(registro.responsavel)
    validar_data_realizada(registro.data_manejo)
    registro.full_clean()


def calcular_lotacao(*, area_hectares, capacidade_ua_ha, pesos):
    """Pesos (kg) de animais distintos previamente autorizados; None = desconhecido.
    Sem consulta ao banco: não concede acesso a pesagens nem certifica completude.
    """
    area = validar_area(area_hectares)
    cap = validar_capacidade(capacidade_ua_ha)
    total = Decimal('0')
    quantidade = desconhecidos = 0
    for peso in pesos:
        quantidade += 1
        if peso is None:
            desconhecidos += 1
            continue
        valor = validar_decimal(peso, campo='Peso')
        total += calcular_unidade_animal(valor)
    capacidade = area * cap if cap is not None else None
    completa = desconhecidos == 0
    utilizacao = total / capacidade * 100 if capacidade is not None and completa else None
    return dict(quantidade_animais=quantidade, pesos_desconhecidos=desconhecidos,
        ua_conhecida=total, ua_total=total if completa else None,
        lotacao_ua_ha=total / area if completa else None,
        capacidade_ua=capacidade, utilizacao_percentual=utilizacao,
        acima_capacidade=(total > capacidade if capacidade is not None and (completa or total > capacidade) else None),
        completa=completa)


def avaliar_descanso(*, pasto, piquete=None, data_referencia=None):
    """Situação administrativa na data atual; pressupõe área previamente autorizada."""
    hoje = timezone.localdate()
    ref = hoje if data_referencia is None else validar_data_realizada(data_referencia)
    if ref != hoje:
        raise ValidationError('Descanso usa a configuração atual; referência histórica não suportada.')
    if piquete is not None and piquete.pasto_id != pasto.pk:
        raise ValidationError('Piquete de outro pasto.')
    if not pasto.ativo or (piquete is not None and not piquete.ativo) or not pasto.propriedade.ativa or not pasto.propriedade.cliente.ativo:
        return dict(situacao='inativa', ultima_saida=None, dias_descanso=None, previsao=None)
    validar_area_operacional(pasto=pasto, piquete=piquete, ocupacao=True)
    area = piquete or pasto
    dias = validar_descanso(area.descanso_previsto_dias)
    qs = OcupacaoPastagem.objects.filter(pasto=pasto, data_entrada__lte=ref)
    # Ocupações diretas antigas também podem ter afetado o piquete; não inferir prontidão.
    qs = qs.filter(Q(piquete=piquete)|Q(piquete__isnull=True)) if piquete else qs
    if qs.filter(Q(data_saida__isnull=True)|Q(data_saida__gt=ref)).exists():
        return dict(situacao='ocupada', ultima_saida=None, dias_descanso=None, previsao=None)
    ultima = qs.filter(data_saida__lte=ref).order_by('-data_saida').values_list('data_saida',flat=True).first()
    if ultima is None or dias is None:
        return dict(situacao='indeterminada', ultima_saida=ultima, dias_descanso=(ref-ultima).days if ultima else None, previsao=None)
    previsao = ultima + timedelta(days=dias)
    return dict(situacao='descanso' if ref < previsao else 'descanso_previsto_cumprido', ultima_saida=ultima, dias_descanso=(ref-ultima).days, previsao=previsao)
