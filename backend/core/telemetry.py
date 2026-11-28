import json
import logging
from time import monotonic

from prometheus_client import Counter


requests = Counter(
    'fieldbook_http_requests', 'Completed Fieldbook API requests excluding readiness checks.',
    ['method', 'view', 'status'],
)
access_log = logging.getLogger('fieldbook.requests')
http_methods = {'GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'}


def observe_api(get_response):
    def middleware(request):
        start = monotonic()
        response = get_response(request)
        if request.path.startswith('/api/') and request.path != '/api/health/':
            match = request.resolver_match
            view = match.view_name if match else 'unmatched'
            method = request.method if request.method in http_methods else 'OTHER'
            requests.labels(method, view, str(response.status_code)).inc()
            access_log.info(json.dumps({
                'event': 'api_request', 'method': method, 'view': view,
                'status': response.status_code, 'duration_ms': round((monotonic() - start) * 1000),
            }))
        return response

    return middleware
