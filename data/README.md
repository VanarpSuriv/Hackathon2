# Data Directory

This directory stores runtime data including FAISS indices, embeddings, and consent logs.

## Contents

- **FAISS Index**: Encrypted vector database files (`*.faiss`, `*.enc`)
- **Embeddings**: Serialized face embeddings (`embeddings.enc`)
- **Identities**: Identity metadata (`identities.enc`)
- **Consent Logs**: User consent records (`consent_logs/`)

## Security

All data files are encrypted using AES-256-GCM.
Data files are excluded from version control (.gitignore).

## Backup

Regularly backup this directory to prevent data loss.
Ensure encryption keys are backed up separately and securely.
