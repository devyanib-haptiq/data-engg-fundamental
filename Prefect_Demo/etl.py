from prefect import flow, task, get_run_logger
import time


@task
def extract():
    logger = get_run_logger()
    logger.info("Starting Extract Task...")
    time.sleep(2)
    logger.info("Data extracted successfully.")


@task
def transform():
    logger = get_run_logger()
    logger.info("Starting Transform Task...")
    time.sleep(2)
    logger.info("Data transformed successfully.")


@task
def load():
    logger = get_run_logger()
    logger.info("Starting Load Task...")
    time.sleep(2)
    logger.info("Data loaded successfully.")


@flow
def etl():
    logger = get_run_logger()

    logger.info("ETL Flow Started")

    
    extract()
    transform()
    load()

    logger.info("ETL Flow Completed Successfully")


if __name__ == "__main__":
    etl()