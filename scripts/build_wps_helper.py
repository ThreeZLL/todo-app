"""Build the downloadable, dependency-free Windows helper bundle."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
source = root / 'scripts' / 'wps-helper'
destination = root / 'frontend' / 'public' / 'native-wps-helper.zip'
destination.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(destination, 'w', ZIP_DEFLATED) as archive:
    for path in sorted(source.iterdir()):
        if path.is_file():
            text = path.read_text(encoding='utf-8-sig').replace('\r\n', '\n').replace('\n', '\r\n')
            archive.writestr(path.name, text.encode('utf-8-sig' if path.suffix == '.ps1' else 'utf-8'))
print(destination)
