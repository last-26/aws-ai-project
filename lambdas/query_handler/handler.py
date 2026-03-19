"""Lambda: Handles Q&A requests via API Gateway, queries Bedrock Claude."""

import json
import os

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

dynamodb = boto3.resource("dynamodb")
bedrock = boto3.client("bedrock-runtime")

DOCUMENT_TABLE = os.environ["DOCUMENT_TABLE"]


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    http_method = event.get("httpMethod", "POST")

    # GET /documents?document_id=xxx — lightweight status check
    if http_method == "GET":
        params = event.get("queryStringParameters") or {}
        document_id = params.get("document_id")
        if not document_id:
            return _response(400, {"error": "document_id query parameter is required"})

        table = dynamodb.Table(DOCUMENT_TABLE)
        result = table.get_item(Key={"document_id": document_id})
        item = result.get("Item")

        if not item:
            return _response(404, {"error": "Document not found"})

        return _response(200, {
            "document_id": document_id,
            "status": item.get("status", "UNKNOWN"),
        })

    # POST /query — Q&A with Bedrock
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return _response(400, {"error": "Invalid JSON body"})

    document_id = body.get("document_id")
    question = body.get("question")

    if not document_id or not question:
        return _response(400, {"error": "document_id and question are required"})

    # Fetch document from DynamoDB
    table = dynamodb.Table(DOCUMENT_TABLE)
    result = table.get_item(Key={"document_id": document_id})
    item = result.get("Item")

    if not item:
        return _response(404, {"error": "Document not found"})

    if item.get("status") != "READY":
        return _response(422, {"error": f"Document is still {item.get('status', 'UNKNOWN')}"})

    extracted_text = item.get("extracted_text", "")

    # Query Bedrock Claude
    answer = _ask_claude(extracted_text, question)

    return _response(200, {
        "document_id": document_id,
        "question": question,
        "answer": answer,
    })


def _ask_claude(document_text: str, question: str) -> str:
    """Send document text + question to Claude via Bedrock."""
    response = bedrock.invoke_model(
        modelId="eu.anthropic.claude-haiku-4-5-20251001-v1:0",
        contentType="application/json",
        accept="application/json",
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": (
                f"You are a helpful assistant. Answer the question based only on the "
                f"provided document. If the answer is not in the document, say so.\n\n"
                f"Document:\n{document_text}\n\n"
                f"Question: {question}"
            )}],
        }),
    )

    result = json.loads(response["body"].read())
    return result["content"][0]["text"]


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
