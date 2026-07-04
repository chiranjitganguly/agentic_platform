-- Enable PostgreSQL extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- Create databases
CREATE DATABASE agent_platform;
CREATE DATABASE backstage;
CREATE DATABASE langfuse;

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE agent_platform TO agent_user;
GRANT ALL PRIVILEGES ON DATABASE backstage TO agent_user;
GRANT ALL PRIVILEGES ON DATABASE langfuse TO agent_user;

-- Connect to agent_platform and set up pgvector
\c agent_platform

CREATE EXTENSION IF NOT EXISTS "vector";

-- Create schema
CREATE SCHEMA IF NOT EXISTS public;

-- Grant schema permissions
GRANT ALL PRIVILEGES ON SCHEMA public TO agent_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO agent_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO agent_user;

ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL PRIVILEGES ON TABLES TO agent_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL PRIVILEGES ON SEQUENCES TO agent_user;
