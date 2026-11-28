from .contexto import obter_contexto_ativo


class ContextoAtivoMiddleware:

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        request.contexto_ativo = (
            obter_contexto_ativo(request)
        )

        return self.get_response(request)