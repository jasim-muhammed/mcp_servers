import json
import logging
import os
import re

from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from connector_mssql import MSSQLConnector

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mssql-mcp")
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("azure.core").setLevel(logging.WARNING)
logging.getLogger("azure.monitor").setLevel(logging.WARNING)

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", os.getenv("WEBSITES_PORT", 8000)))
MCP_PATH = (os.getenv("MCP_PATH", "/mcp") or "/mcp").rstrip("/") or "/mcp"

mcp = FastMCP(
    "mssql-mcp",
    stateless_http=True,
    host=HOST,
    port=PORT,
    streamable_http_path=MCP_PATH,
)

try:
    connector = MSSQLConnector()
except Exception as e:
    logger.error(f"Failed to initialize connector: {e}")
    connector = None

class SQLValidator:
    @staticmethod
    def is_read_only_query(query: str) -> bool:
        clean_query = query.strip().upper()
        allowed = ["SELECT", "WITH", "DECLARE"]
        forbidden = ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "TRUNCATE", "EXEC"]
        
        if not any(clean_query.startswith(stmt) for stmt in allowed):
            return False
        if any(stmt in clean_query for stmt in forbidden):
            return False
        return not re.search(r";\s*\w+", clean_query)

sql_validator = SQLValidator()


def format_db_error(error: Exception) -> str:
    message = str(error)
    if "40613" in message:
        return (
            "Database error: Azure SQL database is temporarily unavailable. "
            "The server retried the connection and still could not connect."
        )
    return f"Database error: {message}"


def require_connector() -> MSSQLConnector:
    if not connector:
        raise RuntimeError(
            "Connector not initialized. Verify Azure App Service application settings for "
            "MSSQL_SERVER, MSSQL_DATABASE, MSSQL_USER, and MSSQL_PASSWORD."
        )
    return connector

@mcp.tool(name="list_resources")
def list_resources() -> list[dict]:
    """List available MSSQL table resources (Original Functionality)"""
    active_connector = require_connector()
    logger.info("Tool list_resources invoked")
    try:
        with active_connector.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'")
            tables = cursor.fetchall()
            logger.info("list_resources returning %s tables", len(tables))
            return [
                {
                    "uri": f"mssql://{table[0]}/data",
                    "name": f"Table: {table[0]}",
                    "mimeType": "application/json",
                    "description": f"Data in table {table[0]}",
                } for table in tables
            ]
    except Exception as e:
        logger.exception("Unable to list SQL resources")
        raise RuntimeError(format_db_error(e)) from e

@mcp.tool(name="read_table")
def read_table(table: str) -> str:
    """Read first 100 rows from a named table (Original Functionality)"""
    logger.info("Tool read_table invoked for table=%s", table)
    if not re.fullmatch(r"[A-Za-z0-9_]+", table):
        return "Error: Invalid table name"
    query = f"SELECT TOP 100 * FROM [{table}]"
    return execute_sql(query)

@mcp.tool(name="execute_sql")
def execute_sql(query: str) -> str:
    """Execute a READ-ONLY SQL query (Senior's JSON pattern + Original Validation)"""
    active_connector = require_connector()
    logger.info("Tool execute_sql invoked")
    logger.info("SQL query: %s", query)
    if not sql_validator.is_read_only_query(query):
        return "Error: Only SELECT queries are allowed"

    try:
        with active_connector.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            if cursor.description is None:
                logger.info("execute_sql returned no result set")
                return "[]"
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            logger.info("execute_sql returned %s rows", len(rows))
            
            # Formats as JSON (Senior's preference) or CSV (Original)
            # Returning JSON is generally safer for MCP clients
            data = [dict(zip(columns, row)) for row in rows]
            return json.dumps(data, indent=2, default=str)
    except Exception as e:
        logger.exception("SQL execution failed")
        return format_db_error(e)

if __name__ == "__main__":
    logger.info("Starting server on %s:%s%s", HOST, PORT, MCP_PATH)
    mcp.run(transport="streamable-http")
