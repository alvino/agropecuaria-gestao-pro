TITULOS = {'estoque':'Estoque e suplementação','comercial':'Compras e vendas','financeiro':'Financeiro consolidado'}
PERMISSOES = {
    'estoque': ('lotes.view_lote','animais.view_animal', *('estoque.view_'+m for m in ('produto','categoria','unidade','almoxarifado','saldo','movimento'))),
    'comercial': tuple('compras_vendas.view_'+m for m in ('pessoacomercial','compra','venda','itemcompraanimal','itemcomprainsumo','itemvendaanimal','itemvendainsumo','despesacomercial','despesavenda')),
    'financeiro': tuple('financeiro.view_'+m for m in ('titulofinanceiro','liquidacaofinanceira','transferenciafinanceira','contafinanceira','centrocusto','planoconta','rateiocentrocusto')),
}
