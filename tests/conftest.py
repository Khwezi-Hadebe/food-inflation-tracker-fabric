from __future__ import annotations

import shutil
from collections.abc import Iterator

import pytest


@pytest.fixture(scope="session")
def spark() -> Iterator[object]:
    """One local Spark session (with Delta) shared by every Spark test."""
    if shutil.which("java") is None:
        pytest.skip("Java is not installed, so local Spark cannot start")
    from food_inflation.spark_session import local_spark

    session = local_spark("food-inflation-tests")
    yield session
    session.stop()
