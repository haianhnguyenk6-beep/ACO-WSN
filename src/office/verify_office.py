import argparse
import json
import posixpath
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IDS = {'VI': '77170a63-46da-4d86-a01b-47f20fb509f1',
       'EN': '77170a63-46da-4d86-a01b-47f20fb509f2'}
WE = 'http://schemas.microsoft.com/office/webextensions/webextension/2010/11'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def relationships(z, part):
    directory, name = posixpath.split(part)
    path = posixpath.join(directory, '_rels', name + '.rels')
    if path not in z.namelist():
        return {}
    result = {}
    for rel in ET.fromstring(z.read(path)):
        if rel.get('TargetMode') == 'External':
            continue
        target = rel.attrib['Target']
        resolved = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(directory, target))
        result[rel.attrib['Id']] = (resolved, rel.attrib.get('Type', ''))
    return result


def verify_pptx(path, lang):
    with ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError('PPTX CRC failure')
        presentation = ET.fromstring(z.read('ppt/presentation.xml'))
        slides = presentation.findall(f'./{{{P}}}sldIdLst/{{{P}}}sldId')
        if len(slides) != 57:
            raise ValueError(f'Expected 57 slides, found {len(slides)}')
        slide, _ = relationships(z, 'ppt/presentation.xml')[slides[40].attrib[f'{{{R}}}id']]
        slide_xml = ET.fromstring(z.read(slide))
        rel_ids = {value for elem in slide_xml.iter() for key, value in elem.attrib.items() if key.startswith(f'{{{R}}}')}
        attached = []
        for rid, (target, kind) in relationships(z, slide).items():
            if rid not in rel_ids or not kind.lower().endswith('/webextension'):
                continue
            root = ET.fromstring(z.read(target))
            if root.tag != f'{{{WE}}}webextension':
                raise ValueError('Unexpected web extension XML')
            ref = root.find(f'{{{WE}}}reference')
            if ref is not None:
                attached.append({'part': target, 'id': ref.get('id', '').strip('{}').lower(),
                                 'version': ref.get('version'), 'storeType': ref.get('storeType')})
        matched = [item for item in attached if item['id'] == IDS[lang]]
        return {'language': lang, 'slide_count': 57, 'slide': 41,
                'expected_addin_id': IDS[lang], 'attached_addins': attached,
                'structure_verified': len(matched) == 1,
                'office_runtime_verified': False,
                'note': 'Package structure only. PowerPoint Slide Show and trusted catalog must be checked on this PC.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', required=True, choices=('VI', 'EN'))
    parser.add_argument('--pptx', type=Path)
    args = parser.parse_args()
    path = args.pptx or ROOT / f'Presentation_{args.lang}_Embedded.pptx'
    if not path.is_file():
        print('Save a copy of the presentation with the actual Add-in inserted on slide 41:')
        print(path)
        return 1
    result = verify_pptx(path, args.lang)
    print(json.dumps(result, indent=2))
    return 0 if result['structure_verified'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
