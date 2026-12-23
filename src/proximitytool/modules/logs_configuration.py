from pathlib import Path
import logging

folder = Path("logs")
log_file = "logs/data_logs.log"

logs_output = Path("logs")
logs_output.mkdir(parents=True, exist_ok=True)

def configure_logging():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",        # handlers=[logging.FileHandler(log_file), logging.StreamHandler()]
        handlers=[logging.FileHandler(log_file)]
    )