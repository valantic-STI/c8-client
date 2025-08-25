import pytest
import responses

from camunda_client.c8.api import publish_message, correlate_message
from camunda_client.c8.models import PublishMessageRequest, PublishMessageResponse
from camunda_client.c8.models.message import (
    CorrelateMessageRequest,
    CorrelateMessageResponse,
)
from camunda_client.error import ServiceException, ErrorCode


@pytest.fixture
def mock_message_request():
    return PublishMessageRequest(
        name="test-message-name", correlationKey="test-correlation-key"
    )


@pytest.fixture
def mock_message_correlate_request():
    return CorrelateMessageRequest(
        name="test-message-name",
        correlationKey="test-correlation-key",
        tenantId="test-tenant",
    )


@pytest.fixture
def mock_message_response():
    return PublishMessageResponse(
        tenantId="test-tenant-id", messageKey="test-message-key"
    )


@pytest.fixture
def mock_message_correlate_response():
    return CorrelateMessageResponse(
        tenantId="test-tenant-id",
        messageKey="test-message-key",
        processInstanceKey="987654321",
    )


@responses.activate
def test_publish_message_success(
        mock_config_instance, mock_message_request, mock_message_response
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/messages/publication",
        json=mock_message_response.model_dump(),
        status=200,
    )

    response = publish_message(mock_message_request)
    assert len(responses.calls) == 1
    assert isinstance(response, PublishMessageResponse)
    assert response.message_key == mock_message_response.message_key


@responses.activate
def test_publish_message_failure(
        mock_config_instance, mock_message_request, mock_message_response
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/messages/publication",
        status=400,
    )

    with pytest.raises(ServiceException) as excinfo:
        publish_message(mock_message_request)

    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_PUBLISH_MESSAGE


@responses.activate
def test_correlate_message_success(
        mock_config_instance,
        mock_message_correlate_request,
        mock_message_correlate_response,
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/messages/correlation",
        json=mock_message_correlate_response.model_dump(),
        status=200,
    )

    response = correlate_message(mock_message_correlate_request)
    assert len(responses.calls) == 1
    assert isinstance(response, CorrelateMessageResponse)


@responses.activate
def test_correlate_message_failure(
        mock_config_instance,
        mock_message_correlate_request,
        mock_message_correlate_response,
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/messages/correlation",
        status=400,
    )
    with pytest.raises(ServiceException) as excinfo:
        correlate_message(mock_message_correlate_request)

    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_CORRELATE_MESSAGE
