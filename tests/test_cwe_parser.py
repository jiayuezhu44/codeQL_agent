import unittest
from unittest.mock import patch

from scripts.cwe_fetcher import CWEFetcher


class CWEParserTests(unittest.TestCase):
    def make_fetcher(self):
        with patch('scripts.cwe_fetcher.get_chroma_client'):
            return CWEFetcher()

    def test_old_and_new_schemas(self):
        for version, container, item in [('7', 'Categories', 'Category'), ('8', 'Groupings', 'Grouping')]:
            with self.subTest(version=version):
                xml = f'''<Weakness_Catalog xmlns="http://cwe.mitre.org/cwe-{version}">
                  <Weaknesses><Weakness ID="1" Name="Example"><Description>Some text</Description></Weakness></Weaknesses>
                  <{container}><{item} ID="2" Name="Group"><Members><Has_Member CWE_ID="1"/></Members></{item}></{container}>
                  <Views><View ID="3" Name="View"><Members><Has_Member CWE_ID="2"/></Members></View></Views>
                </Weakness_Catalog>'''
                fetcher = self.make_fetcher()
                fetcher.parse_cwe_xml(xml)
                self.assertEqual(fetcher.weaknesses['1']['description'], 'Some text')
                self.assertEqual(len(fetcher.categories), 1)
                self.assertEqual(len(fetcher.views), 1)
                self.assertEqual(len(fetcher.relationships), 2)
                fetcher.parse_cwe_xml(xml)
                self.assertEqual(len(fetcher.relationships), 2)

    def test_empty_or_wrong_document_fails_before_storage(self):
        for xml in ['<html/>', '<Weakness_Catalog xmlns="http://cwe.mitre.org/cwe-8"><Weaknesses/></Weakness_Catalog>']:
            with self.subTest(xml=xml):
                fetcher = self.make_fetcher()
                with patch.object(fetcher, 'download_cwe_data', return_value=xml):
                    with self.assertRaises(ValueError):
                        fetcher.fetch_and_store_cwe_data()
                fetcher.chroma_client.create_collection.assert_not_called()


if __name__ == '__main__':
    unittest.main()
