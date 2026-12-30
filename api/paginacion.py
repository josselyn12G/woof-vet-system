"""Las listas del API salen por páginas (?pagina=2&por_pagina=50)."""
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class Paginacion(PageNumberPagination):
    """
    Veinte resultados por página, cien como máximo. Se devuelve el número de página y no una URL: la web pide el
    API a través de su propio dominio y la dirección de Django no le serviría.
    """
    page_size = 20
    max_page_size = 100
    page_query_param = 'pagina'
    page_size_query_param = 'por_pagina'

    def get_paginated_response(self, data):
        """{"total", "pagina", "paginas", "resultados"}."""
        return Response({
            'total': self.page.paginator.count,
            'pagina': self.page.number,
            'paginas': self.page.paginator.num_pages,
            'resultados': data,
        })

    def get_paginated_response_schema(self, schema):
        """La misma forma, para Swagger."""
        entero = {'type': 'integer', 'example': 1}
        return {
            'type': 'object',
            'required': ['total', 'pagina', 'paginas', 'resultados'],
            'properties': {'total': entero, 'pagina': entero, 'paginas': entero, 'resultados': schema},
        }
