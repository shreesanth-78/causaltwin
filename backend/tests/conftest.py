import pytest

from causaltwin.config import get_settings


@pytest.fixture(scope="session", autouse=True)
def isolated_model_cache(tmp_path_factory):
    """Keep the learned-model disk cache out of the developer's ``.cache`` during tests."""
    cfg = get_settings()
    previous = cfg.cache_dir
    cfg.cache_dir = str(tmp_path_factory.mktemp("model-cache"))
    yield
    cfg.cache_dir = previous
