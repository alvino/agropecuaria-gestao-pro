"""Corrige datas efetivas de inclusão mediante confirmação administrativa."""
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.reproducao.models import (
    ProtocoloIATF, AnimalProtocoloIATF, ExecucaoEtapaIATF, InseminacaoIATF,
)


class Command(BaseCommand):
    help = "Consulta ou corrige datas de inclusão IATF; simulação por padrão."

    def add_arguments(self, parser):
        parser.add_argument("--protocolo", type=int)
        parser.add_argument("--listar", action="store_true")
        parser.add_argument("--participantes", nargs="+", type=int)
        parser.add_argument("--todos", action="store_true")
        parser.add_argument("--data", type=date.fromisoformat)
        parser.add_argument("--justificativa")
        parser.add_argument("--aplicar", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["listar"]:
            if opts["aplicar"]:
                raise CommandError("--listar não permite gravação.")
            for p in ProtocoloIATF.objects.order_by("pk"):
                self.stdout.write(
                    f"Protocolo {p.pk} | {p.nome} | propriedade {p.propriedade_id} "
                    f"| início {p.data_inicio} | {p.situacao}"
                )
            return
        if not opts["protocolo"]:
            raise CommandError("Informe --protocolo ID ou --listar.")
        p = ProtocoloIATF.objects.select_for_update().filter(pk=opts["protocolo"]).first()
        if p is None:
            raise CommandError("Protocolo inexistente.")
        qs = AnimalProtocoloIATF.objects.select_for_update().filter(protocolo=p)
        ids = opts["participantes"]
        if ids and opts["todos"]:
            raise CommandError("Escolha --participantes ou --todos, não ambos.")
        if ids:
            qs = qs.filter(pk__in=ids)
        participantes = list(qs.order_by("pk"))
        if ids and len(participantes) != len(set(ids)):
            raise CommandError("Há participantes que não pertencem ao protocolo.")
        self.stdout.write(f"Protocolo {p.pk} | {p.nome} | início {p.data_inicio}")
        nova = opts["data"]
        if nova is None:
            if opts["aplicar"]:
                raise CommandError("Informe --data.")
            for item in participantes:
                self.stdout.write(f"ID {item.pk} | brinco {item.animal.identificacao} | inclusão {item.data_inclusao}")
            return
        if not (ids or opts["todos"]):
            raise CommandError("Selecione explicitamente --participantes ou --todos.")
        if not participantes:
            raise CommandError("Nenhum participante selecionado.")
        if p.situacao not in (ProtocoloIATF.Situacao.PLANEJADO, ProtocoloIATF.Situacao.EM_ANDAMENTO):
            raise CommandError("Correção restrita a protocolos planejados ou em andamento.")
        if nova > timezone.localdate():
            raise CommandError("A data não pode ser futura.")
        justificativa = (opts["justificativa"] or "").strip()
        if opts["aplicar"] and not justificativa:
            raise CommandError("Informe --justificativa para aplicar.")
        alterados = 0
        for item in participantes:
            antiga = item.data_inclusao
            if antiga == nova:
                continue
            if nova > antiga:
                raise CommandError(f"Participante {item.pk}: a rotina só antecipa datas de inclusão.")
            if item.situacao not in (AnimalProtocoloIATF.Situacao.SELECIONADA, AnimalProtocoloIATF.Situacao.EM_PROTOCOLO):
                raise CommandError(f"Participante {item.pk}: situação incompatível.")
            if item.execucoes.exclude(situacao=ExecucaoEtapaIATF.Situacao.PENDENTE).exists() or InseminacaoIATF.objects.filter(participante=item).exists():
                raise CommandError(f"Participante {item.pk}: possui histórico operacional.")
            self.stdout.write(f"ID {item.pk} | brinco {item.animal.identificacao} | {antiga} -> {nova}")
            if opts["aplicar"]:
                item.data_inclusao = nova
                registro = f"{timezone.now().isoformat()} - manutenção administrativa IATF: inclusão {antiga} -> {nova}. Justificativa: {justificativa}"
                item.observacoes = "\n".join(filter(None, [item.observacoes, registro]))
                try:
                    item.full_clean()
                    item.save(update_fields=["data_inclusao", "observacoes", "atualizado_em"])
                except ValidationError as exc:
                    raise CommandError(str(exc)) from exc
            alterados += 1
        self.stdout.write(self.style.SUCCESS(
            f"{'Aplicados' if opts['aplicar'] else 'Simulação; seriam alterados'}: {alterados} participante(s)."
        ))
