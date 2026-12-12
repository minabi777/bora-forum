"""Create a local-only configuration. Never commit the generated .env."""
from pathlib import Path
import secrets
root = Path(__file__).resolve().parent
path = root / '.env'
if path.exists():
    print('.env already exists; unchanged')
else:
    data = (root / '.env.example').read_text(encoding='utf-8')
    for key, value in {'REPLACE_WITH_LOCAL_RANDOM_PASSWORD': secrets.token_hex(24), 'REPLACE_WITH_RANDOM_SECRET_AT_LEAST_32_CHARACTERS': secrets.token_hex(32), 'REPLACE_WITH_LOCAL_DEMO_PASSWORD': 'Demo!' + secrets.token_hex(8) + 'A1'}.items():
        data = data.replace(key, value)
    with path.open('x', encoding='utf-8') as f: f.write(data)
    path.chmod(0o600)
    print('.env created. Demo credentials: see DEMO_PASSWORD in .env')
