import logging

from fastapi import FastAPI

logger = logging.getLogger(__name__)

app = FastAPI(title="ostrovok-blog-api")
# TODO: include api routers

setup_logging()
