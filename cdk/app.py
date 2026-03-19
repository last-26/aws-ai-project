#!/usr/bin/env python3
"""CDK app entry point for AWS Doc QA."""

import aws_cdk as cdk

from doc_qa_stack import DocQaStack

app = cdk.App()
DocQaStack(app, "DocQaStack", env=cdk.Environment(region="eu-central-1"))
app.synth()
