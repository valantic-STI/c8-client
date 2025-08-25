import pytest
import responses

from camunda_client.c8.api import (
    create_process_instance,
    cancel_process_instance,
    migrate_process_instance,
    modify_process_instance,
)
from camunda_client.c8.models import (
    CreateProcessInstanceRequest,
    ProcessInstanceStartInstructions,
    CreateProcessInstanceResponse,
    MigrateProcessInstanceRequest,
    TerminateInstructions,
    ActivateInstructions,
    VariableInstruction,
)
from camunda_client.c8.models import MappingInstructions, ModifyProcessInstanceRequest
from camunda_client.error import ServiceException, ErrorCode


@pytest.fixture
def mock_create_request_by_id():
    # noinspection PyArgumentList
    return CreateProcessInstanceRequest(
        processDefinitionId="test-process-id",
        processDefinitionVersion=1,
        variables={"testVar": "testValue"},
        tenantId="test-tenant",
        startInstructions=[ProcessInstanceStartInstructions(elementId="StartEvent_1")],
        awaitCompletion=True,
        fetchVariables=["resultVar"],
        requestTimeout=10000,
    )


@pytest.fixture
def mock_create_request_by_key():
    return CreateProcessInstanceRequest(
        processDefinitionKey="test-process-key",
        variables={"anotherVar": 42},
        tenantId="test-tenant-key",
        awaitCompletion=False,
    )


@pytest.fixture
def mock_create_response():
    return CreateProcessInstanceResponse(
        processDefinitionId="test-process-id",
        processDefinitionVersion=1,
        tenantId="test-tenant",
        variables={"resultVar": "success", "status": "completed"},
        processDefinitionKey="test-process-key-from-response",
        processInstanceKey="987654321098765",
    )


@pytest.fixture
def mock_process_instance_key():
    return "987654321098765"


@pytest.fixture
def mock_migrate_request():
    return MigrateProcessInstanceRequest(
        targetProcessDefinitionKey="another-new-process",
        mappingInstructions=[
            MappingInstructions(sourceElementId="Task_Old", targetElementId="Task_New")
        ],
    )


@pytest.fixture
def mock_modify_request():
    return ModifyProcessInstanceRequest(
        operationReference=1,
        terminateInstructions=[
            TerminateInstructions(elementInstanceKey="8765432109876543210"),
            TerminateInstructions(elementInstanceKey="1234567890123456789"),
        ],
        activateInstructions=[
            ActivateInstructions(
                elementId="Task_ApproveOrder",
                variableInstructions=[
                    VariableInstruction(variables={"test-key": "test-value"})
                ],
                ancestorElementInstanceKey=12345,
            )
        ],
    )


@responses.activate
def test_create_process_instance_by_processDefinitionId_success(
        mock_config_instance,
        mock_create_response: CreateProcessInstanceResponse,
        mock_process_instance_key: str,
        mock_create_request_by_id: CreateProcessInstanceRequest,
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances",
        json=mock_create_response.model_dump(),
        status=200,
    )
    response = create_process_instance(mock_create_request_by_id)

    assert isinstance(response, CreateProcessInstanceResponse)
    assert response.process_instance_key == mock_process_instance_key
    assert len(responses.calls) == 1
    assert (
            responses.calls[0].request.url
            == f"{mock_config_instance.api.base_url}/v2/process-instances"
    )


@responses.activate
def test_create_process_instance_by_processDefinitionKey_success(
        mock_config_instance,
        mock_create_response: CreateProcessInstanceResponse,
        mock_create_request_by_key: CreateProcessInstanceRequest,
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances",
        json=mock_create_response.model_dump(),
        status=200,
    )
    response = create_process_instance(mock_create_request_by_key)

    assert isinstance(response, CreateProcessInstanceResponse)
    assert response.process_instance_key == mock_create_response.process_instance_key
    assert len(responses.calls) == 1
    assert (
            responses.calls[0].request.url
            == f"{mock_config_instance.api.base_url}/v2/process-instances"
    )


@responses.activate
def test_create_process_instance_failure(
        mock_config_instance,
        mock_create_response: CreateProcessInstanceResponse,
        mock_create_request_by_key: CreateProcessInstanceRequest,
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances",
        status=400,
    )
    with pytest.raises(ServiceException) as excinfo:
        create_process_instance(mock_create_request_by_key)

    assert len(responses.calls) == 1

    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_CREATE_PROCESS_INSTANCE


@responses.activate
def test_cancel_process_instance_success(
        mock_config_instance, mock_process_instance_key
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances/{mock_process_instance_key}/cancellation",
        status=204,
    )
    cancel_process_instance(process_instance_key=mock_process_instance_key)

    assert len(responses.calls) == 1


@responses.activate
def test_cancel_process_instance_failure(
        mock_config_instance, mock_process_instance_key
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances/{mock_process_instance_key}/cancellation",
        status=500,
    )
    with pytest.raises(ServiceException) as excinfo:
        cancel_process_instance(process_instance_key=mock_process_instance_key)

    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_CANCEL_PROCESS_INSTANCE


@responses.activate
def test_migrate_process_instance_success(
        mock_config_instance, mock_migrate_request, mock_process_instance_key
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances/{mock_process_instance_key}/migration",
        status=204,
    )
    migrate_process_instance(process_instance_key=mock_process_instance_key, request=mock_migrate_request)

    assert len(responses.calls) == 1


@responses.activate
def test_migrate_process_instance_failure(
        mock_config_instance, mock_migrate_request, mock_process_instance_key
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances/{mock_process_instance_key}/migration",
        status=404,
    )
    with pytest.raises(ServiceException) as excinfo:
        migrate_process_instance(process_instance_key=mock_process_instance_key, request=mock_migrate_request)
    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_MIGRATE_PROCESS_INSTANCE


@responses.activate
def test_modify_process_instance_success(
        mock_config_instance, mock_modify_request, mock_process_instance_key
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances/{mock_process_instance_key}/modification",
        status=204,
    )
    modify_process_instance(mock_process_instance_key, request=mock_modify_request)
    assert len(responses.calls) == 1


@responses.activate
def test_modify_process_instance_failure(
        mock_config_instance, mock_modify_request, mock_process_instance_key
):
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/process-instances/{mock_process_instance_key}/modification",
        status=400,
    )
    with pytest.raises(ServiceException) as excinfo:
        modify_process_instance(mock_process_instance_key, request=mock_modify_request)
    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_MODIFY_PROCESS_INSTANCE
