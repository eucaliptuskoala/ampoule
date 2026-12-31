"""A small offline build with deterministic output and bounded memory."""
import hashlib
from pathlib import Path

source = 'print(6 * 7)'
# Compile without executing the generated code object.
compile(source, 'example.py', 'exec')
data = b'x' * (8 * 1024 * 1024)
Path('result.txt').write_text(hashlib.sha256(data).hexdigest())
print('built')
