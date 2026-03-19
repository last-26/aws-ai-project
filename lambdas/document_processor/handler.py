"""Lambda: Triggered by S3 upload, starts async Textract job."""

import json
import os
import urllib.parse

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

textract = boto3.client("textract")
dynamodb = boto3.resource("dynamodb")

DOCUMENT_TABLE = os.environ["DOCUMENT_TABLE"]
SNS_TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]
TEXTRACT_ROLE_ARN = os.environ["TEXTRACT_ROLE_ARN"]


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    table = dynamodb.Table(DOCUMENT_TABLE)

    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        logger.info("Processing upload", extra={"bucket": bucket, "key": key})

        # Start async Textract job
        response = textract.start_document_text_detection(
            DocumentLocation={"S3Object": {"Bucket": bucket, "Name": key}},
            NotificationChannel={
                "SNSTopicArn": SNS_TOPIC_ARN,
                "RoleArn": TEXTRACT_ROLE_ARN,
            },
        )

        job_id = response["JobId"]
        logger.info("Textract job started", extra={"job_id": job_id})

        # Store initial record in DynamoDB
        table.put_item(
            Item={
                "document_id": key,
                "job_id": job_id,
                "status": "PROCESSING",
                "s3_bucket": bucket,
                "s3_key": key,
            }
        )

    return {"statusCode": 200, "body": json.dumps({"message": "Processing started"})}
