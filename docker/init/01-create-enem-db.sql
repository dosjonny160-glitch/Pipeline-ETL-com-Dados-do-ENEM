SELECT 'CREATE DATABASE enem_dw'
WHERE NOT EXISTS (
    SELECT FROM pg_database WHERE datname = 'enem_dw'
)\gexec
