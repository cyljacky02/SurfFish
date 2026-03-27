#!/usr/bin/env node
import "source-map-support/register";
import * as cdk from "aws-cdk-lib";
import { HybridScanPlatformStack } from "../lib/scan-platform-stack";

const app = new cdk.App();

new HybridScanPlatformStack(app, "HybridScanPlatformStack", {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION ?? "us-west-2",
  },
  description: "Hybrid AWS scan platform core stack for scan-api, browser workers, and shared platform services.",
});
