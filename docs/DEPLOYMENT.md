# AETHER-X Deployment Plan (Day 29)

Status: planning only. The app is not deployed yet.

## Options compared

| Option | Frontend | Backend | Pros | Cons |
|---|---|---|---|---|
| A. Simple | S3 + CloudFront | One EC2 instance | Cheapest, easy to explain | Manual server patching |
| B. Container | S3 + CloudFront | AWS App Runner (Docker) | Less server work, fits Docker | Always-on service has a monthly cost |
| C. Serverless | S3 + CloudFront | Lambda + API Gateway | Pay per request | Needs code changes, SQLite does not fit |

Recommendation: start with Option A for learning, move to B after Docker and CI/CD.

## Required changes before deployment

1. Use an IAM role on the server instead of IAM user access keys.
2. Update CORS in backend/app/main.py for the deployed frontend URL.
3. Add the deployed URL to the Cognito app client callback and sign-out URLs.
4. Set VITE_API_BASE_URL to the deployed backend URL (HTTPS).
5. Replace SQLite with a managed database (for example RDS PostgreSQL)
   if more than one server instance is needed. The cost cache is also per instance.
6. Keep secrets in environment variables or AWS Secrets Manager. Never commit them.

## Cost control

- Check current prices with the AWS Pricing Calculator before creating anything.
- Create an AWS Budget alert (for example USD 5) before the first deployment.
- Stop or delete resources when not in use.
- Cost Explorer requests are billed per request, so keep the 6-hour cache.

## Deployment steps (later)

1. Add GitHub Actions: tests, lint and build on every push.
2. Add a Dockerfile for the backend.
3. Create the budget alert.
4. Deploy the backend, then the frontend.
5. Test login, EC2 views and cost views on the deployed URL.
