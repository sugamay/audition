"""Creates .env with fresh random agent seeds. Seeds are private keys: never commit or share them."""

import secrets
from pathlib import Path

ENV = Path(__file__).resolve().parent / ".env"
EXAMPLE = ENV.with_name(".env.example")

lines = (ENV if ENV.exists() else EXAMPLE).read_text().splitlines()
filled = []
for line in lines:
    name, _, value = line.partition("=")
    if name.endswith("_SEED") or name == "FIXTURE_SEED_PREFIX":
        if not value.split("#")[0].strip():
            line = f"{name}={secrets.token_urlsafe(32)}"
    filled.append(line)
ENV.write_text("\n".join(filled) + "\n")
ENV.chmod(0o600)
print(f"Wrote {ENV} (seeds generated; add optional API keys there).")
