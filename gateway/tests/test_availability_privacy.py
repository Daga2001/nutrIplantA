"""No raw username query in normal upstream/access logs."""
import logging

import httpx
from uvicorn.logging import AccessFormatter

from app.availability_privacy import AvailabilityLogFilter, configure_availability_log_privacy


def test_availability_candidates_redacted_from_access_and_client_logs(caplog):
    configure_availability_log_privacy()
    caplog.set_level(logging.INFO)
    for logger in ('uvicorn.access','httpx'):
        logging.getLogger(logger).info('GET http://local/api/v1/auth/usernames/availability?username=Private.Name HTTP/1.1 200')
    assert 'Private.Name' not in caplog.text
    assert '/api/v1/auth/usernames/availability' in caplog.text


def test_structured_uvicorn_access_record_preserves_formatter_arguments():
    record = logging.LogRecord('uvicorn.access', logging.INFO, __file__, 1,
        '%s - "%s %s HTTP/%s" %d',
        ('127.0.0.1:1234', 'GET', '/api/v1/auth/usernames/availability?username=Private.Name', '1.1', 200), None)
    assert AvailabilityLogFilter().filter(record)
    output = AccessFormatter('%(client_addr)s - "%(request_line)s" %(status_code)s', use_colors=False).format(record)
    assert 'Private.Name' not in output
    assert '/api/v1/auth/usernames/availability HTTP/1.1' in output
    assert output.endswith('200 OK')
    assert isinstance(record.args, tuple) and len(record.args) == 5


def test_httpx_url_object_is_redacted_before_normal_formatting():
    record = logging.LogRecord('httpx', logging.INFO, __file__, 1, 'HTTP Request: %s %s',
        ('GET', httpx.URL('http://local/api/v1/auth/usernames/availability?username=Private.Name')), None)
    AvailabilityLogFilter().filter(record)
    assert record.getMessage() == 'HTTP Request: GET http://local/api/v1/auth/usernames/availability'


def test_unrelated_structured_access_record_is_unchanged():
    args = ('127.0.0.1:1234', 'POST', '/api/v1/auth/register', '1.1', 201)
    record = logging.LogRecord('uvicorn.access', logging.INFO, __file__, 1,
        '%s - "%s %s HTTP/%s" %d', args, None)
    AvailabilityLogFilter().filter(record)
    assert record.args == args
