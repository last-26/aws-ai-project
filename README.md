# AWS Doc QA

AI-powered Document Q&A system. Upload PDFs, ask questions, get answers powered by Claude on AWS Bedrock.

## Architecture

```
                         ┌──────────────┐
                         │  API Gateway │
                         │  POST /query │
                         └──────┬───────┘
                                │
                                ▼
┌─────────┐    S3 Event   ┌──────────────────┐     ┌──────────────────┐
│  S3     │──────────────▶│ document_processor│     │  query_handler   │
│ (PDFs)  │               │     Lambda       │     │     Lambda       │
└─────────┘               └────────┬─────────┘     └───────┬──────────┘
                                   │                       │
                                   ▼                       ▼
                          ┌────────────────┐       ┌───────────────┐
                          │  AWS Textract  │       │ AWS Bedrock   │
                          │  (async job)   │       │ (Claude)      │
                          └────────┬───────┘       └───────────────┘
                                   │
                              SNS notify
                                   │
                                   ▼
                          ┌────────────────────┐
                          │ textract_callback   │
                          │     Lambda          │
                          └────────┬────────────┘
                                   │
                                   ▼
                          ┌────────────────┐
                          │   DynamoDB     │◀──── (read by query_handler)
                          │  (documents)   │
                          └────────────────┘
```

## Flow

1. Upload a PDF to the S3 bucket
2. `document_processor` Lambda triggers, starts an async Textract job
3. Textract extracts text and notifies via SNS
4. `textract_callback` Lambda stores extracted text in DynamoDB
5. Call `POST /query` with `{"document_id": "...", "question": "..."}` to ask questions
6. `query_handler` Lambda retrieves text from DynamoDB, sends to Claude via Bedrock, returns the answer

## Prerequisites

- AWS CLI configured with credentials
- Python 3.12+
- Node.js (for AWS CDK CLI)
- AWS CDK CLI: `npm install -g aws-cdk`
- Enable Claude model access in AWS Bedrock console (eu-central-1)

## Setup

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements-dev.txt

# Build Lambda layer
pip install -r requirements.txt -t lambdas/layer/python/

# Bootstrap CDK (first time only)
cd cdk
cdk bootstrap

# Deploy
cdk deploy
```

## Usage

```bash
# Upload a PDF
aws s3 cp document.pdf s3://doc-qa-uploads-<ACCOUNT_ID>/document.pdf

# Ask a question (after processing completes)
curl -X POST https://<API_ID>.execute-api.eu-central-1.amazonaws.com/prod/query \
  -H "Content-Type: application/json" \
  -d '{"document_id": "document.pdf", "question": "What is this document about?"}'
```

## Testing

```bash
pytest tests/
```

## Project Structure

```
aws-doc-qa/
├── lambdas/
│   ├── document_processor/   # S3 trigger → Textract
│   ├── textract_callback/    # Textract result → DynamoDB
│   ├── query_handler/        # API Gateway → Bedrock Claude
│   └── layer/                # Shared Lambda layer
├── cdk/                      # AWS CDK infrastructure
├── tests/                    # Unit tests
├── requirements.txt          # Lambda runtime dependencies
└── requirements-dev.txt      # Dev/CDK dependencies
```
