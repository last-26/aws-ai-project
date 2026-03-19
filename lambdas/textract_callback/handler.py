"""Lambda: Processes Textract completion, stores extracted text in DynamoDB."""

import json
import os

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

textract = boto3.client("textract")
dynamodb = boto3.resource("dynamodb")

DOCUMENT_TABLE = os.environ["DOCUMENT_TABLE"]


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    table = dynamodb.Table(DOCUMENT_TABLE)

    for record in event["Records"]:
        message = json.loads(record["Sns"]["Message"])
        job_id = message["JobId"]
        status = message["Status"]

        logger.info("Textract callback", extra={"job_id": job_id, "status": status})

        if status != "SUCCEEDED":
            logger.error("Textract job failed", extra={"job_id": job_id})
            _update_status(table, job_id, "FAILED")
            continue

        # Collect all pages of text
        extracted_text = _get_full_text(job_id)

        # Update DynamoDB with extracted text
        _update_document(table, job_id, extracted_text)

    return {"statusCode": 200}


def _get_full_text(job_id: str) -> str:
    """Paginate through Textract results and concatenate all text."""
    pages = []
    next_token = None

    while True:
        kwargs = {"JobId": job_id}
        if next_token:
            kwargs["NextToken"] = next_token

        response = textract.get_document_text_detection(**kwargs)

        for block in response["Blocks"]:
            if block["BlockType"] == "LINE":
                pages.append(block["Text"])

        next_token = response.get("NextToken")
        if not next_token:
            break

    return "\n".join(pages)


def _update_status(table, job_id: str, status: str):
    """Update document status by job_id."""
    # Query by job_id GSI to find the document
    response = table.scan(
        FilterExpression="job_id = :jid",
        ExpressionAttributeValues={":jid": job_id},
    )
    for item in response.get("Items", []):
        table.update_item(
            Key={"document_id": item["document_id"]},
            UpdateExpression="SET #s = :s",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": status},
        )


def _update_document(table, job_id: str, text: str):
    """Store extracted text and mark document as ready."""
    response = table.scan(
        FilterExpression="job_id = :jid",
        ExpressionAttributeValues={":jid": job_id},
    )
    for item in response.get("Items", []):
        table.update_item(
            Key={"document_id": item["document_id"]},
            UpdateExpression="SET #s = :s, extracted_text = :t",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": "READY", ":t": text},
        )
        logger.info("Document ready", extra={"document_id": item["document_id"]})
