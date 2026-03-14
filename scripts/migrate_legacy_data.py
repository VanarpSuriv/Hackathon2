"""
Script to migrate legacy embeddings data to the new Face Recognition Pipeline format.

Due to the transition from the legacy OpenFace model (128-dimensional embeddings) to modern
ArcFace/AdaFace models (e.g. 512-dimensional embeddings), direct mathematical conversion
of the embedding vectors is not possible.

This script informs the user of the incompatibility and provides instructions on how to 
re-enroll from the original dataset images using the new extraction pipeline.
"""

import os
import pickle
import logging
import sys

def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(message)s'
    )
    return logging.getLogger("MigrateLegacyData")

def main():
    logger = setup_logging()
    legacy_file = "output/embeddings.pickle"
    
    logger.info("============== Legacy Data Migration Tool ==============")
    
    if not os.path.exists(legacy_file):
        logger.warning(f"Legacy embeddings file not found at: {legacy_file}")
        logger.info("If you have no legacy data, no action is needed.")
        return
        
    try:
        with open(legacy_file, "rb") as f:
            data = pickle.loads(f.read())
            
        embeddings = data.get("embeddings", [])
        names = data.get("names", [])
        
        logger.info(f"Successfully loaded {len(embeddings)} legacy embeddings from {legacy_file}.")
        if embeddings:
            dim = len(embeddings[0])
            logger.info(f"Legacy embedding dimensionality: {dim}-D")
            
    except Exception as e:
        logger.error(f"Failed to load legacy data: {e}")
        return
        
    logger.info("\nIMPORTANT: Incompatibility Notice")
    logger.info("----------------------------------")
    logger.info("The new face recognition pipeline uses state-of-the-art models (like ArcFace/AdaFace)")
    logger.info("which produce 512-D embeddings that are geometrically incompatible with the legacy")
    logger.info("OpenFace 128-D embeddings.")
    logger.info("\nDirect conversion is impossible because the underlying feature spaces are different.")
    
    logger.info("\nRECOMMENDED ACTION:")
    logger.info("-------------------")
    logger.info("Please use the original dataset images to re-extract the embeddings.")
    logger.info("Run the following commands to re-enroll your dataset using the new pipeline:")
    logger.info("  python scripts/extract_embeddings.py --dataset dataset --output data/embeddings")
    logger.info("  python scripts/build_index.py --embeddings data/embeddings --output data/faiss_index")
    
    logger.info("\nMigration aborted by design. Please follow the recommended action above.")
    
if __name__ == "__main__":
    main()
