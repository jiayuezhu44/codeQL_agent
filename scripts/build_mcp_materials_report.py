#!/usr/bin/env python3
"""Archive the four primary MCP snapshots; generate lossless-text Word materials.

Standard library only. No experiment, source, or Excel file is modified.
Usage: python scripts/build_mcp_materials_report.py [--root PROJECT] [--out OUTPUT]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
import os

MODES = ('rag_atomic_mcp', 'rag_whole_mcp',
         'rag_atomic_no_metaop_mcp', 'rag_whole_no_metaop_mcp')
EXCELS = ('本轮实验初步分析_20261105.xlsx', '逐轮工具调用分析.xlsx')
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
NS = {'w': W, 'r': R}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def text_from_bytes(data):
    # Word represents line endings as layout breaks. Bytes remain in originals.zip.
    text = data.decode('utf-8')
    if re.search('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', text):
        raise ValueError('Source contains an XML-illegal character; refusing to silently delete it')
    return text.replace('\r\n', '\n').replace('\r', '\n')


class Word:
    """Small OOXML writer with live bookmark links and verifiable raw-text blocks."""
    def __init__(self, path, title, lang='zh'):
        self.path, self.title, self.lang = path, title, lang
        self.body, self.headings, self.rels, self.raw_parts = [], [], [], []
        self.counter = 0
        self.p(title, 'Title')

    def p(self, text='', style='Normal'):
        self.body.append(f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>'
                         f'<w:r><w:t xml:space="preserve">{escape(str(text))}</w:t></w:r></w:p>')

    def h(self, title, level=1, anchor=None):
        self.counter += 1
        anchor = anchor or f'h{self.counter}'
        self.headings.append((level, title, anchor))
        self.body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading{level}"/></w:pPr>'
                         f'<w:bookmarkStart w:id="{self.counter}" w:name="{anchor}"/>'
                         f'<w:r><w:t>{escape(title)}</w:t></w:r>'
                         f'<w:bookmarkEnd w:id="{self.counter}"/></w:p>')
        return anchor

    def link_xml(self, label, target=None, anchor=None):
        attrs = ''
        if target is not None:
            rel = os.path.relpath(target, self.path.parent).replace(os.sep, '/')
            url = quote(rel, safe='/._-') + ('#'+anchor if anchor else '')
            self.rels.append((f'link{len(self.rels)+1}', url))
            attrs += f' r:id="{self.rels[-1][0]}"'
        elif anchor:
            attrs += f' w:anchor="{anchor}"'
        return (f'<w:hyperlink{attrs} w:history="1"><w:r><w:rPr><w:rStyle w:val="Hyperlink"/>'
                f'</w:rPr><w:t>{escape(label)}</w:t></w:r></w:hyperlink>')

    def link(self, label, target=None, anchor=None):
        self.body.append('<w:p>'+self.link_xml(label, target, anchor)+'</w:p>')

    def raw(self, fid, text, start=0):
        """No injected line numbers, pretty printing, trimming, or JSON decoding."""
        end = start + len(text)
        self.raw_parts.append({'id': fid, 'start': start, 'end': end,
                               'sha256_text': digest(text.encode('utf-8'))})
        self.body.append(f'<w:sdt><w:sdtPr><w:tag w:val="raw|{fid}|{start}|{end}"/></w:sdtPr><w:sdtContent>')
        # Layout-only paragraph boundaries keep long JSON events editable in Word.
        for offset in range(0, max(1, len(text)), 4000):
            chunk = text[offset:offset+4000]
            payload = escape(chunk).replace('\t', '</w:t><w:tab/><w:t xml:space="preserve">')
            payload = payload.replace('\n', '</w:t><w:br/><w:t xml:space="preserve">')
            self.body.append('<w:p><w:pPr><w:pStyle w:val="RawText"/></w:pPr>'
                             '<w:r><w:t xml:space="preserve">'+payload+'</w:t></w:r></w:p>')
        self.body.append('</w:sdtContent></w:sdt>')

    def save(self):
        toc_title = '可点击目录' if self.lang == 'zh' else 'Clickable contents'
        toc = ['<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>'+toc_title+'</w:t></w:r></w:p>']
        for level, title, anchor in self.headings:
            toc.append(f'<w:p><w:pPr><w:ind w:left="{(level-1)*220}"/></w:pPr>'
                       + self.link_xml(title, anchor=anchor) + '</w:p>')
        toc.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        body = ''.join(self.body[:1]+toc+self.body[1:])
        sect = ('<w:sectPr><w:footerReference w:type="default" r:id="footer"/>'
                '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1000" w:right="850" '
                'w:bottom="1000" w:left="850" w:header="400" w:footer="400"/></w:sectPr>')
        xml = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>{body}{sect}</w:body></w:document>'
        styles = [f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                  '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Microsoft YaHei"/>'
                  '<w:sz w:val="20"/><w:lang w:val="en-US" w:eastAsia="zh-CN"/>'
                  '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="80"/>'
                  '</w:pPr></w:pPrDefault></w:docDefaults>',
                  '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>',
                  '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>',
                  '<w:style w:type="paragraph" w:styleId="RawText"><w:name w:val="Raw Text"/><w:pPr><w:spacing w:after="0" w:before="0" w:line="200" w:lineRule="auto"/><w:wordWrap w:val="1"/><w:widowControl w:val="0"/></w:pPr><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="Microsoft YaHei"/><w:sz w:val="16"/></w:rPr></w:style>',
                  '<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:rPr><w:color w:val="0563C1"/><w:u w:val="single"/></w:rPr></w:style>']
        for i in range(1, 6):
            styles.append(f'<w:style w:type="paragraph" w:styleId="Heading{i}"><w:name w:val="heading {i}"/>'
                          f'<w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="150" w:after="80"/>'
                          f'<w:outlineLvl w:val="{i-1}"/></w:pPr><w:rPr><w:b/><w:sz w:val="{30-i*2}"/></w:rPr></w:style>')
        styles.append('</w:styles>')
        rels = [f'<Relationships xmlns="{PKG}"><Relationship Id="styles" Type="{R}/styles" Target="styles.xml"/>',
                f'<Relationship Id="footer" Type="{R}/footer" Target="footer1.xml"/>']
        rels += [f'<Relationship Id="{rid}" Type="{R}/hyperlink" Target={quoteattr(url)} TargetMode="External"/>' for rid, url in self.rels]
        rels.append('</Relationships>')
        content_types = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="xml" ContentType="application/xml"/>'
                         '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                         '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                         '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(self.path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('[Content_Types].xml', content_types)
            z.writestr('_rels/.rels', f'<Relationships xmlns="{PKG}"><Relationship Id="doc" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>')
            z.writestr('word/document.xml', xml)
            z.writestr('word/styles.xml', ''.join(styles))
            z.writestr('word/_rels/document.xml.rels', ''.join(rels))
            z.writestr('word/footer1.xml', f'<w:ftr xmlns:w="{W}"><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:fldSimple w:instr="PAGE"/></w:p></w:ftr>')
        return {'path': str(self.path), 'raw_parts': self.raw_parts}


class Builder:
    def __init__(self, root, out, max_chars):
        self.root, self.out, self.max_chars = root, out, max_chars
        self.files, self.by_path, self.missing, self.docs = {}, {}, [], []
        self.archive = zipfile.ZipFile(out/'originals.zip', 'w', zipfile.ZIP_DEFLATED)
        self.snapshots = [s for s in read_json(root/'output/mcp/实验索引.json')['snapshots']
                          if s['primary'] and s['mode'] in MODES]
        assert {s['mode'] for s in self.snapshots} == set(MODES)
        self.snapshots.sort(key=lambda s: MODES.index(s['mode']))
        self.register(root/'output/mcp/实验索引.json', kind='source_index')
        self.cases = []

    def register(self, path, **context):
        rel = path.relative_to(self.root).as_posix()
        if rel in self.by_path:
            return self.by_path[rel]
        if not path.exists():
            self.missing.append({'path': rel, **context})
            return None
        data = path.read_bytes()
        fid = 'f'+digest(rel.encode())[:20]
        self.files[fid] = {'id': fid, 'path': rel, 'bytes': len(data),
                           'sha256': digest(data), **context}
        self.by_path[rel] = fid
        self.archive.writestr(rel, data)
        return fid

    def txt(self, fid):
        return text_from_bytes(self.archive.read(self.files[fid]['path']))

    def inspect(self):
        for s in self.snapshots:
            mode = s['mode']
            batch = self.root/'output'/s['destination'].replace('\\', '/')
            summary_id = self.register(batch/'summary.json', kind='batch_summary', mode=mode)
            rows = read_json(batch/'summary.json')
            assert len(rows) == 20, (mode, len(rows))
            for row in rows:
                rule = row['rule_id']
                dirs = list((batch/rule/mode).glob('ql_agent_*/results'))
                if len(dirs) != 1:
                    raise ValueError(f'Ambiguous or missing results directory: {mode}/{rule}: {dirs}')
                res = dirs[0]
                assert 'gpt-5.6-luna' in str(res), res
                n = row['status']['total_iterations']
                names = {p.name: p for p in res.iterdir() if p.is_file()}
                actual = set(range(1, n+1))
                for name in names:
                    m = re.search(r'(?:phase3_iter_|feedback_iter_|query-iter-|evaluation_iter_)(\d+)', name)
                    if m:
                        actual.add(int(m[1]))
                case = {'mode': mode, 'rule': rule, 'results': res.relative_to(self.root).as_posix(),
                        'recorded_output_dir': row['status']['output_dir'], 'iterations_recorded': n,
                        'summary_id': summary_id, 'process': [], 'rounds': [], 'context': []}
                for name in ('iterative_metadata.json', 'ast_nodes.csv'):
                    case['context'].append(self.register(res/name, kind='context', mode=mode, rule=rule))
                # New runs plan in Phase 2; historical runs plan in Phase 1.
                planning_phase = 2 if 'phase2_prompt.txt' in names else 1
                for name in (f'phase{planning_phase}_prompt.txt', f'phase{planning_phase}_output.txt'):
                    fid = self.register(res/name, kind='process', mode=mode, rule=rule, phase=planning_phase, iteration=0)
                    case['process'].append({'id': fid, 'name': name, 'phase': planning_phase, 'iteration': 0})
                for i in sorted(actual):
                    round_ = {'iteration': i, 'ql': [], 'feedback': None, 'evidence': []}
                    for name in (f'phase3_iter_{i}_prompt.txt', f'phase3_iter_{i}_output.txt'):
                        fid = self.register(res/name, kind='process', mode=mode, rule=rule, phase=3, iteration=i)
                        case['process'].append({'id': fid, 'name': name, 'phase': 3, 'iteration': i})
                    qls = sorted(p for name, p in names.items() if re.search(rf'query-iter-{i}(?:\D.*)?\.ql$', name))
                    if not qls:
                        qls = [res/f'{rule}-query-iter-{i}.ql']
                    for p in qls:
                        round_['ql'].append(self.register(p, kind='ql', mode=mode, rule=rule, iteration=i))
                    round_['feedback'] = self.register(res/f'feedback_iter_{i}.txt', kind='feedback', mode=mode, rule=rule, iteration=i)
                    for name in (f'evaluation_iter_{i}.json', f'compilation_iter_{i}.txt', f'execution_iter_{i}.txt'):
                        round_['evidence'].append(self.register(res/name, kind='evaluation_evidence', mode=mode, rule=rule, iteration=i))
                    case['rounds'].append(round_)
                self.cases.append(case)
            print(f'Inventoried {mode}: {len(rows)} rules', flush=True)
        rule_sets = [{c['rule'] for c in self.cases if c['mode'] == m} for m in MODES]
        assert all(x == rule_sets[0] for x in rule_sets)
        manifest_path = self.root/'datasets/ha_selected_30/download_manifest.json'
        self.register(manifest_path, kind='dataset_manifest')
        dm = read_json(manifest_path)
        self.rules = []
        for rec in dm['records']:
            if rec['rule_id'] not in rule_sets[0]:
                continue
            item = {'rule': rec['rule_id'], 'sources': []}
            for f in rec['files']:
                fid = self.register(manifest_path.parent/f['path'], kind='rule_original', rule=rec['rule_id'],
                                    source_url=f['source_url'], raw_url=f['raw_url'])
                if fid and self.files[fid]['sha256'] != f['sha256']:
                    raise ValueError(f'Raw dataset checksum mismatch: {f["path"]}')
                item['sources'].append(fid)
            self.rules.append(item)
        assert len(self.rules) == 20
        order = {x['rule']: i for i, x in enumerate(self.rules)}
        self.cases.sort(key=lambda x: (MODES.index(x['mode']), order[x['rule']]))
        self.excels = []
        for name in EXCELS:
            p = self.root/'outputs/latest_batch_20261103'/name
            fid = self.register(p, kind='excel_attachment')
            if not fid:
                continue
            dest = self.out/'attachments'/name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(p, dest)
            assert digest(dest.read_bytes()) == self.files[fid]['sha256']
            with zipfile.ZipFile(dest) as z:
                x = ET.fromstring(z.read('xl/workbook.xml'))
                sheets = [e.attrib['name'] for e in x.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet')]
            self.excels.append({'id': fid, 'name': name, 'sheets': sheets})

    def file_body(self, doc, fid, level=4, start=0, end=None, part=None):
        if not fid:
            doc.p('文件缺失，未补造内容。' if doc.lang == 'zh' else 'File missing; no content has been fabricated.')
            return None
        f = self.files[fid]
        text = self.txt(fid)
        end = len(text) if end is None else end
        anchor = f'{fid}_{start}'
        title = Path(f['path']).name + (f' [{start}:{end}]' if part else '')
        doc.h(title, level, anchor)
        doc.p(('原始项目路径：' if doc.lang == 'zh' else 'Original project path: ')+f['path'])
        doc.p('SHA-256: '+f['sha256'])
        if part:
            doc.p(('连续文本分段，字符范围 [起点, 终点)，完整文件位于 originals.zip：' if doc.lang == 'zh'
                   else 'Consecutive text segment, character interval [start, end); complete file in originals.zip: ')+f'{start}:{end}')
        if f.get('source_url'):
            doc.p(f['source_url'])
        doc.raw(fid, text[start:end], start)
        return anchor

    def save(self, doc):
        self.docs.append(doc.save())

    def process_documents(self):
        self.process_map = {'zh': {}, 'en': {}}
        for lang in ('zh', 'en'):
            master_path = self.out/('过程原件_中文版.docx' if lang == 'zh' else 'Process_originals_EN.docx')
            master = Word(master_path, '四组 MCP 实验过程原件（中文版）' if lang == 'zh' else 'Original Process Materials: Four MCP Experiments', lang)
            master.p('目录、标题、说明采用中文；所有原始文件正文保持原语言。点击链接打开分卷并跳转到文件。' if lang == 'zh'
                     else 'Headings and notes are in English; source contents remain untranslated. Links open the corresponding volume and file bookmark.')
            master.p('长文件分段连续收录；字符区间使用 UTF-8 解码并将换行表示统一后的文本位置，不是字节位置。原始字节完整保存在 originals.zip。' if lang == 'zh'
                     else 'Long files are included in consecutive segments. Character ranges refer to UTF-8 decoded text with normalized line endings, not byte offsets. Original bytes are preserved in originals.zip.')
            for mode in MODES:
                master.h(mode, 1)
                for ci, case in enumerate([c for c in self.cases if c['mode'] == mode], 1):
                    master.h(case['rule'], 2)
                    # Keep small files together. Large files continue into numbered volumes.
                    volumes, current, used = [], [], 0
                    for entry in case['process']:
                        text = self.txt(entry['id']) if entry['id'] else ''
                        pos = 0
                        while True:
                            if used >= self.max_chars:
                                volumes.append(current); current, used = [], 0
                            end = min(len(text), pos+self.max_chars-used)
                            current.append((entry, pos, end))
                            used += end-pos
                            if end == len(text):
                                break
                            pos = end
                    if current:
                        volumes.append(current)
                    for vi, parts in enumerate(volumes, 1):
                        path = self.out/'process'/lang/mode/f'{ci:02d}_{case["rule"]}_{vi:02d}.docx'
                        label = f'{mode} / {case["rule"]} / '+(('分卷 ' if lang == 'zh' else 'Volume ')+str(vi))
                        doc = Word(path, label, lang)
                        doc.link('返回过程总目录' if lang == 'zh' else 'Return to process index', master_path)
                        doc.p(('原记录结果目录：' if lang == 'zh' else 'Output directory recorded by the run: ')+case['recorded_output_dir'])
                        doc.h(mode, 1); doc.h(case['rule'], 2)
                        previous = None
                        for entry, start, end in parts:
                            stage = (entry['phase'], entry['iteration'])
                            if stage != previous:
                                doc.h(f'Phase {stage[0]}'+((f' / 第 {stage[1]} 轮' if lang == 'zh' else f' / Iteration {stage[1]}') if stage[1] else ''), 3)
                                previous = stage
                            anchor = self.file_body(doc, entry['id'], start=start, end=end,
                                                    part=start != 0 or (entry['id'] and end != len(self.txt(entry['id']))))
                            if entry['id']:
                                self.process_map[lang].setdefault(entry['id'], []).append({'path':path,'anchor':anchor,'start':start,'end':end})
                        self.save(doc)
                    previous = None
                    for entry in case['process']:
                        stage=(entry['phase'], entry['iteration'])
                        if stage != previous:
                            master.h(f'Phase {stage[0]}'+((f' / 第 {stage[1]} 轮' if lang == 'zh' else f' / Iteration {stage[1]}') if stage[1] else ''), 3)
                            previous=stage
                        if entry['id']:
                            locs=self.process_map[lang][entry['id']]
                            for loc in locs:
                                label=entry['name']+(f' [{loc["start"]}:{loc["end"]}]' if len(locs)>1 else '')
                                master.link(label,loc['path'],loc['anchor'])
                        else:
                            master.p(entry['name']+('：缺失' if lang=='zh' else ': MISSING'))
                    print(f'Generated {lang} {mode}/{case["rule"]}: {len(volumes)} volume(s)',flush=True)
            master.h('具体实验分析（留空）' if lang=='zh' else 'Detailed experimental analysis (blank)',1)
            master.p()
            master.h('总结（留空）' if lang=='zh' else 'Summary (blank)',1);master.p()
            self.save(master)

    def report(self):
        doc=Word(self.out/'实验分析报告.docx','四组 MCP 实验材料与分析报告')
        doc.h('第一部分：原始实验材料')
        doc.h('1. 实验总体介绍',2)
        doc.p('本报告仅整理四组 MCP 正式实验快照，每组对应相同的20条规则，共80个实验任务。材料来自 output/mcp/实验索引.json 中 primary=true 的快照，模型标记均为 gpt-5.6-luna。原始记录中的成功、失败及所有实际存在轮次均保留。所有新增分析区为空白，不填写原因或结论。')
        for s in self.snapshots:
            doc.h(s['mode'],3)
            doc.p('快照目录：output/'+s['destination'].replace('\\','/'))
            doc.p('原始批次：'+'；'.join(s['original_batches']))
            if s['merge']:
                doc.p('该快照由原批次前13条与同模型补跑后7条合并；每条规则保留索引选定运行的全部实际轮次。被替代的历史快照不属于本报告范围。')
        doc.h('Excel 原始附件介绍',3)
        for x in self.excels:
            doc.link(x['name'],self.out/'attachments'/x['name'])
            doc.p('工作表：'+'、'.join(x['sheets']))
            doc.p('用途：查阅既有实验统计及逐例、逐轮记录。' if x['name']==EXCELS[0] else '用途：查阅既有工具事件、逐轮调用、QL写入和诊断记录。')
        doc.p('Excel 原件可能包含本报告四组之外的既有统计或分析，按要求整份原样附上；正文不引入其他实验组，也不复述附件中的结论。')
        doc.h('保真及检索说明',3)
        doc.p('正文中的 YAML、测试代码、QL、Feedback、Prompt、Output 均直接取自文件，不删减、不翻译、不格式化 JSON、不添加源码行号。Word 自动换行及排版分段不改变文本内容；CRLF/CR 在 Word 中表示为换行。originals.zip 保留原始字节，manifest.json 记录原始路径及 SHA-256。长文件分卷时保持字符顺序，validation.json 记录正文完整性与链接检查。')
        doc.link('中文过程原件总目录',self.out/'过程原件_中文版.docx')
        doc.link('English process originals index',self.out/'Process_originals_EN.docx')
        doc.h('2. 20条规则原件',2)
        for i,r in enumerate(self.rules,1):
            doc.h(f'{i:02d}. {r["rule"]}',3,'rule_'+str(i))
            for fid in r['sources']:
                self.file_body(doc,fid)
        doc.h('3. 所有轮次 QL、Feedback 与逐轮分析',2)
        for mode in MODES:
            doc.h(mode,3)
            for case in [c for c in self.cases if c['mode']==mode]:
                doc.h(case['rule'],4)
                doc.p('原始结果目录：'+case['results'])
                doc.p('原运行记录路径：'+case['recorded_output_dir'])
                doc.p(f'记录轮数：{case["iterations_recorded"]}；实际收录轮次：'+', '.join(str(r['iteration']) for r in case['rounds'])+'。不足5轮时不补造未运行轮次。')
                for ent in case['process']:
                    if ent['phase']==1 and ent['id']:
                        for loc in self.process_map['zh'][ent['id']]:
                            doc.link(ent['name'],loc['path'],loc['anchor'])
                for r in case['rounds']:
                    i=r['iteration'];doc.h(f'第 {i} 轮',5)
                    for fid in r['ql']:
                        if fid:doc.link('本轮 QL：'+Path(self.files[fid]['path']).name,anchor=f'{fid}_0')
                    if r['feedback']:doc.link('本轮 Feedback',anchor=f'{r["feedback"]}_0')
                    for ent in case['process']:
                        if ent['iteration']==i and ent['phase']==3 and ent['id']:
                            for loc in self.process_map['zh'][ent['id']]:
                                doc.link(ent['name'],loc['path'],loc['anchor'])
                    for fid in r['evidence']:
                        if fid:doc.p('辅助记录（originals.zip 内原件）：'+self.files[fid]['path'])
                    for fid in r['ql']:self.file_body(doc,fid,5)
                    self.file_body(doc,r['feedback'],5)
                    doc.h('本轮分析（留空）',5)
                    for field in ('语义偏差对应原始文件、阶段及位置：','误报/漏报及对应证据：','本轮分析：'):
                        doc.p(field);doc.p()
                doc.h('该规则跨轮变化分析（留空）',5)
                doc.p('按最多5轮的实际记录填写变化分析：');doc.p();doc.p()
        doc.h('4. 总的分析和结论（留空）',2);doc.p()
        doc.h('第二部分：实验结果分析')
        doc.h('1. 分析规划 / Phase 3 原始文件索引',2)
        doc.link('过程原件（中文版）',self.out/'过程原件_中文版.docx')
        doc.link('Process originals (English headings)',self.out/'Process_originals_EN.docx')
        doc.h('2. 具体实验分析框架（留空）',2)
        doc.p('各规则逐轮分析与跨轮变化分析的填写位置已设在第一部分对应原件后。以下为综合追溯框架；不预填判断。')
        for mode in MODES:
            doc.h(mode,3)
            for case in [c for c in self.cases if c['mode']==mode]:
                doc.h(case['rule'],4)
                doc.p('可追溯轮次：'+', '.join(str(r['iteration']) for r in case['rounds']))
                for field in ('分析规划 Prompt / Output 证据位置：','Phase 3 轮次、Prompt / Output 证据位置：','QL / Feedback 对应文件及位置：','语义偏差：','误报、漏报与偏差的关系：','跨轮变化：'):
                    doc.p(field);doc.p()
        doc.h('3. 总结（留空）',2);doc.p()
        doc.h('附录：缺失文件登记')
        if not self.missing:doc.p('本次清单中的预期文件均存在。')
        for m in self.missing:doc.p(json.dumps(m,ensure_ascii=False))
        doc.p('缺失记录只说明磁盘中未找到该文件，不推断缺失原因；编译或执行未完成时可能不存在评估文件。')
        self.save(doc)

    def validate(self):
        counts=collections.Counter(); all_anchors={}; links=[]; coverage=collections.defaultdict(list)
        for info in self.docs:
            path=Path(info['path'])
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None
                xml=ET.fromstring(z.read('word/document.xml'))
                anchors={e.attrib['{'+W+'}name'] for e in xml.findall('.//w:bookmarkStart',NS)}
                assert len(anchors)==len(xml.findall('.//w:bookmarkStart',NS)),path
                all_anchors[path.resolve()]=anchors
                relxml=ET.fromstring(z.read('word/_rels/document.xml.rels'))
                rels={r.attrib['Id']:r.attrib['Target'] for r in relxml if r.attrib.get('TargetMode')=='External'}
                for e in xml.findall('.//w:hyperlink',NS):
                    rid=e.attrib.get('{'+R+'}id');a=e.attrib.get('{'+W+'}anchor')
                    if rid:
                        url, _, fragment = rels[rid].partition('#')
                        target=(path.parent/unquote(url)).resolve()
                        a=fragment or a
                    else:
                        target=path.resolve()
                    links.append((target,a))
                expected={(p['id'],p['start'],p['end']):p['sha256_text'] for p in info['raw_parts']}
                for block in xml.findall('.//w:sdt',NS):
                    tag=block.find('w:sdtPr/w:tag',NS).attrib['{'+W+'}val']
                    _,fid,start,end=tag.split('|');start,end=int(start),int(end)
                    pieces=[]
                    for e in block.find('w:sdtContent',NS).iter():
                        if e.tag=='{'+W+'}t':pieces.append(e.text or '')
                        elif e.tag=='{'+W+'}br':pieces.append('\n')
                        elif e.tag=='{'+W+'}tab':pieces.append('\t')
                    text=''.join(pieces)
                    assert digest(text.encode())==expected[(fid,start,end)],(path,fid,start)
                    assert len(text)==end-start
                    lang='zh' if '/process/zh/' in path.as_posix() else 'en' if '/process/en/' in path.as_posix() else 'report'
                    coverage[(lang,fid)].append((start,end))
                    counts['verified_text_segments']+=1
                counts['word_documents']+=1
        for target,anchor in links:
            assert target.exists(),target
            if anchor:assert anchor in all_anchors[target],(target,anchor)
        for fid,f in self.files.items():
            langs=('zh','en') if f['kind']=='process' else ('report',) if f['kind'] in ('rule_original','ql','feedback') else ()
            for lang in langs:
                ranges=sorted(coverage[(lang,fid)]);pos=0
                for start,end in ranges:
                    assert start==pos,(lang,fid,ranges);pos=end
                assert pos==len(self.txt(fid)),(lang,fid,pos)
            assert digest(self.archive.read(f['path']))==f['sha256']
        counts['verified_links']=len(links)
        counts['archived_files']=len(self.files)
        counts['missing_files']=len(self.missing)
        counts['selected_groups']=len(self.snapshots)
        counts['rules']=len(self.rules)
        counts['cases']=len(self.cases)
        counts['rounds']=sum(len(c['rounds']) for c in self.cases)
        return dict(counts)

    def run(self):
        self.inspect()
        self.process_documents()
        self.report()
        print('Validating original bytes, Word text, coverage, and links...',flush=True)
        stats=self.validate()
        self.archive.close()
        manifest={'snapshots':self.snapshots,'cases':self.cases,'rules':self.rules,
                  'files':list(self.files.values()),'missing':self.missing,'documents':self.docs,
                  'statistics':stats,'process_locations':self.process_map}
        # All delivery paths are portable, relative to the delivery directory.
        def relative(value):
            if isinstance(value,Path):return value.relative_to(self.out).as_posix()
            if isinstance(value,dict):return {k:relative(v) for k,v in value.items()}
            if isinstance(value,list):return [relative(v) for v in value]
            if isinstance(value,str) and value.startswith(str(self.out)+os.sep):return Path(value).relative_to(self.out).as_posix()
            return value
        (self.out/'manifest.json').write_text(json.dumps(relative(manifest),ensure_ascii=False,indent=2),encoding='utf-8')
        (self.out/'validation.json').write_text(json.dumps({'passed':True,**stats},ensure_ascii=False,indent=2),encoding='utf-8')
        (self.out/'missing_files.json').write_text(json.dumps(self.missing,ensure_ascii=False,indent=2),encoding='utf-8')
        (self.out/'README.txt').write_text(
            '四组 MCP 实验原始材料交付\n\n'
            '1. 实验分析报告.docx：20条原始YAML及测试源码、四组所有实际轮次QL与Feedback、空白分析框架。\n'
            '2. 过程原件_中文版.docx / Process_originals_EN.docx：可点击总目录，链接到 process 下完整分卷。\n'
            '3. attachments：两份Excel原件，不删表、不更改统计内容。\n'
            '4. originals.zip：以项目相对路径保存原始字节，包括正文材料与辅助评估记录。\n'
            '5. manifest.json / validation.json / missing_files.json：来源、分段位置、SHA-256、覆盖及链接验证、缺失登记。\n'
            '6. build_mcp_materials_report.py：Python 3 标准库脚本，无额外依赖。\n\n'
            '请整体保留目录结构。在Word中Ctrl+单击链接跳转；每个文档也可通过导航窗格中的标题定位。\n'
            '原始JSONL不美化、不解析成摘要。长行仅进行Word排版分段，原文字符已逐段校验。\n'
            '分析区留空；原件及Excel内部已有的分析文字属于原件，未删除或改写。\n'
            '重新生成：python scripts/build_mcp_materials_report.py --out outputs/mcp_materials_report\n'
            '如从此目录运行脚本：python build_mcp_materials_report.py --root <项目根目录> --out <新的输出目录>\n'
            '验证不依赖Word刷新目录；所有目录链接已写入文档。未依赖Word/LibreOffice做分页渲染。\n',encoding='utf-8')
        shutil.copyfile(Path(__file__),self.out/'build_mcp_materials_report.py')
        print(json.dumps(stats,ensure_ascii=False,indent=2),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,default=Path('outputs/mcp_materials_report'))
    parser.add_argument('--max-volume-chars',type=int,default=600_000)
    args=parser.parse_args()
    root=args.root.resolve();out=args.out.resolve()
    if args.max_volume_chars<10_000:parser.error('--max-volume-chars must be >= 10000')
    if out.exists() and any(out.iterdir()):parser.error('Output directory must be empty; choose a new --out to preserve earlier deliveries')
    out.mkdir(parents=True,exist_ok=True)
    Builder(root,out,args.max_volume_chars).run()


if __name__=='__main__':
    main()
