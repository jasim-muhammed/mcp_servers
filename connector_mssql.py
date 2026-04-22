import logging
import os
import ssl
import time
from contextlib import contextmanager

import pytds
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

AZURE_SQL_TRANSIENT_ERRORS = {
    40197,
    40501,
    4060,
    40613,
    49918,
    49919,
    49920,
}


class MSSQLConnector:
    def __init__(self):
        self.server = os.getenv("MSSQL_SERVER") or os.getenv("MSSQL_SERV")
        self.user = os.getenv("MSSQL_USER")
        self.password = os.getenv("MSSQL_PASSWORD")
        self.database = os.getenv("MSSQL_DATABASE")
        self.port = int(os.getenv("MSSQL_PORT", 1433))
        self.login_timeout = int(os.getenv("MSSQL_LOGIN_TIMEOUT", 30))
        self.query_timeout = int(os.getenv("MSSQL_QUERY_TIMEOUT", 60))
        self.max_retries = int(os.getenv("MSSQL_MAX_RETRIES", 6))
        self.retry_delay_seconds = float(os.getenv("MSSQL_RETRY_DELAY_SECONDS", 5))

        if not all([self.server, self.user, self.password, self.database]):
            raise ValueError("Missing required MSSQL environment variables")

    @staticmethod
    def _default_cafile() -> str | None:
        env_cafile = os.getenv("MSSQL_CA_FILE")
        if env_cafile:
            return env_cafile

        candidates = [
            ssl.get_default_verify_paths().openssl_cafile,
            "/etc/ssl/certs/ca-certificates.crt",
            "/etc/ssl/cert.pem",
        ]
        for candidate in candidates:
            if candidate and os.path.exists(candidate):
                return candidate
        return None

    def _normalized_user(self) -> str:
        if "@" in self.user or not self.server.endswith(".database.windows.net"):
            return self.user
        server_name = self.server.split(".", 1)[0]
        return f"{self.user}@{server_name}"

    @staticmethod
    def _extract_error_code(error: Exception) -> int | None:
        for arg in getattr(error, "args", ()):
            if isinstance(arg, int):
                return arg
        return None

    @staticmethod
    def _is_transient_error(error: Exception) -> bool:
        code = MSSQLConnector._extract_error_code(error)
        return code in AZURE_SQL_TRANSIENT_ERRORS

    @contextmanager
    def get_connection(self):
        """Yield an Azure SQL connection with encryption and transient retry handling."""
        conn = None
        last_error = None
        cafile = self._default_cafile()

        if not cafile:
            raise RuntimeError(
                "Database connection failed: no CA bundle found for Azure SQL TLS. "
                "Set MSSQL_CA_FILE to a PEM bundle path."
            )

        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(
                    "Opening Azure SQL connection attempt %s/%s to %s/%s",
                    attempt,
                    self.max_retries,
                    self.server,
                    self.database,
                )
                conn = pytds.connect(
                    dsn=self.server,
                    database=self.database,
                    user=self._normalized_user(),
                    password=self.password,
                    port=self.port,
                    login_timeout=self.login_timeout,
                    timeout=self.query_timeout,
                    autocommit=True,
                    cafile=cafile,
                    enc_login_only=False,
                    validate_host=True,
                )
                yield conn
                return
            except Exception as error:
                last_error = error
                is_transient = self._is_transient_error(error)
                logger.exception(
                    "Azure SQL connection attempt %s failed (transient=%s): %s",
                    attempt,
                    is_transient,
                    error,
                )
                if attempt == self.max_retries or not is_transient:
                    break
                time.sleep(self.retry_delay_seconds * attempt)
            finally:
                if conn is not None:
                    conn.close()
                    conn = None

        raise RuntimeError(f"Database connection failed: {last_error}") from last_error
