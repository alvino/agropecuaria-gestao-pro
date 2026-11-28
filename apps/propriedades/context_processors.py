def contexto_ativo(request):

    contexto = getattr(

        request,

        "contexto_ativo",

        None,

    )

    return {

        "contexto_ativo": contexto,

    }