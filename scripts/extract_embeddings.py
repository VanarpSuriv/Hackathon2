import argparse
import os
import uuid
import cv2
import logging
from pathlib import Path

from src.components.configuration import ConfigurationManager
from src.components.face_detector import FaceDetector
from src.components.liveness import LivenessValidator
from src.components.feature_extractor import FeatureExtractor
from src.components.encryption import EncryptionService
from src.components.identity_database import Identity
from src.utils.serialization import serialize_identity

def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger("ExtractEmbeddings")

def main():
    parser = argparse.ArgumentParser(description="Extract embeddings from a dataset directory.")
    parser.add_argument("--dataset", type=str, required=True, help="Path to the dataset directory")
    parser.add_argument("--output", type=str, default="output/embeddings", help="Directory to save encrypted embeddings")
    parser.add_argument("--config", type=str, default="config.yaml", help="Path to configuration file")
    
    args = parser.parse_args()
    logger = setup_logging()
    
    config_manager = ConfigurationManager(Path(args.config))
    try:
        config = config_manager.load()
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return
        
    # Initialize components
    logger.info("Initializing components...")
    detector = FaceDetector(config.detection, use_cuda=config.use_cuda)
    liveness_validator = LivenessValidator(config.liveness)
    feature_extractor = FeatureExtractor(config.embedding)
    
    # Load encryption service
    key = None
    if config.encryption.key_path and config.encryption.key_path.exists():
        with open(config.encryption.key_path, 'rb') as f:
            key = f.read()
    elif config.encryption.key_env_var in os.environ:
        key = bytes.fromhex(os.environ[config.encryption.key_env_var])
    else:
        logger.error("No encryption key found. Cannot save embeddings securely.")
        return
        
    encryption = EncryptionService(key)
    
    dataset_path = Path(args.dataset)
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)
    
    if not dataset_path.exists() or not dataset_path.is_dir():
        logger.error(f"Dataset directory not found: {dataset_path}")
        return
        
    image_paths = []
    for root, _, files in os.walk(dataset_path):
        for file in files:
            if file.lower().endswith(('.png', '.jpg', '.jpeg')):
                image_paths.append(Path(root) / file)
                
    total_images = len(image_paths)
    processed_count = 0
    extracted_count = 0
    skipped_count = 0
    error_count = 0
    
    logger.info(f"Starting extraction on {total_images} images.")
    
    for i, img_path in enumerate(image_paths):
        # Progress indicator
        if (i + 1) % 10 == 0 or i == total_images - 1:
            logger.info(f"Progress: {i+1}/{total_images} (Extracted: {extracted_count})")
            
        label = img_path.parent.name
        
        frame = cv2.imread(str(img_path))
        if frame is None:
            logger.warning(f"Failed to read image: {img_path}")
            error_count += 1
            continue
            
        try:
            detections = detector.detect(frame)
            if not detections:
                logger.debug(f"No faces detected in {img_path}")
                skipped_count += 1
                continue
                
            for det in detections:
                x, y, w, h = det.bbox
                face_roi = frame[y:y+h, x:x+w]
                
                # Check liveness
                liveness_score = liveness_validator.validate(face_roi)
                if not liveness_validator.is_live(liveness_score):
                    logger.debug(f"Face failed liveness in {img_path}")
                    skipped_count += 1
                    continue
                    
                # Extract embedding
                embedding = feature_extractor.extract(face_roi)
                if embedding is None: # e.g. undersized
                    logger.debug(f"Face rejected during extraction in {img_path}")
                    skipped_count += 1
                    continue
                    
                # Serialize and Encrypt
                identity = Identity(
                    id=str(uuid.uuid4()),
                    name=label,
                    embedding=embedding,
                    metadata={"source_file": str(img_path)}
                )
                
                serialized = serialize_identity(identity)
                encrypted = encryption.encrypt(serialized)
                
                out_file = output_path / f"{identity.id}.enc"
                with open(out_file, "wb") as f:
                    f.write(encrypted)
                    
                extracted_count += 1
                
        except Exception as e:
            logger.error(f"Error processing {img_path}: {e}")
            error_count += 1
            
        processed_count += 1
        
    logger.info("============== Extraction Summary ==============")
    logger.info(f"Total processed images: {processed_count}")
    logger.info(f"Total embeddings extracted: {extracted_count}")
    logger.info(f"Skipped faces (no-face/liveness/undersized): {skipped_count}")
    logger.info(f"Errors occurred: {error_count}")
    logger.info("==============================================")

if __name__ == "__main__":
    main()
