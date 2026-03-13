"""
Unit tests for FeatureExtractor

Tests embedding extraction, preprocessing, normalization, and error handling.
"""

import pytest
import tempfile
import numpy as np
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

from src.components.feature_extractor import (
    FeatureExtractor,
    ExtractionError
)
from src.components.configuration import EmbeddingConfig


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def embedding_config(temp_dir):
    """Create a val