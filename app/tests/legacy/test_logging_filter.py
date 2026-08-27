import logging

from icon_library.bootstrap import SuccessfulAssetRequestFilter


def make_record(message):
    return logging.LogRecord("werkzeug", logging.INFO, "", 0, message, None, None)


def test_keeps_normal_success_requests():
    flt = SuccessfulAssetRequestFilter()
    assert flt.filter(make_record('127.0.0.1 - - "GET /api/health HTTP/1.1" 200 -')) is True


def test_quiets_external_link_success_requests():
    flt = SuccessfulAssetRequestFilter()
    assert flt.filter(make_record('"GET /I_82bd10ef HTTP/1.1" 200 -')) is False
    assert flt.filter(make_record('"GET /u/docker.svg HTTP/1.1" 200 -')) is False
    assert flt.filter(make_record('"GET /l/L_a13f9c42/brands/docker.svg HTTP/1.1" 200 -')) is False


def test_keeps_failed_requests():
    flt = SuccessfulAssetRequestFilter()
    assert flt.filter(make_record('"GET /I_82bd10ef HTTP/1.1" 404 -')) is True
    assert flt.filter(make_record('"GET /l/L_a13f9c42/a.svg HTTP/1.1" 500 -')) is True
