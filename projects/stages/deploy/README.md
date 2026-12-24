# Running the example on AWS Batch

The job's command is the App's CLI. These are samples: replace `ACCOUNT_ID`, `REGION` and `BUCKET` in both JSON files.

You need already: the S3 bucket, an ECR repository `stages-export`, a Fargate compute environment and job queue (in a public subnet, as the sample assigns a public IP), and the `ecsTaskExecutionRole`.

From `projects/stages`:

```sh
registry=ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com
aws ecr get-login-password | docker login --username AWS --password-stdin $registry
docker build --platform linux/amd64 -t $registry/stages-export:latest .
docker push $registry/stages-export:latest

aws iam create-role --role-name stages-export-job --assume-role-policy-document \
  '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
aws iam put-role-policy --role-name stages-export-job --policy-name records \
  --policy-document file://deploy/job-role-policy.json
aws batch register-job-definition --cli-input-json file://deploy/job-definition.json

aws batch submit-job --job-name export-2026-01-01 --job-queue YOUR_QUEUE \
  --job-definition stages-export \
  --parameters '{"params": "{\"day\": \"2026-01-01\"}"}'
```

To see how Jobs are getting on, run the CLI anywhere that can read the bucket:

```sh
STAGES_ROOT=s3://BUCKET/stages python examples/export.py status export
```

It shows what has been persisted, not what Batch is running.

- **Params** are the whole JSON string, fixed at submission, so every attempt works on the same Instance.
- **Retries:** a failed or killed attempt is run again, up to three in all, and skips finished Stages. Exit code 2, a bad command line, is not retried.
- **Timeout:** the example Job stops itself after 50 minutes and exits 124, which is retried. Batch's hour is the backstop, so keep it longer than the Job's timeout and grace period.
