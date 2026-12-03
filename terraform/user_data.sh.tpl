#!/bin/bash
# NOTE: Ta2akkad en el file mahfooz b seeghet LF (mesh CRLF) men el shereet el azraq ta7t fe VS Code
set -euxo pipefail

# Bensaggel kol el logs bta3et el script fe /var/log/user-data.log 3ashan neraqebo
exec > >(tee /var/log/user-data.log | logger -t user-data -s 2>/dev/console) 2>&1

# Ben3mel update lel system w bennazzel python w git w awscli
apt-get update -y
apt-get install -y python3.12 python3.12-venv python3-pip git
    snap install aws-cli --classic || pip3 install --break-system-packages awscli

APP_DIR="/home/ubuntu/support-chat"
VENV_DIR="/home/ubuntu/venv"

# Bens7ab code el mashroo3 men repo el GitHub
git clone --branch "${repo_branch}" "${repo_url}" "$APP_DIR"
chown -R ubuntu:ubuntu "$APP_DIR"

# Benkaryet Virtual Environment w bennazzel el maktabat (CPU torch 3ashan nwaffar mesa7a w wa2t)
sudo -u ubuntu python3.12 -m venv "$VENV_DIR"
sudo -u ubuntu "$VENV_DIR/bin/pip" install --upgrade pip
sudo -u ubuntu "$VENV_DIR/bin/pip" install torch --index-url https://download.pytorch.org/whl/cpu
sudo -u ubuntu "$VENV_DIR/bin/pip" install -r "$APP_DIR/requirements.txt"

# Benkaryet malaf el .env bel e3dadat w el keys
cat <<EOF > "$APP_DIR/.env"
AWS_REGION=${region}
S3_BUCKET=${bucket_name}
AWS_S3_BUCKET=${bucket_name}
S3_USE=1
USE_S3=1
RAG_USE_S3=1
AGENT_PASSWORD=${agent_password}
AGENT_PASS=${agent_password}
%{ for k, v in extra_env ~}
${k}=${v}
%{ endfor ~}
EOF

# Ben2ammen malaf el .env 3ashan user ubuntu bas yeqraho
chown ubuntu:ubuntu "$APP_DIR/.env"
chmod 600 "$APP_DIR/.env"

# Benrfa3 kb.json 3ala S3 w benebny el FAISS index awel marra
sudo -u ubuntu bash -c "
  cd $APP_DIR
  source $VENV_DIR/bin/activate
  export PYTHONPATH=.
  set -a; source .env; set +a
  if [ -f data/kb.json ]; then
    aws s3 cp data/kb.json s3://${bucket_name}/faq/kb.json --region ${region}
  fi
  python3 -c 'from core.rag import build_index; build_index()'
"

# Ben3mel systemd service 3ashan el app yeshtaghal 24/7 w yerga3 yeshtaghal law el server 3amal restart
cat <<EOF > /etc/systemd/system/support-chat.service
[Unit]
Description=DEPI Customer Support Chat Streamlit App
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=$APP_DIR
EnvironmentFile=$APP_DIR/.env
Environment="PYTHONPATH=$APP_DIR"
ExecStart=$VENV_DIR/bin/streamlit run app/chat.py --server.port 8501 --server.address 0.0.0.0 --server.headless true
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# Benfa3al w benshaghghal el service
systemctl daemon-reload
systemctl enable support-chat
systemctl start support-chat