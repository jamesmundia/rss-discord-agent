#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${REPO_ROOT}"

echo "Using default AWS CLI credentials/profile from your environment..."
aws sts get-caller-identity >/dev/null

STACK_NAME="${STACK_NAME:-rss-agent}"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-us-east-1}}"

sam build --template-file infra/template.yaml
sam deploy --guided \
  --template-file .aws-sam/build/template.yaml \
  --stack-name "${STACK_NAME}" \
  --region "${REGION}"
