"""Test helpers shared by every module.

Use HeuristicOnlyMixin in any test that checks predicted levels, so the result
never depends on whether someone trained a model on their own machine.
"""
import tempfile
from pathlib import Path

from django.test import override_settings

from .predictor import clear_model_cache


class HeuristicOnlyMixin:
    """Run the test with an empty artifacts folder: predict_risk() uses the demo rule."""

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ctx = override_settings(ML_ARTIFACTS_DIR=Path(tmp.name))
        ctx.enable()
        self.addCleanup(ctx.disable)
        clear_model_cache()
        self.addCleanup(clear_model_cache)
