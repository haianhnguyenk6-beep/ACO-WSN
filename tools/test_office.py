import importlib.util
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('verify_office', ROOT / 'src/office/verify_office.py')
office = importlib.util.module_from_spec(spec)
spec.loader.exec_module(office)
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'


class OfficeEmbeddingTests(unittest.TestCase):
    def test_distributed_presentation_has_no_inserted_addin(self):
        for lang in ('VI', 'EN'):
            with self.subTest(lang=lang):
                result = office.verify_pptx(ROOT / f'locales/{lang}/presentations/Presentation.pptx', lang)
                self.assertFalse(result['structure_verified'])
                self.assertFalse(result['office_runtime_verified'])

    def test_synthetic_relationship_fixture(self):
        # Structural test fixture only; never a PowerPoint deliverable.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'fixture.pptx'
            def make(lang, linked=True):
                p = ET.Element(f'{{{office.P}}}presentation')
                slides = ET.SubElement(p, f'{{{office.P}}}sldIdLst')
                rels = ET.Element(f'{{{PKG}}}Relationships')
                for n in range(1,58):
                    ET.SubElement(slides, f'{{{office.P}}}sldId', {f'{{{office.R}}}id': f'rId{n}'})
                    ET.SubElement(rels, f'{{{PKG}}}Relationship', Id=f'rId{n}', Target=f'slides/slide{n}.xml', Type=office.R+'/slide')
                slide = ET.Element(f'{{{office.P}}}sld')
                if linked:
                    ET.SubElement(slide, f'{{{office.WE}}}webextensionref', {f'{{{office.R}}}id':'rId1'})
                srels = ET.Element(f'{{{PKG}}}Relationships')
                ET.SubElement(srels, f'{{{PKG}}}Relationship', Id='rId1', Target='../webextensions/webextension1.xml', Type='http://schemas.microsoft.com/office/2011/relationships/webextension')
                web = ET.Element(f'{{{office.WE}}}webextension')
                ET.SubElement(web, f'{{{office.WE}}}reference', id=office.IDS[lang], version='1.2.0.0', storeType='FileSystem')
                with ZipFile(path, 'w') as z:
                    for name, node in [('ppt/presentation.xml', p), ('ppt/_rels/presentation.xml.rels', rels), ('ppt/slides/slide41.xml', slide), ('ppt/slides/_rels/slide41.xml.rels', srels), ('ppt/webextensions/webextension1.xml', web)]:
                        z.writestr(name, ET.tostring(node))
            make('VI')
            self.assertTrue(office.verify_pptx(path, 'VI')['structure_verified'])
            self.assertFalse(office.verify_pptx(path, 'EN')['structure_verified'])
            make('VI', linked=False)
            self.assertFalse(office.verify_pptx(path, 'VI')['structure_verified'])


if __name__ == '__main__':
    unittest.main()
