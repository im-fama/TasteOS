#!/usr/bin/env bash
# Run once on the EC2 server:  bash infra/ec2/install-heartbeat.sh
set -euo pipefail
sudo snap install aws-cli --classic || true
chmod +x ~/TasteOS/infra/ec2/heartbeat.sh
( crontab -l 2>/dev/null | grep -v heartbeat.sh; echo "* * * * * $HOME/TasteOS/infra/ec2/heartbeat.sh >> /tmp/heartbeat.log 2>&1" ) | crontab -
echo "Installed. Check CloudWatch > Metrics > TasteOS > ApiHeartbeat in about 2 minutes."
