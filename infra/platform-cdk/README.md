# CDK Platform Core

This directory contains the top-level CDK v2 stack for the `us-west-2` hybrid scan platform.

## What the stack provisions
- VPC with public edge subnets, private app subnets, and public worker subnets
- ECS cluster, `scan-api` service, `browser-worker` service, and `hardened-browser-worker` service
- S3 artifact bucket
- DynamoDB `scan-jobs` and `feedback` tables
- SQS scan queues and DLQs
- ECR repositories for the API and worker images
- HTTP ALB, CloudFront HTTPS proxy, and regional WAF on the ALB
- ECS autoscaling and basic CloudWatch alarms
- CloudFront origin custom header protection so the ALB only forwards requests that came through CloudFront

## Install and validate
```powershell
cd infra\platform-cdk
npm install
npx tsc -p tsconfig.json --noEmit
npx cdk synth
```

## Deploy with the `hackathon` profile
```powershell
$env:AWS_PROFILE="hackathon"
$env:CDK_DEFAULT_REGION="us-west-2"
npx cdk bootstrap aws://<account-id>/us-west-2
npx cdk deploy
```

## Optional context values
- `albCertificateArn`
- `cloudFrontCertificateArn`
- `domainName`
- `hostedZoneId`
- `hostedZoneName`
- `adminCallbackUrl`
- `adminLogoutUrl`

Example:
```powershell
npx cdk synth `
  -c albCertificateArn=arn:aws:acm:us-west-2:123456789012:certificate/abc `
  -c cloudFrontCertificateArn=arn:aws:acm:us-east-1:123456789012:certificate/def `
  -c domainName=scan.example.com `
  -c hostedZoneId=Z123456789 `
  -c hostedZoneName=example.com
```

## Current caveat
- If you want the scorer to work in ECS, provide `ScorerAssetsBucketName` and upload the required runtime bundle under `ScorerAssetsPrefix`:
  - `runtime-assets/scorer/epoch=4-step=6525.ckpt`
  - `runtime-assets/data/Word2Vec_model/word2vec_dom_tree.model`
  - `runtime-assets/data/Word2Vec_model/word2vec_domain_name.model`
  - `runtime-assets/data/utility/tags_html.pickle`
  - `runtime-assets/data/utility/attributes_html.pickle`
- Provide both `ApiKeySecretValue` and `OriginVerifyHeaderSecret` at deploy time. The first protects the public API surface, and the second prevents direct calls from bypassing CloudFront and hitting the ALB origin directly.
