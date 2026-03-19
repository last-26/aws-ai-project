"""CDK Stack: All infrastructure for the Doc QA system."""

from aws_cdk import (
    Duration,
    RemovalPolicy,
    Stack,
    aws_apigateway as apigw,
    aws_dynamodb as dynamodb,
    aws_iam as iam,
    aws_lambda as _lambda,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
)
from constructs import Construct


class DocQaStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # S3 Bucket for PDF uploads
        upload_bucket = s3.Bucket(
            self, "UploadBucket",
            bucket_name=f"doc-qa-uploads-{self.account}",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
            cors=[s3.CorsRule(
                allowed_methods=[s3.HttpMethods.PUT],
                allowed_origins=["*"],
                allowed_headers=["*"],
                max_age=300,
            )],
        )

        # DynamoDB table for documents
        document_table = dynamodb.Table(
            self, "DocumentTable",
            table_name="doc-qa-documents",
            partition_key=dynamodb.Attribute(
                name="document_id", type=dynamodb.AttributeType.STRING
            ),
            removal_policy=RemovalPolicy.DESTROY,
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
        )

        # SNS topic for Textract completion notifications
        textract_topic = sns.Topic(self, "TextractTopic", topic_name="doc-qa-textract")

        # IAM role for Textract to publish to SNS
        textract_sns_role = iam.Role(
            self, "TextractSnsRole",
            assumed_by=iam.ServicePrincipal("textract.amazonaws.com"),
        )
        textract_topic.grant_publish(textract_sns_role)

        # Lambda layer with shared dependencies
        lambda_layer = _lambda.LayerVersion(
            self, "DepsLayer",
            code=_lambda.Code.from_asset("../lambdas/layer"),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_12],
            description="Shared dependencies for Doc QA lambdas",
        )

        # --- Document Processor Lambda ---
        document_processor = _lambda.Function(
            self, "DocumentProcessor",
            function_name="doc-qa-document-processor",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=_lambda.Code.from_asset("../lambdas/document_processor"),
            timeout=Duration.seconds(30),
            environment={
                "DOCUMENT_TABLE": document_table.table_name,
                "SNS_TOPIC_ARN": textract_topic.topic_arn,
                "TEXTRACT_ROLE_ARN": textract_sns_role.role_arn,
                "POWERTOOLS_SERVICE_NAME": "document_processor",
            },
            layers=[lambda_layer],
        )

        # S3 trigger
        upload_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(document_processor),
            s3.NotificationKeyFilter(suffix=".pdf"),
        )

        upload_bucket.grant_read(document_processor)
        document_table.grant_write_data(document_processor)
        document_processor.add_to_role_policy(
            iam.PolicyStatement(
                actions=["textract:StartDocumentTextDetection"],
                resources=["*"],
            )
        )
        document_processor.add_to_role_policy(
            iam.PolicyStatement(
                actions=["iam:PassRole"],
                resources=[textract_sns_role.role_arn],
            )
        )

        # --- Textract Callback Lambda ---
        textract_callback = _lambda.Function(
            self, "TextractCallback",
            function_name="doc-qa-textract-callback",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=_lambda.Code.from_asset("../lambdas/textract_callback"),
            timeout=Duration.minutes(5),
            environment={
                "DOCUMENT_TABLE": document_table.table_name,
                "POWERTOOLS_SERVICE_NAME": "textract_callback",
            },
            layers=[lambda_layer],
        )

        textract_topic.add_subscription(subs.LambdaSubscription(textract_callback))
        document_table.grant_read_write_data(textract_callback)
        textract_callback.add_to_role_policy(
            iam.PolicyStatement(
                actions=["textract:GetDocumentTextDetection"],
                resources=["*"],
            )
        )

        # --- Query Handler Lambda ---
        query_handler = _lambda.Function(
            self, "QueryHandler",
            function_name="doc-qa-query-handler",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=_lambda.Code.from_asset("../lambdas/query_handler"),
            timeout=Duration.seconds(60),
            environment={
                "DOCUMENT_TABLE": document_table.table_name,
                "POWERTOOLS_SERVICE_NAME": "query_handler",
            },
            layers=[lambda_layer],
        )

        document_table.grant_read_data(query_handler)
        query_handler.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel"],
                resources=[
                    f"arn:aws:bedrock:{self.region}:{self.account}:inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0",
                    f"arn:aws:bedrock:*::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0",
                ],
            )
        )

        # --- Upload Handler Lambda ---
        upload_handler = _lambda.Function(
            self, "UploadHandler",
            function_name="doc-qa-upload-handler",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=_lambda.Code.from_asset("../lambdas/upload_handler"),
            timeout=Duration.seconds(10),
            environment={
                "UPLOAD_BUCKET": upload_bucket.bucket_name,
                "POWERTOOLS_SERVICE_NAME": "upload_handler",
            },
            layers=[lambda_layer],
        )

        upload_bucket.grant_put(upload_handler)

        # API Gateway
        api = apigw.RestApi(
            self, "DocQaApi",
            rest_api_name="Doc QA API",
            description="REST API for document Q&A",
        )

        query_resource = api.root.add_resource("query")
        query_resource.add_method(
            "POST", apigw.LambdaIntegration(query_handler)
        )
        query_resource.add_cors_preflight(allow_origins=["*"], allow_methods=["POST"])

        upload_resource = api.root.add_resource("upload")
        upload_resource.add_method(
            "POST", apigw.LambdaIntegration(upload_handler)
        )
        upload_resource.add_cors_preflight(allow_origins=["*"], allow_methods=["POST"])

        documents_resource = api.root.add_resource("documents")
        documents_resource.add_method(
            "GET", apigw.LambdaIntegration(query_handler)
        )
        documents_resource.add_cors_preflight(allow_origins=["*"], allow_methods=["GET"])
