"""Unit tests for query_handler Lambda."""

import json
import os
from dataclasses import dataclass, field

os.environ["DOCUMENT_TABLE"] = "test-table"
os.environ["POWERTOOLS_SERVICE_NAME"] = "test"
os.environ["POWERTOOLS_TRACE_DISABLED"] = "true"


@dataclass
class FakeLambdaContext:
    function_name: str = "test-func"
    memory_limit_in_mb: int = 128
    invoked_function_arn: str = "arn:aws:lambda:eu-central-1:123456789:function:test-func"
    aws_request_id: str = "test-request-id"


def test_missing_fields():
    """Should return 400 when document_id or question is missing."""
    from lambdas.query_handler.handler import lambda_handler

    event = {"body": json.dumps({"document_id": "test"})}
    result = lambda_handler(event, FakeLambdaContext())
    assert result["statusCode"] == 400


def test_invalid_json():
    """Should return 400 for invalid JSON body."""
    from lambdas.query_handler.handler import lambda_handler

    event = {"body": "not json"}
    result = lambda_handler(event, FakeLambdaContext())
    assert result["statusCode"] == 400


def test_missing_body():
    """Should return 400 when body is empty."""
    from lambdas.query_handler.handler import lambda_handler

    event = {}
    result = lambda_handler(event, FakeLambdaContext())
    assert result["statusCode"] == 400
