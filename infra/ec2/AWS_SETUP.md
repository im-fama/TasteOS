# AWS setup (owner: E) - do in this order

## 1. Protect the account (15 min)
- Root user: IAM > Security credentials > assign MFA. Do not create root access keys.
- Billing > Budgets > create two cost budgets ($25 and $50) with email alerts.
- Billing > Credits: confirm your credit balance and expiry date.
- Do NOT join an AWS Organization.

## 2. IAM role for the server (5 min)
IAM > Roles > Create role > AWS service > EC2 > attach `CloudWatchAgentServerPolicy` > name `tasteos-ec2-role`.

## 3. Alert email topic (5 min)
SNS > Topics > Create topic (Standard) `tasteos-alerts` > Create subscription > Protocol Email > your address > click the confirmation link in your inbox.

## 4. Launch the server (15 min)
EC2 > Launch instance:
- Name `tasteos`; AMI Ubuntu Server 24.04 LTS
- Instance type `m7i-flex.large` (should be marked Free tier eligible)
- Key pair: Create new, ed25519, `.pem`, download and keep it OUT of the repo
- Network: create security group with
  - SSH 22 from "My IP" (change to 0.0.0.0/0 on Tuesday only if GitHub Actions deploy needs it; key-only login)
  - Custom TCP 8000 from Anywhere (API)
  - Custom TCP 3000, 5000, 9090 from "My IP" only (Grafana, MLflow, Prometheus)
- Storage: 30 GiB gp3
- Advanced details > IAM instance profile = `tasteos-ec2-role`
Then EC2 > Elastic IPs > Allocate > Associate with the instance (so the IP survives stop/start).
Home IPs change: if you suddenly cannot connect, edit the "My IP" rules.

## 5. Connect from Windows PowerShell
```
cd "C:\path\to\folder\with\the\pem"
icacls .\tasteos-key.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"
ssh -i .\tasteos-key.pem ubuntu@<ELASTIC_IP>
```

## 6. On the server
```
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/im-fama/TasteOS.git
bash TasteOS/infra/ec2/setup.sh
exit            # log back in so the docker group applies, then ssh in again
cd TasteOS && nano .env      # set passwords
bash infra/ec2/deploy.sh
```
Check: `http://<IP>:8000/health`, `:3000` Grafana, `:5000` MLflow, `:9090/alerts` Prometheus.

## 7. Heartbeat (after the heartbeat PR is merged and pulled on the server)
```
cd ~/TasteOS && git pull && bash infra/ec2/install-heartbeat.sh
```
Wait 2 minutes, then CloudWatch > Metrics > All metrics > TasteOS > ApiHeartbeat shows data.

## 8. CloudWatch alarms
Alarms > Create alarm > Select metric > TasteOS > ApiHeartbeat:
- Statistic Minimum, period 1 minute
- Threshold: Lower than 1
- Datapoints to alarm: 3 out of 3
- Missing data treatment: Treat missing data as bad (breaching)
- Notification: SNS topic `tasteos-alerts`; name `tasteos-api-heartbeat`

Second alarm: EC2 > your instance > metric `StatusCheckFailed` >= 1 for 2 datapoints, same SNS topic.

Test: `docker compose stop api`, wait about 4 minutes, you should get an email. Then `docker compose start api`.

## 9. Tuesday: CD secrets
GitHub repo > Settings > Secrets and variables > Actions: `EC2_HOST` (Elastic IP), `EC2_USER` = ubuntu, `EC2_SSH_KEY` = full contents of the .pem file.

Server: Sydney (ap-southeast-2), Elastic IP in GitHub secret EC2_HOST.
