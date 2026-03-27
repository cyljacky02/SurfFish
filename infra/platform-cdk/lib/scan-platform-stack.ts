import * as cdk from "aws-cdk-lib";
import {
  aws_applicationautoscaling as appscaling,
  aws_cloudfront as cloudfront,
  aws_cloudfront_origins as origins,
  aws_dynamodb as dynamodb,
  aws_ec2 as ec2,
  aws_ecr as ecr,
  aws_ecs as ecs,
  aws_elasticloadbalancingv2 as elbv2,
  aws_iam as iam,
  aws_logs as logs,
  aws_s3 as s3,
  aws_sqs as sqs,
  aws_wafv2 as wafv2,
  Duration,
  RemovalPolicy,
  Stack,
  StackProps,
  CfnOutput,
  CfnParameter,
} from "aws-cdk-lib";
import { Construct } from "constructs";

export class HybridScanPlatformStack extends Stack {
  constructor(scope: Construct, id: string, props?: StackProps) {
    super(scope, id, props);

    const projectName = new CfnParameter(this, "ProjectName", {
      type: "String",
      default: "hybrid-scan-platform",
    });
    const blacklistLookupTableName = new CfnParameter(this, "BlacklistLookupTableName", {
      type: "String",
      default: "",
    });
    const visualAnalyzerMode = new CfnParameter(this, "VisualAnalyzerMode", {
      type: "String",
      default: "lambda",
      allowedValues: ["lambda", "http"],
    });
    const visualAnalyzerLambdaName = new CfnParameter(this, "VisualAnalyzerLambdaName", {
      type: "String",
      default: "",
    });
    const visualAnalyzerApiUrl = new CfnParameter(this, "VisualAnalyzerApiUrl", {
      type: "String",
      default: "",
    });
    const scanApiImageTag = new CfnParameter(this, "ScanApiImageTag", {
      type: "String",
      default: "latest",
    });
    const browserWorkerImageTag = new CfnParameter(this, "BrowserWorkerImageTag", {
      type: "String",
      default: "latest",
    });
    const scanApiDesiredCount = new CfnParameter(this, "ScanApiDesiredCount", {
      type: "Number",
      default: 0,
      description: "Desired task count for scan-api. Set to 0 for initial bootstrap before pushing images.",
    });
    const browserWorkerDesiredCount = new CfnParameter(this, "BrowserWorkerDesiredCount", {
      type: "Number",
      default: 0,
      description: "Desired task count for browser-worker.",
    });
    const hardenedWorkerDesiredCount = new CfnParameter(this, "HardenedWorkerDesiredCount", {
      type: "Number",
      default: 0,
      description: "Desired task count for hardened-browser-worker.",
    });
    const scorerEnabled = new CfnParameter(this, "ScorerEnabled", {
      type: "String",
      default: "false",
      allowedValues: ["true", "false"],
      description: "Enable SpecularNet/DOM scorer. Set false if runtime assets are not available yet.",
    });
    const originVerifyHeaderSecret = new CfnParameter(this, "OriginVerifyHeaderSecret", {
      type: "String",
      noEcho: true,
      default: "hackathon-origin-secret",
      description: "Secret value that CloudFront sends to ALB to prevent direct origin access.",
    });
    const scorerAssetsBucketName = new CfnParameter(this, "ScorerAssetsBucketName", {
      type: "String",
      default: "",
      description: "Optional S3 bucket containing scorer checkpoint and preprocessing assets.",
    });
    const scorerAssetsPrefix = new CfnParameter(this, "ScorerAssetsPrefix", {
      type: "String",
      default: "runtime-assets",
      description: "Prefix inside the scorer assets bucket for model and preprocessing files.",
    });
    const apiKeySecretValue = new CfnParameter(this, "ApiKeySecretValue", {
      type: "String",
      noEcho: true,
      default: "hackathon-mvp-key",
      description: "Shared X-API-Key value used by the Chrome extension and API.",
    });

    const vpc = new ec2.Vpc(this, "PlatformVpc", {
      maxAzs: 2,
      natGateways: 1,
      subnetConfiguration: [
        {
          name: "public-edge",
          subnetType: ec2.SubnetType.PUBLIC,
          cidrMask: 24,
        },
        {
          name: "private-app",
          subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS,
          cidrMask: 24,
        },
        {
          name: "public-workers",
          subnetType: ec2.SubnetType.PUBLIC,
          cidrMask: 24,
        },
      ],
    });

    const cluster = new ecs.Cluster(this, "Cluster", {
      vpc,
      containerInsightsV2: ecs.ContainerInsights.ENHANCED,
      clusterName: `${projectName.valueAsString}-cluster`,
    });

    const artifactsBucket = new s3.Bucket(this, "ArtifactsBucket", {
      bucketName: undefined,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true,
      versioned: true,
      lifecycleRules: [
        {
          id: "ExpireUploads",
          prefix: "uploads/",
          enabled: true,
          expiration: Duration.days(7),
        },
        {
          id: "ExpireEmailJobArtifacts",
          prefix: "jobs-email/",
          enabled: true,
          expiration: Duration.days(3),
        },
        {
          id: "ExpireJobArtifacts",
          prefix: "jobs/",
          enabled: true,
          expiration: Duration.days(30),
        },
      ],
      removalPolicy: RemovalPolicy.RETAIN,
      autoDeleteObjects: false,
    });

    const scanJobsTable = new dynamodb.Table(this, "ScanJobsTable", {
      partitionKey: { name: "job_id", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      timeToLiveAttribute: "ttl",
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      removalPolicy: RemovalPolicy.RETAIN,
    });

    const feedbackTable = new dynamodb.Table(this, "FeedbackTable", {
      partitionKey: { name: "feedback_id", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      removalPolicy: RemovalPolicy.RETAIN,
    });

    const scanJobsDlq = new sqs.Queue(this, "ScanJobsDlq", {
      retentionPeriod: Duration.days(14),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
    });
    const scanJobsQueue = new sqs.Queue(this, "ScanJobsQueue", {
      visibilityTimeout: Duration.minutes(5),
      retentionPeriod: Duration.days(4),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
      deadLetterQueue: {
        queue: scanJobsDlq,
        maxReceiveCount: 5,
      },
    });
    const hardenedJobsDlq = new sqs.Queue(this, "HardenedJobsDlq", {
      retentionPeriod: Duration.days(14),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
    });
    const hardenedJobsQueue = new sqs.Queue(this, "HardenedJobsQueue", {
      visibilityTimeout: Duration.minutes(8),
      retentionPeriod: Duration.days(4),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
      deadLetterQueue: {
        queue: hardenedJobsDlq,
        maxReceiveCount: 5,
      },
    });

    const scanApiRepo = new ecr.Repository(this, "ScanApiRepo", {
      repositoryName: `${projectName.valueAsString}/scan-api`,
      imageScanOnPush: true,
      removalPolicy: RemovalPolicy.RETAIN,
      lifecycleRules: [{ maxImageCount: 20 }],
    });
    const browserWorkerRepo = new ecr.Repository(this, "BrowserWorkerRepo", {
      repositoryName: `${projectName.valueAsString}/browser-worker`,
      imageScanOnPush: true,
      removalPolicy: RemovalPolicy.RETAIN,
      lifecycleRules: [{ maxImageCount: 20 }],
    });

    const apiTaskRole = new iam.Role(this, "ScanApiTaskRole", {
      assumedBy: new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
    });
    artifactsBucket.grantReadWrite(apiTaskRole);
    scanJobsTable.grantReadWriteData(apiTaskRole);
    feedbackTable.grantReadWriteData(apiTaskRole);
    scanJobsQueue.grantSendMessages(apiTaskRole);
    hardenedJobsQueue.grantSendMessages(apiTaskRole);
    apiTaskRole.addToPolicy(
      new iam.PolicyStatement({
        actions: ["lambda:InvokeFunction"],
        resources: ["*"],
      }),
    );
    if (scorerAssetsBucketName.valueAsString !== "") {
      apiTaskRole.addToPolicy(
        new iam.PolicyStatement({
          actions: ["s3:GetObject", "s3:ListBucket"],
          resources: [
            `arn:${this.partition}:s3:::${scorerAssetsBucketName.valueAsString}`,
            `arn:${this.partition}:s3:::${scorerAssetsBucketName.valueAsString}/*`,
          ],
        }),
      );
    }
    if (blacklistLookupTableName.valueAsString !== "") {
      apiTaskRole.addToPolicy(
        new iam.PolicyStatement({
          actions: ["dynamodb:GetItem"],
          resources: ["*"],
        }),
      );
    }

    const workerTaskRole = new iam.Role(this, "BrowserWorkerTaskRole", {
      assumedBy: new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
    });
    artifactsBucket.grantReadWrite(workerTaskRole);
    scanJobsTable.grantReadWriteData(workerTaskRole);
    feedbackTable.grantReadData(workerTaskRole);
    scanJobsQueue.grantConsumeMessages(workerTaskRole);
    hardenedJobsQueue.grantConsumeMessages(workerTaskRole);
    hardenedJobsQueue.grantSendMessages(workerTaskRole);
    workerTaskRole.addToPolicy(
      new iam.PolicyStatement({
        actions: ["lambda:InvokeFunction"],
        resources: ["*"],
      }),
    );
    if (scorerAssetsBucketName.valueAsString !== "") {
      workerTaskRole.addToPolicy(
        new iam.PolicyStatement({
          actions: ["s3:GetObject", "s3:ListBucket"],
          resources: [
            `arn:${this.partition}:s3:::${scorerAssetsBucketName.valueAsString}`,
            `arn:${this.partition}:s3:::${scorerAssetsBucketName.valueAsString}/*`,
          ],
        }),
      );
    }
    if (blacklistLookupTableName.valueAsString !== "") {
      workerTaskRole.addToPolicy(
        new iam.PolicyStatement({
          actions: ["dynamodb:GetItem"],
          resources: ["*"],
        }),
      );
    }

    const apiTaskDefinition = new ecs.FargateTaskDefinition(this, "ScanApiTaskDefinition", {
      cpu: 1024,
      memoryLimitMiB: 2048,
      runtimePlatform: {
        cpuArchitecture: ecs.CpuArchitecture.X86_64,
        operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
      },
      taskRole: apiTaskRole,
    });
    const apiLogGroup = new logs.LogGroup(this, "ScanApiLogGroup", {
      retention: logs.RetentionDays.TWO_WEEKS,
      removalPolicy: RemovalPolicy.DESTROY,
    });
    apiTaskDefinition.addContainer("ScanApiContainer", {
      image: ecs.ContainerImage.fromEcrRepository(scanApiRepo, scanApiImageTag.valueAsString),
      logging: ecs.LogDrivers.awsLogs({
        streamPrefix: "scan-api",
        logGroup: apiLogGroup,
      }),
      portMappings: [{ containerPort: 8000 }],
      environment: {
        AWS_REGION: this.region,
        SCAN_PLATFORM_ARTIFACTS_BUCKET: artifactsBucket.bucketName,
        SCAN_PLATFORM_JOBS_TABLE: scanJobsTable.tableName,
        SCAN_PLATFORM_FEEDBACK_TABLE: feedbackTable.tableName,
        SCAN_PLATFORM_SCAN_QUEUE_URL: scanJobsQueue.queueUrl,
        SCAN_PLATFORM_HARDENED_SCAN_QUEUE_URL: hardenedJobsQueue.queueUrl,
        SCAN_PLATFORM_BLACKLIST_LOOKUP_TABLE: blacklistLookupTableName.valueAsString,
        SCAN_PLATFORM_EMAIL_JOBS_PREFIX: "jobs-email",
        SCAN_PLATFORM_EMAIL_JOB_TTL_SECONDS: "86400",
        SCAN_PLATFORM_VISUAL_ANALYZER_MODE: visualAnalyzerMode.valueAsString,
        SCAN_PLATFORM_VISUAL_ANALYZER_LAMBDA: visualAnalyzerLambdaName.valueAsString,
        SCAN_PLATFORM_VISUAL_ANALYZER_API_URL: visualAnalyzerApiUrl.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_MODE: visualAnalyzerMode.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_LAMBDA: visualAnalyzerLambdaName.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_API_URL: visualAnalyzerApiUrl.valueAsString,
        SCAN_PLATFORM_API_KEY: apiKeySecretValue.valueAsString,
        SCAN_PLATFORM_ALLOWED_ORIGINS: "*",
        SCAN_PLATFORM_SCORER_ASSETS_BUCKET: scorerAssetsBucketName.valueAsString,
        SCAN_PLATFORM_SCORER_ASSETS_PREFIX: scorerAssetsPrefix.valueAsString,
        SCAN_PLATFORM_SCORER_ENABLED: scorerEnabled.valueAsString,
      },
      healthCheck: {
        command: [
          "CMD-SHELL",
          "python -c \"import urllib.request; urllib.request.urlopen('http://localhost:8000/health')\" || exit 1",
        ],
      },
    });

    const workerLogGroup = new logs.LogGroup(this, "BrowserWorkerLogGroup", {
      retention: logs.RetentionDays.TWO_WEEKS,
      removalPolicy: RemovalPolicy.DESTROY,
    });
    const workerTaskDefinition = new ecs.FargateTaskDefinition(this, "BrowserWorkerTaskDefinition", {
      cpu: 2048,
      memoryLimitMiB: 4096,
      runtimePlatform: {
        cpuArchitecture: ecs.CpuArchitecture.X86_64,
        operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
      },
      taskRole: workerTaskRole,
    });
    workerTaskDefinition.addContainer("BrowserWorkerContainer", {
      image: ecs.ContainerImage.fromEcrRepository(browserWorkerRepo, browserWorkerImageTag.valueAsString),
      logging: ecs.LogDrivers.awsLogs({
        streamPrefix: "browser-worker",
        logGroup: workerLogGroup,
      }),
      environment: {
        AWS_REGION: this.region,
        SCAN_PLATFORM_ARTIFACTS_BUCKET: artifactsBucket.bucketName,
        SCAN_PLATFORM_JOBS_TABLE: scanJobsTable.tableName,
        SCAN_PLATFORM_FEEDBACK_TABLE: feedbackTable.tableName,
        SCAN_PLATFORM_SCAN_QUEUE_URL: scanJobsQueue.queueUrl,
        SCAN_PLATFORM_HARDENED_SCAN_QUEUE_URL: hardenedJobsQueue.queueUrl,
        SCAN_PLATFORM_BLACKLIST_LOOKUP_TABLE: blacklistLookupTableName.valueAsString,
        SCAN_PLATFORM_EMAIL_JOBS_PREFIX: "jobs-email",
        SCAN_PLATFORM_EMAIL_JOB_TTL_SECONDS: "86400",
        SCAN_PLATFORM_VISUAL_ANALYZER_MODE: visualAnalyzerMode.valueAsString,
        SCAN_PLATFORM_VISUAL_ANALYZER_LAMBDA: visualAnalyzerLambdaName.valueAsString,
        SCAN_PLATFORM_VISUAL_ANALYZER_API_URL: visualAnalyzerApiUrl.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_MODE: visualAnalyzerMode.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_LAMBDA: visualAnalyzerLambdaName.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_API_URL: visualAnalyzerApiUrl.valueAsString,
        SCAN_PLATFORM_SCORER_ASSETS_BUCKET: scorerAssetsBucketName.valueAsString,
        SCAN_PLATFORM_SCORER_ASSETS_PREFIX: scorerAssetsPrefix.valueAsString,
        SCAN_PLATFORM_SCORER_ENABLED: scorerEnabled.valueAsString,
      },
    });

    const hardenedWorkerTaskDefinition = new ecs.FargateTaskDefinition(this, "HardenedWorkerTaskDefinition", {
      cpu: 2048,
      memoryLimitMiB: 4096,
      runtimePlatform: {
        cpuArchitecture: ecs.CpuArchitecture.X86_64,
        operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
      },
      taskRole: workerTaskRole,
    });
    hardenedWorkerTaskDefinition.addContainer("HardenedWorkerContainer", {
      image: ecs.ContainerImage.fromEcrRepository(browserWorkerRepo, browserWorkerImageTag.valueAsString),
      logging: ecs.LogDrivers.awsLogs({
        streamPrefix: "hardened-worker",
        logGroup: workerLogGroup,
      }),
      environment: {
        AWS_REGION: this.region,
        SCAN_PLATFORM_ARTIFACTS_BUCKET: artifactsBucket.bucketName,
        SCAN_PLATFORM_JOBS_TABLE: scanJobsTable.tableName,
        SCAN_PLATFORM_FEEDBACK_TABLE: feedbackTable.tableName,
        SCAN_PLATFORM_SCAN_QUEUE_URL: scanJobsQueue.queueUrl,
        SCAN_PLATFORM_HARDENED_SCAN_QUEUE_URL: hardenedJobsQueue.queueUrl,
        SCAN_PLATFORM_BLACKLIST_LOOKUP_TABLE: blacklistLookupTableName.valueAsString,
        SCAN_PLATFORM_EMAIL_JOBS_PREFIX: "jobs-email",
        SCAN_PLATFORM_EMAIL_JOB_TTL_SECONDS: "86400",
        SCAN_PLATFORM_VISUAL_ANALYZER_MODE: visualAnalyzerMode.valueAsString,
        SCAN_PLATFORM_VISUAL_ANALYZER_LAMBDA: visualAnalyzerLambdaName.valueAsString,
        SCAN_PLATFORM_VISUAL_ANALYZER_API_URL: visualAnalyzerApiUrl.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_MODE: visualAnalyzerMode.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_LAMBDA: visualAnalyzerLambdaName.valueAsString,
        SCAN_PLATFORM_EMAIL_ANALYZER_API_URL: visualAnalyzerApiUrl.valueAsString,
        SCAN_PLATFORM_WORKER_MODE: "hardened",
        SCAN_PLATFORM_SCORER_ASSETS_BUCKET: scorerAssetsBucketName.valueAsString,
        SCAN_PLATFORM_SCORER_ASSETS_PREFIX: scorerAssetsPrefix.valueAsString,
        SCAN_PLATFORM_SCORER_ENABLED: scorerEnabled.valueAsString,
      },
    });

    const apiSecurityGroup = new ec2.SecurityGroup(this, "ApiSecurityGroup", {
      vpc,
      allowAllOutbound: true,
    });
    const workerSecurityGroup = new ec2.SecurityGroup(this, "WorkerSecurityGroup", {
      vpc,
      allowAllOutbound: true,
    });
    const albSecurityGroup = new ec2.SecurityGroup(this, "AlbSecurityGroup", {
      vpc,
      allowAllOutbound: true,
    });
    albSecurityGroup.addIngressRule(ec2.Peer.anyIpv4(), ec2.Port.tcp(80));
    apiSecurityGroup.addIngressRule(albSecurityGroup, ec2.Port.tcp(8000));

    const apiService = new ecs.FargateService(this, "ScanApiService", {
      cluster,
      taskDefinition: apiTaskDefinition,
      desiredCount: scanApiDesiredCount.valueAsNumber,
      minHealthyPercent: scanApiDesiredCount.valueAsNumber > 0 ? 100 : 0,
      assignPublicIp: false,
      securityGroups: [apiSecurityGroup],
      vpcSubnets: { subnetGroupName: "private-app" },
      serviceName: `${projectName.valueAsString}-scan-api`,
    });

    const browserWorkerService = new ecs.FargateService(this, "BrowserWorkerService", {
      cluster,
      taskDefinition: workerTaskDefinition,
      desiredCount: browserWorkerDesiredCount.valueAsNumber,
      minHealthyPercent: 0,
      assignPublicIp: true,
      securityGroups: [workerSecurityGroup],
      vpcSubnets: { subnetGroupName: "public-workers" },
      serviceName: `${projectName.valueAsString}-browser-worker`,
    });

    const hardenedWorkerService = new ecs.FargateService(this, "HardenedWorkerService", {
      cluster,
      taskDefinition: hardenedWorkerTaskDefinition,
      desiredCount: hardenedWorkerDesiredCount.valueAsNumber,
      minHealthyPercent: 0,
      assignPublicIp: true,
      securityGroups: [workerSecurityGroup],
      vpcSubnets: { subnetGroupName: "public-workers" },
      serviceName: `${projectName.valueAsString}-hardened-browser-worker`,
    });

    const alb = new elbv2.ApplicationLoadBalancer(this, "PublicAlb", {
      vpc,
      internetFacing: true,
      securityGroup: albSecurityGroup,
      vpcSubnets: { subnetGroupName: "public-edge" },
      loadBalancerName: `${projectName.valueAsString}-alb`,
    });

    const targetGroup = new elbv2.ApplicationTargetGroup(this, "ScanApiTargetGroup", {
      vpc,
      port: 8000,
      protocol: elbv2.ApplicationProtocol.HTTP,
      targets: [apiService],
      healthCheck: {
        path: "/health",
        healthyHttpCodes: "200",
      },
      deregistrationDelay: Duration.seconds(30),
    });

    const originVerifyHeaderName = "X-Origin-Verify";
    const httpListener = alb.addListener("HttpListener", {
      port: 80,
      open: true,
      defaultAction: elbv2.ListenerAction.fixedResponse(403, {
        contentType: "application/json",
        messageBody: "{\"detail\":\"forbidden\"}",
      }),
    });
    httpListener.addAction("AllowCloudFrontToOrigin", {
      priority: 1,
      conditions: [elbv2.ListenerCondition.httpHeader(originVerifyHeaderName, [originVerifyHeaderSecret.valueAsString])],
      action: elbv2.ListenerAction.forward([targetGroup]),
    });

    const albWebAcl = new wafv2.CfnWebACL(this, "AlbWebAcl", {
      defaultAction: { allow: {} },
      scope: "REGIONAL",
      visibilityConfig: {
        cloudWatchMetricsEnabled: true,
        metricName: `${projectName.valueAsString}-alb-waf`,
        sampledRequestsEnabled: true,
      },
      rules: [
        {
          name: "AllowCloudFrontOriginHeader",
          priority: 0,
          action: { allow: {} },
          statement: {
            byteMatchStatement: {
              fieldToMatch: {
                singleHeader: {
                  Name: originVerifyHeaderName.toLowerCase(),
                },
              },
              positionalConstraint: "EXACTLY",
              searchString: originVerifyHeaderSecret.valueAsString,
              textTransformations: [
                {
                  priority: 0,
                  type: "NONE",
                },
              ],
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: `${projectName.valueAsString}-allow-origin-header`,
            sampledRequestsEnabled: true,
          },
        },
        {
          name: "AWSManagedCommonRules",
          priority: 1,
          overrideAction: { none: {} },
          statement: {
            managedRuleGroupStatement: {
              vendorName: "AWS",
              name: "AWSManagedRulesCommonRuleSet",
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: `${projectName.valueAsString}-common`,
            sampledRequestsEnabled: true,
          },
        },
      ],
    });
    new wafv2.CfnWebACLAssociation(this, "AlbWebAclAssociation", {
      resourceArn: alb.loadBalancerArn,
      webAclArn: albWebAcl.attrArn,
    });

    const apiResponseHeadersPolicy = new cloudfront.ResponseHeadersPolicy(this, "ApiCorsResponseHeadersPolicy", {
      comment: "Allow extension requests with X-API-Key and standard CORS methods.",
      corsBehavior: {
        accessControlAllowCredentials: false,
        accessControlAllowHeaders: ["*"],
        accessControlAllowMethods: ["GET", "POST", "OPTIONS", "PUT", "PATCH", "DELETE"],
        accessControlAllowOrigins: ["*"],
        accessControlExposeHeaders: ["*"],
        accessControlMaxAge: Duration.hours(1),
        originOverride: true,
      },
      securityHeadersBehavior: {
        contentTypeOptions: { override: true },
        frameOptions: { frameOption: cloudfront.HeadersFrameOption.DENY, override: true },
        referrerPolicy: {
          referrerPolicy: cloudfront.HeadersReferrerPolicy.NO_REFERRER,
          override: true,
        },
        strictTransportSecurity: {
          accessControlMaxAge: Duration.days(365),
          includeSubdomains: true,
          preload: true,
          override: true,
        },
      },
    });

    const distribution = new cloudfront.Distribution(this, "PlatformDistribution", {
      defaultBehavior: {
        origin: new origins.LoadBalancerV2Origin(alb, {
          protocolPolicy: cloudfront.OriginProtocolPolicy.HTTP_ONLY,
          customHeaders: {
            [originVerifyHeaderName]: originVerifyHeaderSecret.valueAsString,
          },
        }),
        cachePolicy: cloudfront.CachePolicy.CACHING_DISABLED,
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        originRequestPolicy: cloudfront.OriginRequestPolicy.ALL_VIEWER,
        allowedMethods: cloudfront.AllowedMethods.ALLOW_ALL,
        cachedMethods: cloudfront.CachedMethods.CACHE_GET_HEAD_OPTIONS,
        responseHeadersPolicy: apiResponseHeadersPolicy,
      },
      comment: "Hybrid scan platform distribution",
    });

    const apiScaling = apiService.autoScaleTaskCount({ minCapacity: 2, maxCapacity: 6 });
    apiScaling.scaleOnCpuUtilization("ApiCpuScaling", {
      targetUtilizationPercent: 60,
      scaleInCooldown: Duration.minutes(2),
      scaleOutCooldown: Duration.minutes(1),
    });
    apiScaling.scaleOnMemoryUtilization("ApiMemoryScaling", {
      targetUtilizationPercent: 70,
      scaleInCooldown: Duration.minutes(2),
      scaleOutCooldown: Duration.minutes(1),
    });

    this.addQueueBacklogScaling("BrowserWorkerBacklogScaling", browserWorkerService, scanJobsQueue, 20);
    this.addQueueBacklogScaling("HardenedWorkerBacklogScaling", hardenedWorkerService, hardenedJobsQueue, 10);

    new cdk.aws_cloudwatch.Alarm(this, "Alb5xxAlarm", {
      metric: alb.metrics.httpCodeElb(elbv2.HttpCodeElb.ELB_5XX_COUNT),
      threshold: 5,
      evaluationPeriods: 1,
    });
    new cdk.aws_cloudwatch.Alarm(this, "ScanQueueDlqAlarm", {
      metric: scanJobsDlq.metricApproximateNumberOfMessagesVisible(),
      threshold: 1,
      evaluationPeriods: 1,
    });
    new cdk.aws_cloudwatch.Alarm(this, "HardenedQueueDlqAlarm", {
      metric: hardenedJobsDlq.metricApproximateNumberOfMessagesVisible(),
      threshold: 1,
      evaluationPeriods: 1,
    });

    new CfnOutput(this, "ArtifactsBucketName", { value: artifactsBucket.bucketName });
    new CfnOutput(this, "ScanJobsTableName", { value: scanJobsTable.tableName });
    new CfnOutput(this, "FeedbackTableName", { value: feedbackTable.tableName });
    new CfnOutput(this, "ScanJobsQueueUrl", { value: scanJobsQueue.queueUrl });
    new CfnOutput(this, "HardenedJobsQueueUrl", { value: hardenedJobsQueue.queueUrl });
    new CfnOutput(this, "ScanApiRepositoryUri", { value: scanApiRepo.repositoryUri });
    new CfnOutput(this, "BrowserWorkerRepositoryUri", { value: browserWorkerRepo.repositoryUri });
    new CfnOutput(this, "AlbDnsName", { value: alb.loadBalancerDnsName });
    new CfnOutput(this, "CloudFrontDomainName", { value: distribution.distributionDomainName });
    new CfnOutput(this, "ApiKeyHeaderName", { value: "X-API-Key" });
    new CfnOutput(this, "OriginVerifyHeaderName", { value: originVerifyHeaderName });
    new CfnOutput(this, "ScorerAssetsPrefixOutput", { value: scorerAssetsPrefix.valueAsString });
  }

  private addQueueBacklogScaling(
    id: string,
    service: ecs.FargateService,
    queue: sqs.Queue,
    maxCapacity: number,
  ): void {
    const scaling = service.autoScaleTaskCount({
      minCapacity: 0,
      maxCapacity,
    });
    scaling.scaleOnMetric(id, {
      metric: queue.metricApproximateNumberOfMessagesVisible({
        period: Duration.minutes(1),
        statistic: "Average",
      }),
      scalingSteps: [
        { upper: 1, change: 0 },
        { lower: 1, upper: 6, change: 1 },
        { lower: 6, upper: 21, change: 2 },
        { lower: 21, upper: 51, change: 4 },
        { lower: 51, change: 8 },
      ],
      adjustmentType: appscaling.AdjustmentType.CHANGE_IN_CAPACITY,
      cooldown: Duration.minutes(1),
      metricAggregationType: appscaling.MetricAggregationType.AVERAGE,
    });
  }
}
