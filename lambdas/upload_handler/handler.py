"""Lambda: Generates presigned URL for S3 PDF uploads."""

import json
import os
import uuid

import boto3
from botocore.config import Config
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

UPLOAD_BUCKET = os.environ["UPLOAD_BUCKET"]
REGION = os.environ.get("AWS_REGION", "eu-central-1")

s3 = boto3.client("s3", region_name=REGION, config=Config(s3={"addressing_style": "path"}))


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return _response(400, {"error": "Invalid JSON body"})

    filename = body.get("filename")
    if not filename:
        return _response(400, {"error": "filename is required"})

    if not filename.lower().endswith(".pdf"):
        return _response(400, {"error": "Only PDF files are allowed"})

    # Use UUID prefix to avoid collisions, keep original filename
    document_id = f"{uuid.uuid4().hex[:8]}_{filename}"

    presigned_url = s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": UPLOAD_BUCKET,
            "Key": document_id,
        },
        ExpiresIn=300,
    )

    return _response(200, {
        "upload_url": presigned_url,
        "document_id": document_id,
    })


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
