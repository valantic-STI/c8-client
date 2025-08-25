import pytest
import responses

from camunda_client.c8.api import (
    activate_jobs,
    complete_job,
    mark_job_as_failed,
    throw_error_for_job,
)
from camunda_client.c8.api.topology import get_cluster_topology
from camunda_client.c8.models import ActivatedJobResponse, ActivatedJob
from camunda_client.c8.models.topology import Broker, ClusterTopology, Partition
from camunda_client.error import CamundaBusinessException, ServiceException, ErrorCode

mock_response_jobs = [
    ActivatedJob(
        jobKey="test-job-1",
        processInstanceKey="process-instance-1",
        processDefinitionKey="process-definition-1",
        elementInstanceKey="",
        type="test-job-type",
        processDefinitionId="process-def-1",
        processDefinitionVersion=1,
        elementId="test-elem-1",
        customHeaders={},
        worker="c8-test-worker",
        retries=3,
        deadline=5,
        variables={},
        tenantId="test-tenant-1",
    ),
    ActivatedJob(
        jobKey="test-job-2",
        processInstanceKey="process-instance-2",
        processDefinitionKey="process-definition-2",
        elementInstanceKey="",
        type="test-job-type",
        processDefinitionId="process-def-2",
        processDefinitionVersion=1,
        elementId="test-elem-2",
        customHeaders={},
        worker="c8-test-worker",
        retries=3,
        deadline=5,
        variables={},
        tenantId="test-tenant-2",
    ),
]


@responses.activate
def test_activate_jobs_success(mock_config_instance):
    """Tests successful activation of jobs."""
    job_type = "test-job-type"

    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/activation",
        json={"jobs": [job.model_dump(by_alias=True) for job in mock_response_jobs]},
        status=200,
    )

    response: ActivatedJobResponse = activate_jobs(job_type)

    assert isinstance(response, ActivatedJobResponse)
    assert len(response.jobs) == 2
    assert response.jobs[0].job_key == "test-job-1"
    assert response.jobs[1].job_key == "test-job-2"

    assert len(responses.calls) == 1
    assert (
            responses.calls[0].request.url
            == f"{mock_config_instance.api.base_url}/v2/jobs/activation"
    )


@responses.activate
def test_activate_jobs_failure(mock_config_instance):
    """Tests failed activation of jobs."""

    job_type = "test-job-type"

    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/activation",
        json={},
        status=400,
    )

    with pytest.raises(ServiceException) as excinfo:
        activate_jobs(job_type)

    assert len(responses.calls) == 1

    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_ACTIVATE_JOBS
    assert job_type in excinfo.value.message


@responses.activate
def test_complete_job_success(mock_config_instance):
    """Tests successful completion of jobs."""
    job_key = "test-job-1"
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/{job_key}/completion",
        status=204,
    )
    complete_job(job=mock_response_jobs[0])
    assert len(responses.calls) == 1


@responses.activate
def test_complete_job_failure(mock_config_instance):
    """Tests failed completion of jobs."""
    job_key = "test-job-1"
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/{job_key}/completion",
        status=404,
    )
    with pytest.raises(ServiceException) as excinfo:
        complete_job(job=mock_response_jobs[0])

    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_COMPLETE_JOB
    assert job_key in excinfo.value.message


@responses.activate
def test_mark_job_as_failed_success(mock_config_instance):
    """Tests successfully marking jobs as failed."""
    job_key = "test-job-1"
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/{job_key}/failure",
        status=204,
    )
    mark_job_as_failed(
        job=mock_response_jobs[0],
        error_message="job-1 failed"
    )
    assert len(responses.calls) == 1


@responses.activate
def test_mark_job_as_failed_failure(mock_config_instance):
    """Tests failing marking jobs as failed."""
    job_key = "test-job-1"
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/{job_key}/failure",
        status=500,
    )
    with pytest.raises(ServiceException) as excinfo:
        mark_job_as_failed(
            job=mock_response_jobs[0],
            error_message="job-1 failed",
        )
    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_MARK_JOB_AS_FAILED
    assert job_key in excinfo.value.message


@responses.activate
def test_throw_job_error_success(mock_config_instance, camunda_headers):
    """Tests successfully throwing errors for jobs."""
    job_key = "test-job-1"
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/{job_key}/error",
        status=204,
    )
    err = CamundaBusinessException(
        error_code="ERROR_CODE_1", error_message="An error while executing job 1"
    )

    throw_error_for_job(
        job=mock_response_jobs[0], error=err
    )
    assert len(responses.calls) == 1


@responses.activate
def test_throw_job_error_failure(mock_config_instance, camunda_headers):
    """Tests failing throwing errors for jobs."""
    job_key = "test-job-1"
    responses.add(
        responses.POST,
        f"{mock_config_instance.api.base_url}/v2/jobs/{job_key}/error",
        status=400,
    )
    err = CamundaBusinessException(
        error_code="ERROR_CODE_1", error_message="An error while executing job 1"
    )
    with pytest.raises(ServiceException) as excinfo:
        throw_error_for_job(
            job=mock_response_jobs[0], error=err
        )
    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_FAILED_TO_THROW_JOB_ERROR
    assert job_key in excinfo.value.message


mock_partition = Partition(partitionId=1, role="leader", health="healthy")

mock_broker = Broker(
    nodeId=1,
    host="zeebe-broker-1",
    port=26500,
    partitions=[mock_partition],
    version="8.7.3",
)

mock_cluster_topology = ClusterTopology(
    brokers=[mock_broker],
    clusterSize=1,
    partitionsCount=1,
    replicationFactor=1,
    gatewayVersion="8.7.3",
)


@responses.activate
def test_get_cluster_topology_success(mock_config_instance, camunda_headers):
    """Tests successfully retrieving the cluster topology."""
    responses.add(
        responses.GET,
        f"{mock_config_instance.api.base_url}/v2/topology",
        body=mock_cluster_topology.model_dump_json(by_alias=True),
        status=200,
    )
    get_cluster_topology()
    assert len(responses.calls) == 1


@responses.activate
def test_get_cluster_topology_failure(mock_config_instance, camunda_headers):
    """Tests failing the retrieval of the cluster topology."""
    responses.add(
        responses.GET, f"{mock_config_instance.api.base_url}/v2/topology", status=503
    )

    with pytest.raises(ServiceException) as excinfo:
        get_cluster_topology()
    assert len(responses.calls) == 1
    assert excinfo.type is ServiceException
    assert excinfo.value.error_code == ErrorCode.C8_GET_CLUSTER_TOPOLOGY_FAILED
