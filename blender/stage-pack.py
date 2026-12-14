"""Package local FORMA web renderer assets. Run after Blender stage-export.py."""
from pathlib import Path
import base64, gzip, json

here = Path(__file__).resolve().parent
source = (here/'stage-source.js').read_text(encoding='utf-8')
bundle = json.loads((here/'stage-world.json').read_text(encoding='ascii'))
assert set(bundle)=={'flat','slope','ridges','vista'}
for label, block in bundle.items():
    raw = gzip.decompress(base64.b64decode(block,validate=True))
    assert raw and len(raw)%48 == 0, label
    print(label, len(raw)//48)
assert source.count('/*DATA*/{}') == 1
script = source.replace('/*DATA*/{}',json.dumps(bundle,separators=(',',':')))
output = here.parent/'engine'/'web'/'stage.js'
if output.exists() and output.read_text(encoding='utf-8') == script:
    print('Verified', output)
else:
    output.write_text(script,encoding='utf-8')
    print('Rebuilt', output)
