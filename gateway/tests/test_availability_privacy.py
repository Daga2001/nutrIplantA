"""No raw username query in normal upstream/access logs."""
import logging


def test_availability_candidates_redacted_from_access_and_client_logs(caplog):
    caplog.set_level(logging.INFO)
    for logger in ('uvicorn.access','httpx'):
        logging.getLogger(logger).info('GET http://local/api/v1/auth/usernames/availability?username=Private.Name HTTP/1.1 200')
    assert 'Private.Name' not in caplog.text
    assert '/api/v1/auth/usernames/availability' in caplog.text
