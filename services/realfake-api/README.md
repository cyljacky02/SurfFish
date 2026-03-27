# SurfFish Serverless API

This folder contains a production-shaped AWS SAM stack for deploying the SurfFish API path without Playwright.

## Target Architecture

- Amazon API Gateway HTTP API
- AWS Lambda (`python3.12`, `arm64`)
- Amazon Bedrock `Converse`
- Amazon S3 direct uploads for screenshots
- Amazon DynamoDB on-demand response cache
- Optional DynamoDB blacklist precheck from the `services/blacklist-ingestion` stack

```mermaid
flowchart LR
    Client["Frontend / Caller"] --> Api["API Gateway HTTP API"]
    Client --> Presign["POST /uploads/presign"]
    Presign --> S3["S3 uploads bucket"]
    Client --> Analyze["POST /analyze"]
    Api --> Lambda["Lambda analyze handler"]
    Lambda --> Cache["DynamoDB cache"]
    Lambda --> Lookup["Optional blacklist lookup table"]
    Lambda --> Web["Target website fetch"]
    Lambda --> Bedrock["Amazon Bedrock Converse"]
```

## What This Stack Deploys

- One HTTP API with:
  - `GET /healthz`
  - `POST /uploads/presign`
  - `POST /analyze`
  - `POST /analyze-email`
- One Lambda function that handles all routes
- One DynamoDB table for response caching with TTL
- One S3 bucket for direct uploads, unless you provide an existing bucket
- One CloudWatch Logs group for Lambda and one for API access logs

## Key Parameters

- `BedrockModelId`
  - Accepts either a base model ID like `moonshotai.kimi-k2.5` or an application inference profile ARN/ID.
- `BlacklistLookupTableName` and `BlacklistLookupTableArn`
  - Point these at the lookup table from `services/blacklist-ingestion` if you want a cheap exact-match precheck.
- `EnableWhoisLookup`
  - Defaults to `false` because WHOIS lookups are usually the least predictable part of the synchronous request path.

## Deploy

Prerequisites:

- AWS CLI configured for the target account
- AWS SAM CLI installed
- Amazon Bedrock model access already enabled for the model or inference profile you plan to use

Commands:

```powershell
cd services\realfake-api
sam build
sam deploy --guided
```

Suggested guided inputs:

- Stack name: `surffish-api`
- Region: the region where you want API Gateway, Lambda, S3, and DynamoDB
- `BedrockRegion`: the Bedrock runtime region for your chosen model, for example `us-west-2`
- `BedrockModelId`: start with `moonshotai.kimi-k2.5` or your application inference profile
- `ExistingUploadsBucketName`: leave blank unless you already have a shared uploads bucket
- `BlacklistLookupTableName` / `BlacklistLookupTableArn`: leave blank unless the blacklist ingestion stack is already deployed

## API Shapes

### `POST /uploads/presign`

Request:

```json
{
  "filename": "capture.png",
  "content_type": "image/png"
}
```

### `POST /analyze`

Request using S3 upload:

```json
{
  "url": "https://example.com",
  "screenshot_s3_key": "uploads/2026/03/26/....png"
}
```

Backward-compatible request using inline base64:

```json
{
  "url": "https://example.com",
  "screenshot": "iVBORw0KGgoAAA..."
}
```

### `POST /analyze-email`

```json
{
  "provider": "gmail",
  "page_url": "https://mail.google.com/mail/u/0/#inbox/...",
  "sender_name": "Example Support",
  "sender_email": "alerts@example.com",
  "subject": "Reset your password",
  "body_text": "Click the secure link below...",
  "links": [
    {
      "text": "Reset password",
      "href": "https://example.com/reset"
    }
  ],
  "attachments": [],
  "warnings": [],
  "screenshot_s3_key": "uploads/2026/03/27/....jpg",
  "screenshot_format": "jpeg"
}
```

## Notes

- This stack intentionally uses HTTP API instead of REST API because the SurfFish path is a simple Lambda proxy API and HTTP API is the lower-cost fit.
- The synchronous request path still depends on network fetches and Bedrock latency, so keep prompts tight and your `maxTokens` conservative.
- If you need full Bedrock usage tracking and chargeback, create an application inference profile and pass that value as `BedrockModelId`.
- Bedrock invocation logging is not created by this template; enable it separately after deploy if you want full request/response observability.

Official references used while shaping this stack:

- [API Gateway HTTP API quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html)
- [AWS Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html)
- [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html)
- [Amazon Bedrock inference profiles](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles.html)
- [Amazon Bedrock invocation logging](https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html)
- [S3 presigned upload docs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/PresignedUrlUploadObject.html)

