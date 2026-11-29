
from django.core.validators import RegexValidator


validar_identificacao = RegexValidator(
    regex=r"\A[A-Za-z0-9._/-]+\Z",
    message=(
        "Utilize somente letras, números, "
        "pontos, hífens, barras ou sublinhados."
    ),
)


validar_brinco_visual = RegexValidator(
    regex=r"\A[A-Za-z0-9._/-]+\Z",
    message=(
        "Informe um número de brinco visual válido."
    ),
)


validar_brinco_eletronico = RegexValidator(
    regex=r"\A[0-9]{15}\Z",
    message=(
        "O brinco eletrônico deve possuir "
        "15 dígitos numéricos."
    ),
)


validar_sisbov = RegexValidator(
    regex=r"\A[0-9]{15}\Z",
    message=(
        "O número SISBOV deve possuir "
        "15 dígitos numéricos."
    ),
)
