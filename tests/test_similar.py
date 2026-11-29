"""Similar past searches: the local model, without the database."""

import json

import numpy as np
import pytest

from search_fusion import similar
from search_fusion.config import ROOT

pytestmark = pytest.mark.skipif(not (ROOT / similar.S["model_dir"]).exists(), reason="model files are not here")


def score(a, b):
    va, vb = (np.array(json.loads(similar.embed(t))) for t in (a, b))
    return float(va @ vb / np.linalg.norm(va) / np.linalg.norm(vb))


def test_same_meaning_is_suggested_and_unrelated_is_not():
    threshold = similar.S["threshold"]
    assert score("Techniques to detect pediatric cancer early", "Childhood cancer early diagnosis methods") >= threshold
    assert score("Best pizza restaurants New York City", "Childhood cancer early diagnosis methods") < threshold


def test_embedding_has_384_numbers():
    assert len(json.loads(similar.embed("Childhood cancer immunotherapy success rate"))) == 384


def test_two_words_are_enough_for_a_suggestion():
    assert similar.threshold("Childhood cancer") == similar.S["threshold_short"]
    assert similar.threshold("Childhood cancer incidence rate by race") == similar.S["threshold"]
    short = similar.S["threshold_short"]
    assert score("cancer children", "Childhood cancer early diagnosis methods") >= short
    assert score("machine learning", "Childhood cancer early diagnosis methods") < short
