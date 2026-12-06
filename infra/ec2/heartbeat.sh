#!/usr/bin/env bash
# Every minute (cron): check the API and push 1 (alive) or 0 (dead) to CloudWatch.
# If the whole server dies, no data arrives, and the alarm treats missing data as bad.
export PATH=$PATH:/snap/bin
TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
REGION=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/placement/region)
if curl -fsS --max-time 5 http://localhost:8000/health >/dev/null; then V=1; else V=0; fi
aws cloudwatch put-metric-data --namespace TasteOS --metric-name ApiHeartbeat --value "$V" --region "$REGION"
