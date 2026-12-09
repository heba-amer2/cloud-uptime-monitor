# Cloud Uptime Monitor (SET 472)

A serverless service that checks several websites every minute, stores the results,
sends an email alert when a site goes down or recovers, and shows a public status page.

Live status page: https://dv8vlipnwax0.cloudfront.net

## Architecture

EventBridge (every minute) -> Lambda `uptime-checker` -> DynamoDB `monitor-checks`
|-> SNS email alerts
|-> CloudWatch custom metrics (dashboard + alarm)
Browser -> CloudFront -> S3 (private, `index.html`) -> Lambda function URL `status-api` -> DynamoDB

All resources live in one AWS project in `eu-north-1` (Stockholm).

## Repository layout

| Path                           | What it is                                                             |
| ------------------------------ | ---------------------------------------------------------------------- |
| `functions/checker/`           | Lambda that checks the sites, writes results, sends alerts and metrics |
| `functions/api/`               | Lambda that returns the 24 hour summary as JSON                        |
| `frontend/index.html`          | The public status page                                                 |
| `loadtest/loadtest.py`         | Load test against the public API (Python 3 only)                       |
| `.github/workflows/deploy.yml` | CI/CD pipeline                                                         |

## One-time setup (AWS console)

1. DynamoDB table `monitor-checks` (partition key `site` String, sort key `timestamp` Number, on-demand).
2. SNS topic `site-down-alerts` with a confirmed email subscription.
3. Lambda `uptime-checker` (Python) with env vars `TABLE_NAME`, `TOPIC_ARN`, `SITES`, timeout 30 s,
   and an EventBridge rule `rate(1 minute)`. Its role allows only: `dynamodb:PutItem` and `dynamodb:Query`
   on the table, `sns:Publish` on the topic, and `cloudwatch:PutMetricData` in the `UptimeMonitor` namespace.
4. Lambda `status-api` with env vars `TABLE_NAME`, `SITES`, a function URL, and a read-only role (`dynamodb:Query`).
5. Private S3 bucket + CloudFront distribution (origin access control), default root object `index.html`.
6. CloudWatch alarm `sites-down-alarm` (metric `UptimeMonitor/SitesDown` >= 1) that notifies the SNS topic,
   and a dashboard `uptime-monitor`.
7. IAM user `github-deploy` (no console access) with an inline policy that allows only
   `lambda:UpdateFunctionCode`, `lambda:GetFunction` and `lambda:GetFunctionConfiguration` on the two functions,
   `s3:PutObject` on `index.html`, and `cloudfront:CreateInvalidation` on the distribution.
   Create an access key for it and save it as the GitHub repository secrets
   `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` (Settings > Secrets and variables > Actions).

## Deploying

Push to the `main` branch. The pipeline checks the Python files, then deploys both Lambda functions,
uploads the status page to S3 and clears the CloudFront cache. The AWS keys are read from GitHub
encrypted secrets at run time and are never stored in the code. (OIDC with a short-lived role is the
recommended production option, but it needs advanced account features that are outside the free tier.)

## Load test

```
python loadtest/loadtest.py
```

## Secrets

No passwords or access keys are stored in this repository. Deployment keys live only in GitHub
encrypted secrets, and the Lambda functions use IAM roles.
