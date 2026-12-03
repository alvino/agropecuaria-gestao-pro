from .models import OcorrenciaSanitaria, TratamentoSanitario, AgendamentoSanitario

LIMITE_ANIMAIS_OPERACAO = 500
MAX_CARENCIA_DIAS = 36500
TRANSICOES_OCORRENCIA = {'aberta': ('resolvida', 'cancelada'), 'resolvida': (), 'cancelada': ()}
TRANSICOES_TRATAMENTO = {'em_andamento': ('concluido', 'cancelado'), 'concluido': (), 'cancelado': ()}
TRANSICOES_AGENDAMENTO = {'pendente': ('realizado', 'cancelado'), 'realizado': (), 'cancelado': ()}
