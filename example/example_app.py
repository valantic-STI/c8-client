import logging.config
import os
import time

logging.config.fileConfig("logging-example.conf")

from dotenv import load_dotenv

from camunda_client.config import AuthConfig, SelfManagedAuthConfig, ApiConfig, JobConfig
from camunda_client.config import initialize_config, C8Config
from camunda_client.c8.worker import start_camunda_workers, stop_camunda_workers

from workers.example_worker import register_all_workers

log = logging.getLogger("camunda-8-client-example")


def configure():
    load_dotenv()
    initialize_config(
        config=C8Config(
            auth=AuthConfig(
                selfManaged=SelfManagedAuthConfig(
                    clientId=os.getenv("CAMUNDA_CLIENT_ID"),
                    clientSecret=os.getenv("CAMUNDA_CLIENT_SECRET"),
                    oidcTokenUrl=os.getenv("CAMUNDA_TOKEN_URL")
                )
            ),
            api=ApiConfig(
                baseUrl=os.getenv("CAMUNDA_API_BASE_URL"),
                job=JobConfig(
                    worker="c8-example-worker",
                    timeout=5000,
                )
            )
        )
    )


def application_loop():
    """
    Primary application loop that starts the Camunda job workers and the health busy-waits until a Keyboard interruption
    (Ctrl+C) is received or an exception occurs. Then, it stops the workers.
    """
    try:
        register_all_workers()
        start_camunda_workers()
        while True:
            time.sleep(2)
    except KeyboardInterrupt:
        log.info("Ctrl+C detected. Stopping application gracefully.")
    except Exception as e:
        log.critical(
            f"An unhandled exception occurred in the main application loop: {e}",
            exc_info=True,
        )
    finally:
        stop_camunda_workers()
        log.info("Application stopped.")


def app():
    configure()
    application_loop()


if __name__ == "__main__":
    app()
