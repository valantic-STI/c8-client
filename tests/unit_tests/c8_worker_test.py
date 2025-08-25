import time
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import responses
from pydantic import Field

from camunda_client.c8.models import ActivatedJob, ActivatedJobResponse
from camunda_client.c8.worker import CamundaWorkerManager, clear, camunda_worker, register_workers
from camunda_client.c8.worker.worker import add_job_worker
from camunda_client.config import ApiConfig
from camunda_client.error import ServiceException, ErrorCode, CamundaBusinessException
from camunda_client.utils import JsonBaseModel


@pytest.fixture
def mock_activated_job() -> ActivatedJob:
    return ActivatedJob(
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
    )


@pytest.fixture
def mock_activated_job_with_variables() -> ActivatedJob:
    return ActivatedJob(
        jobKey="test-job-2",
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
        variables={"OUTCOME": "FAIL"},
        tenantId="test-tenant-1",
    )


def lifecycle_test_worker(job: ActivatedJob):
    return {"result": "test-ok"}


def failing_lifecycle_test_worker(job: ActivatedJob):
    if job.variables is not None and job.variables.get("OUTCOME") == "FAIL":
        raise CamundaBusinessException(
            error_code="PROVOKED_FAIL", error_message="Error was provoked for test."
        )
    raise ValueError("Simulated worker processing error")


@pytest.fixture(autouse=True)
def reset_worker_manager_singleton():
    """
    Resets the CamundaWorkerManager singleton instance and internal handlers
    BEFORE each test to ensure test isolation.
    """
    clear()
    yield


class TestWorkerResponse(JsonBaseModel):
    result: str = Field(..., description="Test Result")


class TestWorkerLifecycle:

    def test_register_job_worker(self, caplog: pytest.LogCaptureFixture):
        @camunda_worker(job_type="worker-1", timeout=0)
        def worker_1(job: ActivatedJob) -> dict:
            return {"result": "success"}

        @camunda_worker(job_type="worker-2", timeout=0)
        def worker_2(job: ActivatedJob) -> TestWorkerResponse:
            return TestWorkerResponse(result="SUCCESS")

        register_workers()
        assert "Worker 'worker_1' registered for job type 'worker-1'" in caplog.text
        assert "Worker 'worker_2' registered for job type 'worker-2'" in caplog.text

    @responses.activate
    @patch("camunda_client.c8.worker.worker.activate_jobs")
    @patch("camunda_client.c8.worker.worker.complete_job")
    def test_start_and_stop_worker_success(
            self,
            mock_complete_job: MagicMock,
            mock_activate_jobs: MagicMock,
            mock_config_instance: ApiConfig,
            mock_activated_job: ActivatedJob,
            camunda_headers: dict,
            caplog: pytest.LogCaptureFixture,
    ):
        clear()
        job_type = "test-job-type"

        mock_activate_jobs.side_effect = [ActivatedJobResponse(jobs=[mock_activated_job])]
        manager = CamundaWorkerManager()
        add_job_worker(job_type, handler=lifecycle_test_worker)

        manager.start_workers()

        time.sleep(.2)

        manager.stop_workers()

        assert mock_activate_jobs.call_count >= 1

        mock_complete_job.assert_called_once_with(
            mock_activated_job,
            variables={"result": "test-ok"},
        )

        assert "Camunda worker manager initialized." in caplog.text
        assert f"Successfully completed job with key {mock_activated_job.job_key} of type {job_type}." in caplog.text

    @responses.activate
    @patch("camunda_client.c8.worker.worker.activate_jobs")
    @patch("camunda_client.c8.worker.worker.complete_job")
    @patch("camunda_client.c8.worker.worker.mark_job_as_failed")
    def test_start_and_stop_worker_job_activation_failure(
            self,
            mock_mark_job_as_failed: MagicMock,
            mock_complete_job: MagicMock,
            mock_activate_jobs: MagicMock,
            mock_config_instance: ApiConfig,
            mock_activated_job: ActivatedJob,
            camunda_headers: dict,
            caplog: pytest.LogCaptureFixture,
    ):
        clear()
        job_type = "test-job-type"
        error_code = ErrorCode.C8_FAILED_TO_ACTIVATE_JOBS
        error_message = "for testing."
        mock_activate_jobs.side_effect = ServiceException(
            error_code=error_code, parameters=[job_type, error_message]
        )
        manager = CamundaWorkerManager()
        add_job_worker(job_type, handler=lifecycle_test_worker)
        manager.start_workers()

        time.sleep(0.2)

        manager.stop_workers()

        mock_activate_jobs.assert_called()
        mock_complete_job.assert_not_called()
        mock_mark_job_as_failed.assert_not_called()

        assert (
                f"{error_code.name} -> Cannot activate job of type {job_type}: {error_message}"
                in caplog.text
        )

    @responses.activate
    @patch("camunda_client.c8.worker.worker.activate_jobs")
    @patch("camunda_client.c8.worker.worker.complete_job")
    @patch("camunda_client.c8.worker.worker.mark_job_as_failed")
    def test_start_and_stop_worker_job_completion_failure(
            self,
            mock_mark_job_as_failed: MagicMock,
            mock_complete_job: MagicMock,
            mock_activate_jobs: MagicMock,
            mock_config_instance: ApiConfig,
            mock_activated_job: ActivatedJob,
            camunda_headers: dict,
            caplog: pytest.LogCaptureFixture,
    ):
        clear()
        job_type = "test-job-type"
        error_code = ErrorCode.C8_FAILED_TO_COMPLETE_JOB
        error_message = "for testing."
        mock_activate_jobs.side_effect = [ActivatedJobResponse(jobs=[mock_activated_job])]
        mock_complete_job.side_effect = ServiceException(
            error_code=error_code,
            parameters=[job_type, mock_activated_job.job_key, error_message],
        )
        manager = CamundaWorkerManager()
        add_job_worker(job_type, handler=lifecycle_test_worker)
        manager.start_workers()

        time.sleep(0.2)

        manager.stop_workers()

        mock_activate_jobs.assert_called()
        mock_complete_job.assert_called()
        mock_mark_job_as_failed.assert_not_called()

        assert (
                f"{error_code.name} -> Cannot complete job of type {job_type} and key {mock_activated_job.job_key}: {error_message}"
                in caplog.text
        )

    @responses.activate
    @patch("camunda_client.c8.worker.worker.activate_jobs")
    @patch("camunda_client.c8.worker.worker.complete_job")
    @patch("camunda_client.c8.worker.worker.throw_error_for_job")
    def test_start_and_stop_worker_throw_on_business_error(
            self,
            throw_error_for_job: MagicMock,
            mock_complete_job: MagicMock,
            mock_activate_jobs: MagicMock,
            mock_config_instance: ApiConfig,
            mock_activated_job_with_variables: ActivatedJob,
            camunda_headers: dict,
            caplog: pytest.LogCaptureFixture,
    ):
        job_type = "test-job-type"
        mock_activate_jobs.side_effect = [ActivatedJobResponse(jobs=[mock_activated_job_with_variables])]
        manager = CamundaWorkerManager()
        add_job_worker(job_type, handler=failing_lifecycle_test_worker)
        manager.start_workers()

        time.sleep(0.2)

        manager.stop_workers()

        mock_activate_jobs.assert_called()
        mock_complete_job.assert_not_called()
        throw_error_for_job.assert_called()

        assert f"A business error occurred while processing a job of type {job_type} and key {mock_activated_job_with_variables.job_key}: {ErrorCode.C8_JOB_WITH_ERROR} -> Error was provoked for test."
