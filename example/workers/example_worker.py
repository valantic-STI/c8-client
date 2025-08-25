from pydantic import Field

from camunda_client.c8.api import publish_message
from camunda_client.c8.models import ActivatedJob
from camunda_client.c8.models import PublishMessageRequest
from camunda_client.c8.worker import camunda_worker, register_workers
from camunda_client.error import CamundaBusinessException
from camunda_client.utils import JsonBaseModel

"""
Instance Data to test multiple flow nodes:
1. {"sendMessage": true}
2. {"sendMessage": true, "messageContent" : {"MESSAGE_CODE" : "THROW_ERROR", "MESSAGE_KEY" : "message-from-worker-1"}}


"""


# 1. Instance Data: {"sendMessage": true}

class ExampleJobResponse(JsonBaseModel):
    result_code: str = Field(..., alias="resultCode")
    job_type: str = Field(..., alias="jobType")


@camunda_worker(job_type="job-type-1", polling_interval=5000)
def example_worker_1(job: ActivatedJob) -> dict:
    send_message = job.variables.get("sendMessage")
    message_variables = job.variables.get("messageContent") or {"MESSAGE_CODE": "Hello from Worker 1",
                                                                "MESSAGE_KEY": "message-from-worker-1"}
    if send_message is not None and send_message:
        publish_message(
            PublishMessageRequest(
                name="worker-1-message",
                correlationKey=message_variables["MESSAGE_KEY"],
                variables=message_variables
            )
        )

    return {"result": f"Successfully completed job {job.job_key}"}


@camunda_worker(job_type="job-type-2", timeout=2000, polling_interval=5000)
def example_worker_2(job: ActivatedJob, ) -> ExampleJobResponse:
    response = ExampleJobResponse(
        resultCode="SUCCESS",
        jobType=job.job_type
    )
    return response


@camunda_worker(job_type="job-type-3", polling_interval=5000)
def example_worker_3(job: ActivatedJob) -> dict:
    if job.variables.get("MESSAGE_CODE") == "THROW_ERROR":
        raise CamundaBusinessException(error_code="worker-3-end-error",
                                       error_message=f"Cannot execute job {job.job_key}")
    return {"result-3": f"Got message {job.variables["message_note"]} in Worker 3"}


def register_all_workers():
    register_workers()
