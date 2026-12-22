# AETHER-X Security Notes (Day 28 review)

## Checked

- `.env` and `aether_x.db` are not tracked by Git.
- A scan of tracked files found no AWS access keys or private keys.
- `npm audit --omit=dev` reported 0 vulnerabilities in the frontend.
- The backend IAM user has a custom policy with only these actions:
  ec2:DescribeRegions, ec2:DescribeInstances, ec2:DescribeInstanceStatus,
  cloudwatch:GetMetricData, cloudwatch:GetMetricStatistics and
  ce:GetCostAndUsage. The broad ReadOnlyAccess policy was removed.
- Cost endpoints require a valid Cognito login.
- Error responses from AWS are hidden from the client.
- The app only reads from AWS. It does not change any AWS resource.

## Known risks and next steps

- The backend uses long-lived IAM user access keys. Use an IAM role when deployed.
- CORS allows only localhost. Update it for the deployed frontend URL.
- No rate limiting on the API yet.
- No role-based authorization or audit logs yet.
- The cost cache is in memory, so it resets on restart.
- AWS Resource Explorer indexing in many regions creates small charges
  (about USD 0.01). Turn it off if it is not needed.

## AI explanation (Day 42)

- When "Explain with AI" is used, cost data for one day (service names, regions
  and amounts) is sent to the Anthropic API. No tokens or AWS credentials are sent.
- The API key is in `.env` only and is never committed. Set a spend limit in the
  Anthropic console.
- The AI request has no tools. The AI module does not import boto3 (checked by a test).
- AI output can be wrong. The evidence table is shown next to it and a person decides.