-- PostgreSQL initialization script for Agent Platform
-- Runs on first startup to create databases and extensions

-- Create extension for pgvector (for embeddings)
CREATE EXTENSION IF NOT EXISTS pgvector;

-- Create databases
CREATE DATABASE IF NOT EXISTS agent_platform;
CREATE DATABASE IF NOT EXISTS backstage;
CREATE DATABASE IF NOT EXISTS temporal;
CREATE DATABASE IF NOT EXISTS litellm;
CREATE DATABASE IF NOT EXISTS langfuse;

-- Connect to agent_platform and set up schema
\c agent_platform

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
