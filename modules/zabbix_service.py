# modules/zabbix_servidce.py

import requests

from modules.exceptions import ZabbixAPIError


class ZabbixService:

    def __init__(self,url,token,timeout=60,verify_ssl=True,read_only=True):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.read_only = read_only

        self.version = None
        self.auth_mode = None

        self.endpoint = (
            self.url
            if self.url.endswith("/api_jsonrpc.php")
            else f"{self.url}/api_jsonrpc.php"
        )

        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json-rpc"})

    def get_version(self):

        if self.version is None:
            version = self.call(method="apiinfo.version",use_auth=False)

            try:
                version_parts = tuple(int(part)for part in version.split(".")[:2])
                if len(version_parts) != 2:
                    raise ValueError("Invalid version")
            except (ValueError, AttributeError, TypeError):
                raise ZabbixAPIError(code="INVALID_RESPONSE",message="Invalid Zabbix API version.")

            self.version = version
            self.auth_mode = ("bearer"
                if version_parts >= (6, 4)
                else "payload"
            )

        return self.version

    def handle_api_error(self, error):
        if not isinstance(error, dict):
            raise ZabbixAPIError(code="INVALID_RESPONSE",message="Invalid Zabbix API error response.")

        api_code = error.get("code")
        message = str(error.get("message", ""))
        data = str(error.get("data", ""))
        error_text = f"{message} {data}".lower()
        if any(text in error_text for text in ["token expired","token has expired","expired token"]):
            raise ZabbixAPIError(code="TOKEN_EXPIRED",message="Zabbix API token has expired.",api_code=api_code)

        if any(text in error_text for text in ["no permissions","permission denied","access denied","no permission"]):
            raise ZabbixAPIError(code="PERMISSION_DENIED",message="Insufficient Zabbix API permissions.",api_code=api_code)

        if any(text in error_text for text in [
            "not authorized",
            "not authorised",
            "invalid token",
            "invalid api token",
            "session terminated",
            "invalid authentication"
        ]):

            raise ZabbixAPIError(
                code="AUTH_INVALID",
                message="Zabbix API authentication failed.",
                api_code=api_code
            )

        raise ZabbixAPIError(
            code="API_ERROR",
            message=f"{message} ({data})",
            api_code=api_code
        )

    def call(self,method,params=None,use_auth=True):
        if self.read_only:
            allowed = (method.endswith(".get")or method == "apiinfo.version")

            if not allowed:
                raise ZabbixAPIError(code="METHOD_BLOCKED",message=f"Method blocked: {method}")

        if params is None:
            params = {}

        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": 1
        }

        headers = {}

        if use_auth:
            if not self.token:
                raise ZabbixAPIError(code="AUTH_INVALID",message="Zabbix API token is missing.")

            if self.auth_mode is None:
                self.get_version()

            if self.auth_mode == "bearer":
                headers["Authorization"] = (f"Bearer {self.token}")
            else:
                payload["auth"] = self.token

        try:
            response = self.session.post(
                self.endpoint,
                json=payload,
                headers=headers,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            response.raise_for_status()
        except requests.exceptions.Timeout as e:
            raise ZabbixAPIError(
                code="CONNECTION_TIMEOUT",
                message="Zabbix API connection timeout."
            ) from e
        except requests.exceptions.SSLError as e:
            raise ZabbixAPIError(
                code="SSL_ERROR",
                message="Zabbix API SSL validation failed."
            ) from e
        except requests.exceptions.HTTPError as e:
            status = (
                e.response.status_code
                if e.response is not None
                else None
            )

            if status == 401:
                raise ZabbixAPIError(
                    code="AUTH_INVALID",
                    message="HTTP authentication failed.",
                    api_code=status
                ) from e
            if status == 403:
                raise ZabbixAPIError(
                    code="PERMISSION_DENIED",
                    message="HTTP access denied.",
                    api_code=status
                ) from e
            raise ZabbixAPIError(
                code="HTTP_ERROR",
                message=f"Zabbix API HTTP error: {status}",
                api_code=status
            ) from e
        except requests.exceptions.RequestException as e:
            raise ZabbixAPIError(
                code="CONNECTION_ERROR",
                message="Unable to connect to Zabbix API."
            ) from e

        try:
            result = response.json()
        except ValueError as e:
            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Invalid Zabbix API JSON response."
            ) from e

        if not isinstance(result, dict):
            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Unexpected Zabbix API response."
            )

        if "error" in result:
            self.handle_api_error(result["error"])

        if "result" not in result:
            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Missing result in API response."
            )

        return result["result"]

    def close(self):
        self.session.close()
