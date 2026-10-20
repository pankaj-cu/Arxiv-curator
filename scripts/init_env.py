"""Create development secrets without overwriting user-provided credentials."""
from pathlib import Path
import base64
import secrets

root = Path(__file__).resolve().parent.parent
path = root / ".env"
text = path.read_text() if path.exists() else (root / ".env.example").read_text()
values = {
    "JUPYTER_TOKEN": secrets.token_urlsafe(24),
    "LANGFUSE_NEXTAUTH_SECRET": secrets.token_hex(32),
    "LANGFUSE_SALT": secrets.token_hex(32),
    "LANGFUSE_ENCRYPTION_KEY": secrets.token_hex(32),
    "LANGFUSE_PUBLIC_KEY": "pk-lf-" + secrets.token_hex(16),
    "LANGFUSE_SECRET_KEY": "sk-lf-" + secrets.token_hex(32),
    "LANGFUSE_REDIS_PASSWORD": secrets.token_hex(24),
    "LANGFUSE_MINIO_ACCESS_KEY": "langfuse_minio",
    "LANGFUSE_MINIO_SECRET_KEY": secrets.token_hex(24),
    "LANGFUSE_ADMIN_PASSWORD": secrets.token_urlsafe(24),
    "AIRFLOW_ADMIN_PASSWORD": secrets.token_urlsafe(20),
    "AIRFLOW_SECRET_KEY": secrets.token_hex(32),
    "AIRFLOW_FERNET_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    "CLICKHOUSE_PASSWORD": secrets.token_hex(24),
}
lines = []
for line in text.splitlines():
    name, separator, value = line.partition("=")
    if separator and name in values and not value.strip():
        line = f"{name}={values[name]}"
    lines.append(line)
path.write_text("\n".join(lines) + "\n")
path.chmod(0o600)
print(".env ready. Fill GEMINI_API_KEY, JINA_API_KEY, and TELEGRAM__BOT_TOKEN locally.")
