from django.middleware.gzip import GZipMiddleware


class Compress(GZipMiddleware):
    """Zips pages and API replies. Pictures are small already, so they are left alone."""

    def process_response(self, request, response):
        if response.get('Content-Type', '').startswith(('image/', 'audio/', 'video/')):
            return response
        return super().process_response(request, response)
