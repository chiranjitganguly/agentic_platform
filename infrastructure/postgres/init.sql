-- PostgreSQL initialization script for Agent Platform
-- Runs on first startup to create databases and extensions
--
-- Two bugs fixed here (confirmed by reproduction against the real
-- pgvector/pgvector:pg16 image, the image this project actually uses):
--   1. `CREATE EXTENSION IF NOT EXISTS pgvector;` fails with "extension
--      'pgvector' is not available" -- pgvector is the Docker image
--      name, but the SQL extension itself is named `vector`.
--   2. `CREATE DATABASE IF NOT EXISTS ...;` is not valid PostgreSQL
--      syntax at all (raises a syntax error); Postgres has no built-in
--      IF NOT EXISTS for CREATE DATABASE. The standard workaround is a
--      psql \gexec trick: SELECT a CREATE DATABASE statement only when
--      the database doesn't already exist in pg_database, then execute
--      the generated statement.
--
-- POSTGRES_DB=agent_platform means this script already runs while
-- connected to the agent_platform database (docker-entrypoint-initdb.d
-- scripts connect to whatever POSTGRES_DB is set to), so agent_platform
-- itself needs no CREATE DATABASE at all.

SELECT 'CREATE DATABASE backstage'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'backstage')\gexec

SELECT 'CREATE DATABASE temporal'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'temporal')\gexec

SELECT 'CREATE DATABASE litellm'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'litellm')\gexec

SELECT 'CREATE DATABASE langfuse'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'langfuse')\gexec

-- Already connected to agent_platform (see note above). Enable pgvector
-- here since this is the database the memory service (and any other
-- service needing embeddings) actually uses.
CREATE EXTENSION IF NOT EXISTS vector;

-- Create tables for agents
CREATE TABLE IF NOT EXISTS agents (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    version VARCHAR(50) NOT NULL,
    description TEXT,
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create tables for workflows
CREATE TABLE IF NOT EXISTS workflows (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    definition JSONB NOT NULL,
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create tables for MCP servers
CREATE TABLE IF NOT EXISTS mcp_servers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    type VARCHAR(50) NOT NULL,
    configuration JSONB NOT NULL,
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indices for performance
CREATE INDEX IF NOT EXISTS idx_agents_status ON agents(status);
CREATE INDEX IF NOT EXISTS idx_workflows_status ON workflows(status);
CREATE INDEX IF NOT EXISTS idx_mcp_servers_status ON mcp_servers(status);

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE agent_platform TO agent_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO agent_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO agent_user;

-- Connect to backstage database
\c backstage

-- Backstage will create its own schema on startup

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE backstage TO agent_user;

-- Connect to temporal database
\c temporal

-- Temporal will create its own schema on startup

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE temporal TO agent_user;

-- Connect to litellm database
\c litellm

-- LiteLLM will create its own schema on startup

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE litellm TO agent_user;

-- Connect to langfuse database
\c langfuse

-- Langfuse will create its own schema on startup

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE langfuse TO agent_user;
