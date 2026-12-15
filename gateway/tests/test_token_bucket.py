from app.registration_rate_limit import RegistrationRateLimiter
from app import registration_rate_limit


def test_route_bucket_refills_gradually_and_reports_time_to_next_token(monkeypatch):
    now=[0.0]
    monkeypatch.setattr(registration_rate_limit,'monotonic',lambda:now[0])
    limiter=RegistrationRateLimiter(limit=2,window=60)
    assert limiter.retry_after('peer')==0
    assert limiter.retry_after('peer')==0
    assert limiter.retry_after('peer')==30
    now[0]=15
    assert limiter.retry_after('peer')==15
    now[0]=30
    assert limiter.retry_after('peer')==0
    assert limiter.retry_after('peer')==30
