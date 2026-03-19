"""Unit tests for query_handler Lambda."""

import json
import os

import pytest

os.environ["DOCUMENT_TABLE"] = "test-table"
os.environ["POWERTOOLS_SERVICE_NAME"] = "test"
os.environ["POWERTOOLS_TRACE_DISABLED"] = "true"


def test_missing_fields():
    """Should return 400 when document_id or question is missing."""
    from lambdas.query_handler.handler import lambda_handler

    event = {"body": json.dumps({"document_id": "test"})}
    result = lambda_handler(event, None)
    assert result["statusCode"] == 400


def test_invalid_json():
    """Should return 400 for invalid JSON body."""
    from lambdas.query_handler.handler import lambda_handler

    event = {"body": "not json"}
    result = lambda_handler(event, None)
    assert result["statusCode"] == 400
