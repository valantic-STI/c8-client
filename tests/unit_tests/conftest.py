import logging.config
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from camunda_client.c8.auth import auth

here = Path(__file__).parent
logging.config.fileConfig(here / ".." / "logging-test.conf")

from camunda_client.c8.auth import AuthenticationManager
from camunda_client.c8.worker import CamundaWorkerManager
from camunda_client.config import C8Config, ApiConfig, AuthConfig, SelfManagedAuthConfig, JobConfig


@pytest.fixture
def mock_config_instance():
    """
    Mocks the camunda_client.config.get_config function
    to return a predefined test configuration for the duration of the test.
    """
    mock_c8_api_config = ApiConfig(
        baseUrl="http://mock-camunda:8080",
        job=JobConfig(
            worker="test-worker",
            timeout=10,
            maxJobsToActivate=5,
            pollingInterval=2000
        )
    )
    mock_c8_auth_config = AuthConfig(
        selfManaged=SelfManagedAuthConfig(
            oidcTokenUrl="http://mock-token:8080/auth/realms/camunda-platform/protocol/openid-connect/token",
            clientId="test-client-id",
            clientSecret="test-client-secret"
        )
    )

    mock_core_config_instance = C8Config(api=mock_c8_api_config, auth=mock_c8_auth_config)
    return mock_core_config_instance


@pytest.fixture(autouse=True)
def mock_get_config_globally(monkeypatch, mock_config_instance):
    """
    Patches get_config in all modules that import it, to return the mock_cda_core_config.
    """

    monkeypatch.setattr("camunda_client.config.lib_config.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.api.job.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.api.topology.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.api.process_instance.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.api.message.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.api.signal.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.auth.auth.get_config", lambda: mock_config_instance)
    monkeypatch.setattr("camunda_client.c8.worker.worker.get_config", lambda: mock_config_instance)
    yield


CAMUNDA_HEADERS = {
    "Content-Type": "application/json",
    "Authorization": "Bearer mock_token",
}


@pytest.fixture(autouse=True)
def mock_get_token_globally(monkeypatch):
    """
    Mocks the get_token function globally to return a predefined token.
    This prevents actual HTTP calls for token retrieval.
    """

    monkeypatch.setattr(
        "camunda_client.c8.worker.worker.get_c8_api_headers",
        MagicMock(return_value=CAMUNDA_HEADERS),
    )
    original_get_token = auth.get_token
    auth.get_token = MagicMock(return_value=("mock_token", 3600))
    yield
    auth.get_token = original_get_token


@pytest.fixture
def camunda_headers():
    """Common headers for Camunda API calls."""
    return CAMUNDA_HEADERS


@pytest.fixture
def mock_token_response():
    """Fixture for a successful token response."""
    return {"access_token": "mock_token", "expires_in": 3600}


@pytest.fixture(autouse=True)
def mock_auth_manager_is_healthy_and_reset_singletons():
    AuthenticationManager._instance = None
    CamundaWorkerManager._instance = None
    # Use patch as a context manager within the fixture
    # This ensures the original method is restored after each test
    with patch.object(
            AuthenticationManager, "is_healthy", return_value=True
    ) as mock_method:
        yield mock_method

    AuthenticationManager._instance = None
    CamundaWorkerManager._instance = None
