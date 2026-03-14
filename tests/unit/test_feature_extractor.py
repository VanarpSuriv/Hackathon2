import pytest
import numpy as np
import cv2
import os
from pathlib import Path

from src.components.feature_extractor import FeatureExtractor, ExtractionError
from src.components.configuration import EmbeddingConfig

@pytest.fixture
def embedding_config():
    return EmbeddingConfig(
        model_type="arcface",
        model_path=Path("models/face_recognition_sface_2021dec.onnx"), # Just using a mock path
        embedding_dim=128,
        input_size=(112, 112)
    )

@pytest.fixture
def feature_extractor(embedding_config, monkeypatch):
    # Mock the ONNX InferenceSession so it doesn't need a real model file
    class MockSession:
        def __init__(self, *args, **kwargs):
            self.inputs = [type('obj', (object,), {'name': 'input'})]
            
        def get_inputs(self):
            return self.inputs
            
        def get_providers(self):
            return ['CPUExecutionProvider']
            
        def run(self, *args, **kwargs):
            # Return a mock random embedding of correct dimension
            return [np.random.rand(1, 128).astype(np.float32)]
            
    monkeypatch.setattr("onnxruntime.InferenceSession", MockSession)
    return FeatureExtractor(embedding_config, use_cuda=False)


def test_feature_extractor_initialization(feature_extractor, embedding_config):
    assert feature_extractor.config == embedding_config
    assert feature_extractor.use_cuda is False
    assert feature_extractor.session is not None


def test_extract_numpy_array(feature_extractor):
    # Create a dummy 112x112 color image
    dummy_face = np.random.randint(0, 255, (112, 112, 3), dtype=np.uint8)
    
    embedding = feature_extractor.extract(dummy_face)
    
    assert embedding is not None
    assert isinstance(embedding, np.ndarray)
    assert embedding.shape == (128,)
    # Verify L2 normalization
    norm = np.linalg.norm(embedding)
    assert np.isclose(norm, 1.0, atol=1e-5)


def test_extract_undersized_face(feature_extractor):
    # Create a tiny face < 20x20
    tiny_face = np.zeros((10, 10, 3), dtype=np.uint8)
    
    embedding = feature_extractor.extract(tiny_face)
    assert embedding is None


def test_extract_invalid_input(feature_extractor):
    with pytest.raises(ExtractionError, match="Invalid input"):
        feature_extractor.extract(None)
        
    with pytest.raises(ExtractionError, match="Invalid input"):
        feature_extractor.extract(np.array([]))


def test_extract_from_valid_image_path(feature_extractor, tmp_path):
    # Create a temporary valid image file
    img_path = tmp_path / "valid_face.jpg"
    dummy_face = np.zeros((112, 112, 3), dtype=np.uint8)
    cv2.imwrite(str(img_path), dummy_face)
    
    embedding = feature_extractor.extract(str(img_path))
    
    assert embedding is not None
    assert isinstance(embedding, np.ndarray)
    assert embedding.shape == (128,)
    
    # Verify L2 normalization
    norm = np.linalg.norm(embedding)
    assert np.isclose(norm, 1.0, atol=1e-5)


def test_extract_from_invalid_image_path(feature_extractor):
    invalid_path = "non_existent_image.jpg"
    with pytest.raises(ExtractionError, match=f"File not found: {invalid_path}"):
        feature_extractor.extract(invalid_path)