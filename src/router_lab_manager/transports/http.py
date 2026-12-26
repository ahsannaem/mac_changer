"""Bounded, same-host HTTP session for a verified management flow.

Login endpoint and form field names must come from observation, not guesses.
Credentials live only in the caller and request memory; this module never logs them.
"""

from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup


class UnsafeManagementURL(ValueError):
    pass


class AuthenticationUnconfirmed(RuntimeError):
    """The supplied protected page did not confirm an authenticated session."""


class ManagementHttp:
    def __init__(self, target: str = "192.168.1.1", *, timeout: float = 5.0):
        if target != "192.168.1.1":
            raise ValueError("Only the authorized target 192.168.1.1 is supported")
        self.origin = f"http://{target}"
        self.client = httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False)

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def _url(self, path: str) -> str:
        url = urljoin(self.origin + "/", path)
        parts = urlsplit(url)
        if parts.scheme != "http" or parts.netloc != "192.168.1.1" or parts.username or parts.password:
            raise UnsafeManagementURL("Management requests must remain on the authorized HTTP target")
        return url

    def get(self, path: str) -> httpx.Response:
        return self.client.get(self._url(path))

    def post(self, path: str, data: dict[str, str]) -> httpx.Response:
        return self.client.post(self._url(path), data=data)

    def login(
        self,
        login_page: str,
        *,
        username_field: str,
        password_field: str,
        username: str,
        password: str,
        protected_page: str,
        authenticated_marker: str,
        form_index: int = 0,
    ) -> httpx.Response:
        """Submit an observed form and confirm access to an observed protected page.

        Field names, paths and the marker must be obtained from the device owner.
        A redirect or a successful login POST alone never proves authentication.
        """
        page = self.get(login_page)
        page.raise_for_status()
        forms = BeautifulSoup(page.text, "html.parser").find_all("form")
        if form_index < 0 or form_index >= len(forms):
            raise ValueError("Observed login form was not found")
        form = forms[form_index]
        if form.get("method", "get").lower() != "post":
            raise ValueError("Login form must use POST")
        inputs = {field.get("name"): field for field in form.find_all("input") if field.get("name")}
        if username_field == password_field or username_field not in inputs or password_field not in inputs:
            raise ValueError("Observed credential fields were not found")
        if inputs[password_field].get("type", "").lower() != "password":
            raise ValueError("Observed password field is not a password input")
        if not authenticated_marker:
            raise ValueError("An authenticated page marker is required")
        action = form.get("action") or login_page
        submit_url = self._url(urljoin(str(page.url), action))
        baseline = self.get(protected_page)
        if baseline.status_code == 200 and authenticated_marker in baseline.text:
            raise AuthenticationUnconfirmed("Protected page marker is visible before login")
        data = self.hidden_fields(page.text, form_index)
        data.update({username_field: username, password_field: password})
        response = self.client.post(submit_url, data=data)
        if response.is_redirect or response.status_code >= 400:
            # The protected page is checked even after a same-host redirect.
            if response.status_code >= 400:
                raise AuthenticationUnconfirmed("Login submission failed")
            location = response.headers.get("location", "")
            self._url(urljoin(str(response.url), location))
        verified = self.get(protected_page)
        if verified.status_code != 200 or authenticated_marker not in verified.text:
            raise AuthenticationUnconfirmed("Protected page did not confirm authentication")
        return verified

    @staticmethod
    def hidden_fields(html: str, form_index: int = 0) -> dict[str, str]:
        forms = BeautifulSoup(html, "html.parser").find_all("form")
        if form_index < 0 or form_index >= len(forms):
            raise ValueError("Observed login form was not found")
        return {
            field["name"]: field.get("value", "")
            for field in forms[form_index].find_all("input")
            if field.get("type", "").lower() == "hidden" and field.get("name")
        }
