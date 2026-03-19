# AWS Doc QA - Architecture Guide

## Overview
AI-powered Document Q&A system that allows users to upload PDFs, extracts text via AWS Textract, and answers questions using Claude on AWS Bedrock.

## Architecture Flow
1. User uploads PDF → S3 bucket (`doc-qa-uploads`)
2. S3 event triggers `document_processor` Lambda
3. Lambda calls AWS Textract (async) to extract text
4. Textract completion triggers `textract_callback` Lambda
5. Callback Lambda stores extracted text in DynamoDB (`doc-qa-documents` table)
6. User sends question via API Gateway → `query_handler` Lambda
7. Query handler retrieves document text from DynamoDB, sends to Bedrock (Claude), returns answer

## Key Components
- **lambdas/document_processor/**: Triggered by S3 upload, starts Textract job
- **lambdas/textract_callback/**: Processes Textract results, stores in DynamoDB
- **lambdas/query_handler/**: Handles Q&A requests via API Gateway + Bedrock
- **cdk/**: AWS CDK infrastructure (Python)
- **tests/**: Unit and integration tests

## AWS Services
- **S3**: PDF storage (`eu-central-1`)
- **Lambda**: Python 3.12 runtime
- **Textract**: Async document analysis
- **Bedrock**: Claude model for Q&A (anthropic.claude-3-sonnet-20240229-v1:0)
- **DynamoDB**: Document metadata + extracted text
- **API Gateway**: REST API for queries
- **SNS**: Textract job completion notifications

## Environment Variables (Lambda)
- `DOCUMENT_TABLE`: DynamoDB table name
- `UPLOAD_BUCKET`: S3 bucket name
- `SNS_TOPIC_ARN`: SNS topic for Textract callbacks
- `TEXTRACT_ROLE_ARN`: IAM role for Textract SNS publishing

## Commands
- `cdk deploy`: Deploy all infrastructure
- `cdk synth`: Synthesize CloudFormation template
- `pytest tests/`: Run tests
