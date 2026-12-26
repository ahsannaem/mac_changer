import pytest
import httpx

from router_lab_manager.transports.http import AuthenticationUnconfirmed, ManagementHttp, UnsafeManagementURL


def test_same_host_only():
    with ManagementHttp() as session:
        assert session._url("/login") == "http://192.168.1.1/login"
        with pytest.raises(UnsafeManagementURL):
            session._url("http://example.com/login")


def test_hidden_form_fields():
    html = '<form><input name="csrf" type="hidden" value="abc"><input name="password" type="password"></form>'
    assert ManagementHttp.hidden_fields(html) == {"csrf": "abc"}


def test_login_submits_observed_form_and_verifies_protected_page():
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path == "/login" and request.method == "GET":
            return httpx.Response(200, text='<form method="post" action="/session"><input type="hidden" name="csrf" value="token"><input name="user"><input type="password" name="pass"></form>')
        if request.url.path == "/private" and len([r for r in requests if r.url.path == "/session"]) == 0:
            return httpx.Response(302, headers={"location": "/login"})
        if request.url.path == "/session":
            return httpx.Response(302, headers={"location": "/private"})
        return httpx.Response(200, text="authenticated device page")

    with ManagementHttp() as session:
        session.client.close()
        session.client = httpx.Client(transport=httpx.MockTransport(respond), follow_redirects=False, trust_env=False)
        result = session.login("/login", username_field="user", password_field="pass", username="alice", password="secret", protected_page="/private", authenticated_marker="authenticated device page")
    assert result.status_code == 200
    assert [request.url.path for request in requests] == ["/login", "/private", "/session", "/private"]
    assert dict(httpx.QueryParams(requests[2].content.decode())) == {"csrf": "token", "user": "alice", "pass": "secret"}


def test_login_rejects_off_host_form_action_before_post():
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, text='<form method="post" action="http://evil.example/"><input name="user"><input type="password" name="pass"></form>')

    with ManagementHttp() as session:
        session.client.close()
        session.client = httpx.Client(transport=httpx.MockTransport(respond), trust_env=False)
        with pytest.raises(UnsafeManagementURL):
            session.login("/login", username_field="user", password_field="pass", username="a", password="b", protected_page="/private", authenticated_marker="yes")
    assert len(requests) == 1


def test_login_requires_protected_page_evidence():
    def respond(request):
        if request.method == "GET" and request.url.path == "/login":
            return httpx.Response(200, text='<form method="post" action="/session"><input name="user"><input type="password" name="pass"></form>')
        return httpx.Response(200, text="login page")

    with ManagementHttp() as session:
        session.client.close()
        session.client = httpx.Client(transport=httpx.MockTransport(respond), trust_env=False)
        with pytest.raises(AuthenticationUnconfirmed):
            session.login("/login", username_field="user", password_field="pass", username="a", password="b", protected_page="/private", authenticated_marker="device settings")


def test_login_rejects_marker_visible_before_login():
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path == "/login":
            return httpx.Response(200, text='<form method="post" action="/session"><input name="user"><input type="password" name="pass"></form>')
        return httpx.Response(200, text="device settings")

    with ManagementHttp() as session:
        session.client.close()
        session.client = httpx.Client(transport=httpx.MockTransport(respond), trust_env=False)
        with pytest.raises(AuthenticationUnconfirmed, match="before login"):
            session.login("/login", username_field="user", password_field="pass", username="a", password="b", protected_page="/private", authenticated_marker="device settings")
    assert [request.url.path for request in requests] == ["/login", "/private"]
