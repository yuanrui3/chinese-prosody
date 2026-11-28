from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.shortlist_supplement import source_authors, source_folders, status


class SupplementFenceTests(unittest.TestCase):
    def test_prior_qualified_and_unrecognised_outcomes_do_not_count_as_rejections(self):
        self.assertEqual(status('eligible Suzong-through-Xianzong'),'qualified or retained')
        self.assertEqual(status('eligible targets: 2'),'qualified or retained')
        self.assertEqual(status('accepted F01 浩虛舟'),'qualified or retained')
        self.assertEqual(status('no explicit assigned rhyming characters'),'rejected')
        self.assertEqual(status('author or title already retained'),'unresolved')
        self.assertEqual(status('unknown new disposition'),'unresolved')

    def test_project_roster_covers_nested_records(self):
        self.assertEqual(list(source_authors([{'author':'甲乙','nested':[{'author':'丙丁'}]}])),['甲乙','丙丁'])

    def test_supplement_is_not_its_own_predecessor(self):
        with TemporaryDirectory() as t:
            root=Path(t)
            strict=root/'results/study/screen/inputs'
            old=root/'results/old/screening-original/inputs'
            extra=root/'results/study/supplement/inputs'
            for d in (strict,old,extra):
                d.mkdir(parents=True)
                (d/'sources.json').write_text('{}')
            self.assertEqual(set(source_folders(root,root/'results/study')),{strict,old})


if __name__=='__main__':
    unittest.main()
