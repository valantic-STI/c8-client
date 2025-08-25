import pytest
import responses

from camunda_client.c8.api import broadcast_signal
from camunda_client.c8.models.signal import (
    BroadcastSignalRequest,
    BroadcastSignalResponse,
)
from camunda_client.error import ServiceException, ErrorCode


@pytest.fixture
def mock_signal_request():
    return BroadcastSignalRequest(
        signalName="test-signal-name",
        variables={"test-key": "test-value"},
        tenantId="test-tenant-id",
    )


@pytest.fixture
def mock_signal_response():
    return BroadcastSignalResponse(
        tenantId="test-tenant-id", signalKey="test-signal-key"
    )


@responses.activate
def test_broadcast_signal_success(
        mock_config_instance, mock_signal_request, mock_signal_response
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/signals/broadcast",
        json=mock_signal_response.model_dump(),
        status=200,
    )

    response = broadcast_signal(mock_signal_request)

    assert len(responses.calls) == 1
    assert isinstance(response, BroadcastSignalResponse)
    assert response.signal_key == mock_signal_response.signal_key


@responses.activate
def test_broadcast_signal_failure(
        mock_config_instance, mock_signal_request, mock_signal_response
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/signals/broadcast",
        status=400,
    )
    with pytest.raises(ServiceException) as excinfo:
        broadcast_signal(mock_signal_request)

    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_BROADCAST_SIGNAL
