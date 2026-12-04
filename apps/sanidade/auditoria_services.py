"""Auditoria administrativa somente leitura; não é um seletor para usuários web."""
from itertools import groupby
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db.models import Count
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade
from .models import (ProdutoSanitario, OcorrenciaSanitaria, TratamentoSanitario,
                     AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario)
from .constants import LIMITE_ANIMAIS_OPERACAO
from .validators import validar_carencia, calcular_previsao_carencia


def auditar_sanidade(*, cliente_id=None, propriedade_id=None, limite=20):
    """Conta achados por regra; exemplos limitados; nenhuma gravação.

    Inclui contextos inativos e histórico de animais transferidos. Acesso exclusivo
    de administradores do servidor. Execute sem gravações concorrentes para obter
    uma visão consistente; não certifica completude nem liberação sanitária.
    """
    for nome, valor in [('cliente_id', cliente_id), ('propriedade_id', propriedade_id), ('limite', limite)]:
        if valor is None and nome != 'limite':
            continue
        if type(valor) is not int or not 1 <= valor <= 9223372036854775807:
            raise ValidationError(f'{nome} inválido.')
    if limite > 1000:
        raise ValidationError('Limite máximo de exemplos: 1000.')
    if cliente_id is not None and not Cliente.objects.filter(pk=cliente_id).exists():
        raise ValidationError('Cliente inexistente.')
    if propriedade_id is not None:
        p = Propriedade.objects.filter(pk=propriedade_id).values('cliente_id').first()
        if p is None or (cliente_id is not None and p['cliente_id'] != cliente_id):
            raise ValidationError('Propriedade inexistente ou incompatível com o cliente.')
        cliente_id = p['cliente_id']
    achados = {}
    totais = {}
    hoje = timezone.localdate()

    def registrar(codigo, descricao, pk, nivel='erro'):
        item = achados.setdefault(codigo, dict(codigo=codigo, descricao=descricao, nivel=nivel, total=0, exemplos=[]))
        item['total'] += 1
        if len(item['exemplos']) < limite:
            item['exemplos'].append(str(pk))

    def qs(modelo):
        registros = modelo.objects.all()
        if modelo == ProdutoSanitario:
            if cliente_id is not None:
                registros = registros.filter(cliente_id=cliente_id)
        else:
            if cliente_id is not None:
                registros = registros.filter(propriedade__cliente_id=cliente_id)
            if propriedade_id is not None:
                registros = registros.filter(propriedade_id=propriedade_id)
        return registros.order_by('pk')

    modelos = (ProdutoSanitario, OcorrenciaSanitaria, TratamentoSanitario,
               AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario)
    for modelo in modelos:
        nome = modelo._meta.model_name
        registros = qs(modelo)
        totais[nome] = registros.count()
        for obj in registros.iterator(chunk_size=500):
            # full_clean em objetos persistidos: não aplica condições de criação.
            # Não chamar validar_aplicacao: rejeitaria históricos legítimos de
            # animais vendidos e produtos inativos.
            try:
                obj.full_clean()
            except (ValidationError, ObjectDoesNotExist, OverflowError):
                registrar(nome + '_modelo', 'Registro incompatível com validações do modelo.', obj.pk)
                continue
            if isinstance(obj, ProdutoSanitario):
                continue
            if obj.animal.propriedade_id != obj.propriedade_id:
                registrar(nome + '_historico', 'Animal atualmente em outra propriedade; conferir histórico de movimentação.', obj.pk, 'alerta')
            if isinstance(obj, OcorrenciaSanitaria) and obj.situacao != 'aberta':
                if obj.tratamentos.filter(situacao='em_andamento').exists():
                    registrar('ocorrencia_tratamento_aberto', 'Ocorrência encerrada com tratamento em andamento.', obj.pk)
                if obj.data_encerramento and obj.tratamentos.filter(data_fim__gt=obj.data_encerramento).exists():
                    registrar('ocorrencia_fim_tratamento', 'Tratamento encerrado após a ocorrência.', obj.pk)
            if isinstance(obj, TratamentoSanitario) and obj.situacao != 'em_andamento':
                if obj.agendamentos.filter(situacao='pendente').exists():
                    registrar('tratamento_agenda_pendente', 'Tratamento encerrado com agendamento pendente.', obj.pk)
            if isinstance(obj, AplicacaoSanitaria):
                for finalidade in ('abate', 'leite'):
                    dias = getattr(obj, f'carencia_{finalidade}_dias')
                    if dias is None:
                        registrar('carencia_' + finalidade + '_desconhecida', 'Carência não informada.', obj.pk, 'alerta')
                    else:
                        try:
                            validar_carencia(dias)
                            calcular_previsao_carencia(obj.data_aplicacao, dias)
                        except (ValidationError, OverflowError, TypeError):
                            registrar('carencia_' + finalidade + '_invalida', 'Prazo ou previsão inválida.', obj.pk)
                if obj.produto.tipo in ('vermifugo', 'antiparasitario') and not obj.finalidade:
                    registrar('parasita_finalidade_ausente', 'Finalidade parasitária não informada (pode ser registro legado).', obj.pk, 'alerta')
            if isinstance(obj, AgendamentoSanitario) and obj.situacao == 'pendente' and obj.data_prevista < hoje:
                registrar('agenda_atrasada', 'Agendamento pendente com data vencida.', obj.pk, 'alerta')

    a = qs(AplicacaoSanitaria)
    campos = ('animal_id','propriedade_id','produto_id','data_aplicacao','partida','dose','unidade','via')
    duplicados = a.order_by().values(*campos).annotate(n=Count('pk')).filter(n__gt=1)
    for grupo in duplicados.iterator(chunk_size=500):
        filtro = {k: grupo[k] for k in campos}
        pk = a.filter(**filtro).values_list('pk', flat=True).first()
        registrar('aplicacao_possivel_duplicidade', 'Grupo de aplicações equivalentes; repetição pode ter sido justificada.', pk, 'alerta')

    # Examina o grupo UUID integral, mesmo se o filtro administrativo selecionar
    # somente uma de suas propriedades. Exemplos são UUIDs, não dados pessoais.
    uuids = a.exclude(operacao_coletiva__isnull=True).order_by().values('operacao_coletiva').distinct()
    campos_coletivos = ('propriedade_id','produto_id','responsavel_id','data_aplicacao',
        'dose','unidade','via','partida','validade_produto','carencia_abate_dias',
        'carencia_leite_dias','lote_origem_id','finalidade','medico_veterinario','observacoes')
    linhas = AplicacaoSanitaria.objects.filter(operacao_coletiva__in=uuids).order_by('operacao_coletiva','pk').values('operacao_coletiva','animal_id','tratamento_id',*campos_coletivos)
    for uuid, grupo in groupby(linhas.iterator(chunk_size=500), key=lambda r:r['operacao_coletiva']):
        primeiro = None
        animais = set()
        n = 0
        inconsistente = repetido = tratamento = False
        for r in grupo:
            n += 1
            assinatura = tuple(r[c] for c in campos_coletivos)
            if primeiro is None:
                primeiro = assinatura
            inconsistente |= assinatura != primeiro
            repetido |= r['animal_id'] in animais
            animais.add(r['animal_id'])
            tratamento |= r['tratamento_id'] is not None
        if inconsistente:
            registrar('coletivo_dados_divergentes', 'UUID com dados de aplicação divergentes.', uuid)
        if repetido:
            registrar('coletivo_animal_repetido', 'UUID com animal repetido.', uuid)
        if n > LIMITE_ANIMAIS_OPERACAO:
            registrar('coletivo_limite', 'UUID excede o limite de animais.', uuid)
        if tratamento:
            registrar('coletivo_tratamento', 'Operação coletiva vinculada a tratamento individual.', uuid)
    itens = sorted(achados.values(), key=lambda r:(r['nivel'] != 'erro',r['codigo']))
    return dict(totais=totais, achados=itens, erros=sum(i['total'] for i in itens if i['nivel']=='erro'), alertas=sum(i['total'] for i in itens if i['nivel']=='alerta'), historico_completo=False)
