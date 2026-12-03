from .models import AgendamentoSanitario
from .agendamentos_forms import AgendamentoSanitarioForm
from .filtros_forms import FiltroAgendamentosForm
from .selectors import listar_agendamentos
from .views import consulta, formulario, detalhe
from .transicoes_forms import ReagendamentoSanitarioForm, RealizacaoAgendamentoForm, CancelamentoAgendamentoForm
reagendar = formulario(modelo=AgendamentoSanitario, classe=ReagendamentoSanitarioForm, titulo='Reagendar', destino='sanidade:agendamentos', acao="change", chave='registro_id')
realizar = formulario(modelo=AgendamentoSanitario, classe=RealizacaoAgendamentoForm, titulo='Realizar', destino='sanidade:agendamentos', acao="change", chave='registro_id')
cancelar = formulario(modelo=AgendamentoSanitario, classe=CancelamentoAgendamentoForm, titulo='Cancelar', destino='sanidade:agendamentos', acao="change", chave='registro_id')
lista = consulta(modelo=AgendamentoSanitario, classe=FiltroAgendamentosForm, seletor=listar_agendamentos, titulo='Agendamentos sanitários', tipo='agendamento', novo="sanidade:agendamento_novo", detalhe="sanidade:agendamento_detalhe")
novo = formulario(modelo=AgendamentoSanitario, classe=AgendamentoSanitarioForm, titulo='Novo registro - Agendamentos sanitários', destino='sanidade:agendamentos')
consultar = detalhe(modelo=AgendamentoSanitario, titulo='Agendamentos sanitários', tipo='agendamento', destino='sanidade:agendamentos', acoes=[('Reagendar', "sanidade:agendamento_reagendar", lambda o: o.situacao == "pendente"), ('Realizar', "sanidade:agendamento_realizar", lambda o: o.situacao == "pendente"), ('Cancelar', "sanidade:agendamento_cancelar", lambda o: o.situacao == "pendente")])
