import argparse
import os
import logging
from pathlib import Path

from src.components.configuration import ConfigurationManager
from src.components.identity_database import IdentityDatabase
from src.components.encryption import EncryptionService
from src.utils.serialization import deserialize_identity

def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger("BuildIndex")

def main():
    parser = argparse.ArgumentParser(description="Build FAISS Index from encrypted embeddings.")
    parser.add_argument("--embeddings", type=str, required=True, help="Path to directory containing encrypted embeddings")
    parser.add_argument("--output", type=str, default="data/faiss_index", help="Directory to save the FAISS db")
    parser.add_argument("--config", type=str, default="config.yaml", help="Path to configuration file")
    
    args = parser.parse_args()
    logger = setup_logging()
    
    config_manager = ConfigurationManager(Path(args.config))
    try:
        config = config_manager.load()
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return

    # Load encryption service
    key = None
    if config.encryption.key_path and config.encryption.key_path.exists():
        with open(config.encryption.key_path, 'rb') as f:
            key = f.read()
    elif config.encryption.key_env_var in os.environ:
        key = bytes.fromhex(os.environ[config.encryption.key_env_var])
    else:
        logger.error("No encryption key found. Cannot read encrypted embeddings.")
        return
        
    encryption = EncryptionService(key)
    identity_db = IdentityDatabase(config.faiss, encryption)
    
    embeddings_path = Path(args.embeddings)
    output_path = Path(args.output)
    
    if not embeddings_path.exists() or not embeddings_path.is_dir():
        logger.error(f"Embeddings directory not found: {embeddings_path}")
        return
        
    logger.info("Loading encrypted embeddings...")
    identities = []
    
    for file in os.listdir(embeddings_path):
        if file.endswith('.enc'):
            filepath = embeddings_path / file
            try:
                with open(filepath, "rb") as f:
                    encrypted_data = f.read()
                serialized_data = encryption.decrypt(encrypted_data)
                identity = deserialize_identity(serialized_data)
                identities.append(identity)
            except Exception as e:
                logger.error(f"Failed to process {file}: {e}")
                
    if not identities:
        logger.error("No valid embeddings found in the specified directory.")
        return
        
    logger.info(f"Successfully loaded {len(identities)} identities.")
    logger.info("Building FAISS index...")
    
    try:
        identity_db.build_index(identities)
        identity_db.save(output_path)
        logger.info(f"FAISS index built and saved to {output_path}")
    except Exception as e:
        logger.error(f"Failed to build or save FAISS index: {e}")

if __name__ == "__main__":
    main()
