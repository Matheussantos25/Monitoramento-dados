"""Build only the resources required by the browser runtime."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json, sys

base = Path(__file__).resolve().parents[1]
root = base.parent
demo = '--demo' in sys.argv
out = base / '.local'
out.mkdir(exist_ok=True)
with ZipFile(out/'solem.zip','w',compression=ZIP_DEFLATED) as bundle:
    for file in [root/'app.py', *root.glob('solem_*.py'), *root.glob('assets/*.css'),
                 *root.glob('assets/*.json'), *root.glob('assets/*.png'), *root.glob('assets/*.svg'),
                 *root.glob('assets/ranks/*.svg'),
                 root/'supabase/functions/meal-analysis/nutrition_catalog.json',
                 root/'assets/workout_timer/index.html']:
        if file.name in {'solem_browser_auth.py','solem_audio.py'}: continue
        if file.name == 'solem_voice_ui.py':
            source = file.read_text(encoding='utf8').replace('from solem_audio import transcribe_audio','from voice_recorder import record')
            start = source.index("        st.caption('Grave até 60")
            end = source.index('        text = st.text_area', start)
            source = source[:start] + """        st.caption('O áudio é transcrito neste dispositivo. Confira o texto antes de preencher.')
        st.caption('Exemplo de fala · ' + EXAMPLES[kind])
        record(key)
""" + source[end:]
            bundle.writestr(file.name, source)
            continue
        if file.name == 'solem_vocabulary.py':
            source = file.read_text(encoding='utf8')
            bundle.writestr(file.name, source[:source.index('def fetch(')] +
                            'from supabase import lookup as fetch\n\n' + source[source.index('def dictionary('):])
            continue
        bundle.write(file, file.relative_to(root))
    for file in (base/'bridge').glob('*.py'):
        bundle.write(file, file.name)
    defaults = json.loads((root/'account_defaults.json').read_text(encoding='utf8'))
    defaults['preserved_email'] = 'unassigned'
    bundle.writestr('account_defaults.json', json.dumps(defaults))
    if demo: bundle.write(root/'demo_data.py','demo_data.py')
with ZipFile(out/'personal.zip','w',compression=ZIP_DEFLATED) as bundle:
    for file in [*root.glob('prompts/*.md'), *root.glob('prompts/*.txt'), *root.glob('edits_motivacionais/*.mp4')]:
        bundle.write(file, file.relative_to(root))
