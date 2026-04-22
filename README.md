# MSSQL MCP Server

A production-ready Model Context Protocol (MCP) server for secure, read-only access to Azure SQL Database. Enables AI agents and Copilot Studio to safely query structured enterprise data over HTTP.

[![Python](https://img.shields.io/badge/python-3.10+-blue)](https://www.python.org/downloads/)
[![Azure](https://img.shields.io/badge/cloud-Azure-0078D4?logo=microsoft-azure)](https://azure.microsoft.com/)

## Overview

This MCP server acts as a controlled data-access gateway between AI agents and Azure SQL Database. It provides a secure, stateless interface for:

- **Safe Data Discovery**: List available tables in your Azure SQL database
- **Read-Only Queries**: Execute SELECT queries with strict validation
- **Enterprise Security**: TLS encryption, no data modification allowed, full audit trail
- **Cloud Native**: Designed for Azure App Service with automatic retry handling

Perfect for enterprise AI scenarios where strong access controls and data governance are required.

## Key Features

✅ **Read-Only Access** - Block INSERT, UPDATE, DELETE, and schema modifications  
✅ **Query Validation** - Prevent multi-statement and unsafe SQL patterns  
✅ **TLS Encryption** - Secure database connectivity with certificate validation  
✅ **Transient Retry Logic** - Automatic recovery from temporary Azure SQL failures  
✅ **AI-First Design** - JSON responses optimized for AI agent consumption  
✅ **Zero Code Secrets** - All configuration via environment variables  
✅ **Stateless Architecture** - Cloud-ready and horizontally scalable  

## Architecture

```
┌─────────────┐
│  AI Agent   │ (e.g., Copilot Studio, MCP Client)
└──────┬──────┘
       │ HTTP
       ▼
┌──────────────────────┐
│  FastMCP Server      │ (/mcp endpoint)
│  - Tool routing      │
│  - Input validation  │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│  SQL Validator       │ Read-only enforcement
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│  MSSQL Connector     │ TLS, retries, pooling
└──────┬───────────────┘
       │ TLS
       ▼
┌──────────────────────┐
│  Azure SQL Database  │
└──────────────────────┘
```

## Getting Started

### Prerequisites

- Python 3.10 or later
- Azure SQL Database instance
- Access credentials (server, database, user, password)

### Local Development

1. **Clone and setup**
   ```bash
   git clone <repository-url>
   cd mssql-mcp-server
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**
   ```bash
   # Create .env file with your Azure SQL credentials
   cat > .env << EOF
   MSSQL_SERVER=your-server.database.windows.net
   MSSQL_DATABASE=your-database
   MSSQL_USER=your-username
   MSSQL_PASSWORD=your-password
   MSSQL_PORT=1433
   HOST=127.0.0.1
   PORT=8000
   MCP_PATH=/mcp
   EOF
   ```

4. **Start the server**
   ```bash
   python app.py
   ```

5. **Test the server**
   ```bash
   # List available tables
   curl http://localhost:8000/mcp

   # Or use MCP Inspector for interactive debugging
   ```

The MCP endpoint will be available at `http://localhost:8000/mcp`.

### Using MCP Inspector

For development and debugging, use the [MCP Inspector](https://github.com/modelcontextprotocol/inspector) tool to:
- Verify available tools and resources
- Test queries interactively
- Debug connection issues

## Deployment to Azure

### Prerequisites

- Azure subscription
- Azure App Service (Linux)
- Visual Studio Code with Azure App Service extension

### Deployment Steps

1. **Prepare for deployment**
   ```bash
   # Ensure all code is committed
   git status
   ```

2. **Deploy using VS Code**
   - Open VS Code and install the "Azure App Service" extension
   - Sign in to your Azure account
   - Right-click your App Service and select "Deploy to Web App"
   - Select this repository

3. **Configure Application Settings**
   - In Azure Portal, navigate to your App Service
   - Go to Settings → Configuration → Application Settings
   - Add these environment variables:
     - `MSSQL_SERVER` - Your SQL Server hostname
     - `MSSQL_DATABASE` - Your database name
     - `MSSQL_USER` - Database user
     - `MSSQL_PASSWORD` - Database password
     - `MSSQL_PORT` - Port (default: 1433)
     - `PORT` - App Service port (default: 8000)

4. **Verify deployment**
   ```bash
   # Test your live endpoint
   curl https://<your-app-name>.azurewebsites.net/mcp
   ```

## Configuration

All configuration is supplied via environment variables. No credentials are stored in code.

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `MSSQL_SERVER` | SQL Server hostname | `your-server.database.windows.net` |
| `MSSQL_DATABASE` | Database name | `mydb` |
| `MSSQL_USER` | Database user | `dbuser` |
| `MSSQL_PASSWORD` | Database password | `SecurePassword123!` |

### Optional Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MSSQL_PORT` | `1433` | SQL Server port |
| `MSSQL_LOGIN_TIMEOUT` | `30` | Login timeout in seconds |
| `MSSQL_QUERY_TIMEOUT` | `300` | Query timeout in seconds |
| `MSSQL_MAX_RETRIES` | `3` | Max retry attempts for transient failures |
| `MSSQL_RETRY_DELAY_SECONDS` | `1` | Delay between retries in seconds |
| `MSSQL_CA_FILE` | Auto-detected | Path to CA certificate bundle |
| `HOST` | `127.0.0.1` | Server host binding |
| `PORT` | `8000` | Server port |
| `MCP_PATH` | `/mcp` | MCP endpoint path |

## API Reference

The server exposes three MCP tools:

### `list_resources`

Discovers all base tables in the configured Azure SQL database.

**Response:**
```json
{
  "resources": [
    {
      "uri": "table://Employees",
      "name": "Employees",
      "description": "Employee master table"
    },
    {
      "uri": "table://Departments",
      "name": "Departments",
      "description": "Department master table"
    }
  ]
}
```

### `read_table`

Reads a limited number of rows from a specified table (default: first 100 rows).

**Parameters:**
- `table_name` (string, required): Name of the table to read
- `limit` (integer, optional): Maximum rows to return (default: 100)

**Response:**
```json
{
  "rows": [
    {
      "EmployeeID": 1,
      "Name": "John Doe",
      "Department": "Engineering"
    }
  ],
  "row_count": 1,
  "columns": ["EmployeeID", "Name", "Department"]
}
```

### `execute_sql`

Executes a strictly read-only SQL query against the database.

**Parameters:**
- `query` (string, required): SELECT statement to execute

**Allowed Syntax:**
- `SELECT` statements
- `WITH` clauses (CTEs)
- `DECLARE` statements (read-only variables)

**Blocked Operations:**
- INSERT, UPDATE, DELETE
- CREATE, DROP, ALTER
- EXEC, xp_cmdshell
- Multi-statement queries
- Any data modification

**Example Request:**
```sql
SELECT TOP 10 EmployeeID, Name, Salary
FROM Employees
WHERE Department = 'Engineering'
ORDER BY Salary DESC
```

**Response:**
```json
{
  "rows": [
    {
      "EmployeeID": 1,
      "Name": "Alice Smith",
      "Salary": 120000
    }
  ],
  "row_count": 1,
  "columns": ["EmployeeID", "Name", "Salary"]
}
```

## Security

Security is a primary design goal. The server enforces read-only database access at multiple layers:

### Query Validation
- SQL input is parsed and validated before execution
- Only SELECT, WITH, and DECLARE statements are allowed
- Multi-statement queries are rejected
- Dangerous functions and keywords are blocked

### Database Security
- All connections use TLS encryption
- Certificate validation is enforced
- Credentials are never exposed to clients
- Database user should have SELECT-only permissions

### Network Security
- Designed to run behind Azure App Service security controls
- HTTP requests are rate-limited by Azure infrastructure
- All responses are validated JSON

### Recommended Practices
1. **Database User Permissions**: Create a read-only database user
   ```sql
   CREATE USER [mcp_user] FROM LOGIN [mcp_login];
   ALTER ROLE db_datareader ADD MEMBER [mcp_user];
   ```

2. **Network Access**: Restrict database access to Azure App Service subnet

3. **Audit & Logging**: Enable Azure SQL auditing to track all queries

4. **Secrets Management**: Use Azure Key Vault for credentials in production

## Repository Structure

```
mssql-mcp-server/
├── app.py                 # Main FastMCP server and tool definitions
├── connector_mssql.py     # Azure SQL connectivity and TLS handling
├── startup.sh             # Azure App Service entrypoint
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variables template
├── README.md              # This file
```

### File Descriptions

- **app.py**: Entry point. Starts the FastMCP HTTP service, defines MCP tools (list_resources, read_table, execute_sql), enforces read-only validation, and returns JSON responses.

- **connector_mssql.py**: Handles all Azure SQL connectivity. Loads configuration from environment, enforces TLS, implements retry logic, and manages connection lifecycle.

- **startup.sh**: Azure App Service startup script. Resolves the dynamic PORT and launches app.py using Python.

- **requirements.txt**: Declares all Python dependencies (fastmcp, pyodbc, python-dotenv, etc.).

## Use Cases

This MCP server is ideal for enterprise scenarios such as:

- **Copilot Studio Integration**: Enable Copilot Studio plugins to query HR, Finance, or Operations data
- **Business Intelligence**: Natural-language analytics over Azure SQL
- **Analytics Chatbots**: Internal chatbots with secure data grounding
- **Reporting Agents**: Automated report generation with AI assistance
- **Data Governance**: Controlled read-only access for AI systems

## Troubleshooting

### Connection Issues

**Error: "Cannot connect to server"**
- Verify MSSQL_SERVER, MSSQL_DATABASE, MSSQL_USER, and MSSQL_PASSWORD
- Check firewall rules allow connection on port 1433
- Ensure TLS/SSL is enabled for the connection

**Error: "Login failed for user"**
- Verify credentials in environment variables
- Check user exists in Azure SQL and has SELECT permissions
- Ensure password is correct and not expired

### Query Issues

**Error: "Query contains forbidden keywords"**
- The query contains INSERT, UPDATE, DELETE, CREATE, DROP, or other non-SELECT statements
- Only SELECT statements are allowed

**Error: "Query timeout"**
- Increase MSSQL_QUERY_TIMEOUT environment variable
- Optimize the SQL query for better performance
- Check Azure SQL resource utilization

### Deployment Issues

**Logs not visible in Azure Portal**
- Check Azure App Service Application Insights
- Use `az webapp log tail` from Azure CLI:
  ```bash
  az webapp log tail --resource-group <group> --name <app-name>
  ```

## Development Guidelines

### Adding New Tools

1. Define the tool in `app.py` using FastMCP decorators
2. Implement the underlying logic
3. Add SQL validation if the tool executes queries
4. Test locally using MCP Inspector
5. Add documentation to this README

### Code Standards

- Use type hints for all functions
- Add docstrings to all public functions
- Validate all user input before database operations
- Log operations for audit trail

## Contributing

We welcome contributions! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Support

For issues, questions, or feature requests, please [open an issue](../../issues) on GitHub.

## Acknowledgments

- Built with [FastMCP](https://github.com/modelcontextprotocol/fastmcp)
- Designed for [Azure SQL Database](https://azure.microsoft.com/en-us/products/azure-sql/)
- Compatible with [Copilot Studio](https://copilot.microsoft.com/) and MCP clients

---

**Made with ❤️ for secure enterprise data access**
