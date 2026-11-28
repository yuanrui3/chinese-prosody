"""Replay the source draw with the corrected catalogue-heading parser and the original exposure cutoff."""
from argparse import ArgumentParser
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory


def main(root, run, revised):
    sys.path.insert(0, str(run / 'code'))
    from src import work_weighted_sources as matched
    from src.written_rhyme_readers import verify_inputs

    verify_inputs(run / 'inputs')
    spec = spec_from_file_location('src.checked_replication_sources', revised)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    reserved = module.previous(root, run)
    with TemporaryDirectory(dir=run / 'audit') as directory:
        comparison = Path(directory)
        inputs = comparison / 'inputs'
        inputs.mkdir()
        for name in ('editions', 'catalog'):
            shutil.copytree(run / 'inputs' / name, inputs / name)
        shutil.copy2(run / 'inputs/fetched-revisions.json', inputs / 'fetched-revisions.json')
        matched.acquire(root, comparison, count=module.earlier.TARGETS, reserve=lambda *_: reserved,
                        volume_offset=module.VOLUME_OFFSET, check_exact=True, pair_count=module.PAIR_COUNT)
        def read(folder, name):
            return json.loads((folder / name).read_bytes())
        old = run / 'inputs'
        new_manifest, old_manifest = (read(folder, 'sources.json') for folder in (inputs, old))
        checks = {name: read(inputs, name) == read(old, name)
                  for name in ('corpus.json', 'reader-key.json', 'reading.json', 'fetched-revisions.json')}
        checks['works'] = new_manifest['works'] == old_manifest['works']
        report = {'original_reserved': old_manifest['reserved'], 'revised_reserved': new_manifest['reserved'],
                  'checks': checks, 'revised_source_sha256': matched.digest(revised.read_bytes())}
        (run / 'audit/source-replay.json').write_text(json.dumps(report, indent=2) + '\n')
        if not all(checks.values()):
            raise ValueError('Source replay differs; inspect the source check before interpreting results')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('root', 'run', 'revised'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    main(args.root, args.run, args.revised)
