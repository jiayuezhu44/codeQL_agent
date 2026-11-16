#!/usr/bin/env python3

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
import time
import logging
import chromadb
from typing import List, Dict, Any, Set
from pathlib import Path
from bs4 import BeautifulSoup
import re
import hashlib
from urllib.parse import urljoin, urlparse
from datetime import datetime
import concurrent.futures
import threading
from queue import Queue
import os
import json
import ast
import tempfile
from src.config import CHROMA_DB_PATH, LIBRARY_QLPACK_PATH, QUERY_QLPACK_PATH

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CodeQLDocsFetcher:
    
    def __init__(self, data_dir: str = None, max_workers: int = 8, language: str = "python", security_only: bool = False):
        if data_dir is None:
            data_dir = (Path(__file__).resolve().parent.parent / 'knowledge_base' / 'chroma_db_java'
                        if language == 'java' else CHROMA_DB_PATH)
        
        self.language = language
        self.security_only = security_only
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.raw_documents_dir = Path(__file__).resolve().parent.parent / 'knowledge_base' / ('raw_documents_java' if language == 'java' else 'raw_documents')
        
        self.report_dir = self.raw_documents_dir.parent / ('reports_java' if language == 'java' else 'reports') / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.report_dir.mkdir(parents=True, exist_ok=False)
        self.report_lock = threading.Lock()
        self.report_counts = {}
        self.report_sources = set()
        for name in ('manifest.jsonl', 'failures.jsonl'):
            (self.report_dir / name).touch()
        self.chroma_client = None  # Initialize inside the reported run.

        self.chroma_lock = threading.Lock()
        
        self.max_workers = max_workers
        self.request_delay = 0.5  
        
        self.session_pool = Queue()
        for _ in range(max_workers):
            session = requests.Session()
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (compatible; CodeQL-Documentation-Fetcher/1.0)',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Connection': 'keep-alive',
            })
            self.session_pool.put(session)
        
        # Track visited URLs with thread safety
        self.visited_urls = set()
        self.visited_lock = threading.Lock()
        
        # Progress tracking
        self.progress = {
            'total_urls': 0,
            'fetched': 0,
            'failed': 0,
            'start_time': None
        }
        self.progress_lock = threading.Lock()
        
        # Documentation sources
        self.doc_sources = {
            'python_stdlib': {
                'base_url': 'https://codeql.github.com/codeql-standard-libraries/python/index.html',
                'collection': 'codeql_python_stdlib'
            },
            'ql_reference': {
                'base_url': 'https://codeql.github.com/docs/ql-language-reference/',
                'collection': 'codeql_ql_reference'
            },
            'language_guides': {
                'urls': [
                    'https://codeql.github.com/docs/codeql-language-guides/basic-query-for-python-code/',
                    'https://codeql.github.com/docs/codeql-language-guides/codeql-library-for-python/',
                    'https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-python/',
                    'https://codeql.github.com/docs/codeql-language-guides/using-api-graphs-in-python/',
                    'https://codeql.github.com/docs/codeql-language-guides/functions-in-python/',
                    'https://codeql.github.com/docs/codeql-language-guides/expressions-and-statements-in-python/',
                    'https://codeql.github.com/docs/codeql-language-guides/analyzing-control-flow-in-python/',
                    'https://codeql.github.com/docs/codeql-language-guides/customizing-library-models-for-python/'
                ],
                'collection': 'codeql_language_guides'
            },
            'local_codeql_queries': {
                'local_path': LIBRARY_QLPACK_PATH,
                'collection': 'codeql_local_queries'
            },
            'local_codeql_pack_queries': {
                'local_path': QUERY_QLPACK_PATH,
                'collection': 'codeql_local_queries'
            }
        }
    
        if language == 'java':
            packs = Path(__file__).resolve().parent.parent / 'codeql_runtime' / 'codeql' / 'qlpacks' / 'codeql'
            self.doc_sources['local_codeql_queries']['local_path'] = str(packs / 'java-all' / '9.3.2' / 'semmle')
            self.doc_sources['local_codeql_pack_queries']['local_path'] = str(packs / 'java-queries' / '1.11.12')
            self.doc_sources['python_stdlib']['base_url'] = 'https://codeql.github.com/codeql-standard-libraries/java/index.html'
            self.doc_sources['language_guides']['urls'] = [
                'https://codeql.github.com/docs/codeql-language-guides/' + page + '/'
                for page in (
                    'basic-query-for-java-code', 'codeql-library-for-java',
                    'analyzing-data-flow-in-java',
                    'abstract-syntax-tree-classes-for-working-with-java-programs',
                    'annotations-in-java', 'customizing-library-models-for-java-and-kotlin',
                    'javadoc', 'navigating-the-call-graph',
                    'overflow-prone-comparisons-in-java', 'types-in-java',
                    'working-with-source-locations',
                )
            ]

    def record_result(self, source, stage, status, error=None, message='', raw_path='', document_id=''):
        record = {'source': str(source), 'stage': stage, 'status': status,
                  'error_type': type(error).__name__ if error else '',
                  'message': str(error) if error else message, 'attempts': 1,
                  'raw_path': str(raw_path), 'document_id': document_id,
                  'time': datetime.now().isoformat()}
        with self.report_lock:
            with (self.report_dir / 'manifest.jsonl').open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + '\n')
            if status in ('failed', 'needs_review'):
                with (self.report_dir / 'failures.jsonl').open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(record, ensure_ascii=False) + '\n')
            counts = self.report_counts.setdefault(stage, {})
            counts[status] = counts.get(status, 0) + 1
            if stage in ('download', 'read_file'):
                self.report_sources.add(str(source))

    def write_report_summary(self):
        summary = {'sources_attempted': len(self.report_sources),
                   'stage_counts': self.report_counts,
                   'failed_events': sum(c.get('failed', 0) for c in self.report_counts.values()),
                   'needs_review_events': sum(c.get('needs_review', 0) for c in self.report_counts.values()),
                   'counting': 'download/extract/read_file count sources; archive/chroma count documents; excluded counts directories'}
        (self.report_dir / 'summary.json').write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        logger.info('Report: %s', self.report_dir)
        logger.info('Sources attempted: %s; failed events: %s; needs review: %s',
                    summary['sources_attempted'], summary['failed_events'], summary['needs_review_events'])
        for stage, counts in self.report_counts.items():
            logger.info('%s: %s', stage, counts)
        return summary

    def get_session(self) -> requests.Session:
        return self.session_pool.get()
    
    def return_session(self, session: requests.Session) -> None:
        self.session_pool.put(session)
    
    def setup_collections(self) -> Dict[str, chromadb.Collection]:
        """Setup ChromaDB collections for different document types."""
        collections = {}
        
        collection_configs = [
            ('codeql_python_stdlib', f'CodeQL {self.language} Standard Library Documentation'),
            ('codeql_ql_reference', 'CodeQL QL Language Reference'),
            ('codeql_language_guides', 'CodeQL Language Guides'),
            ('codeql_local_queries', f'Local CodeQL {self.language} Queries and Libraries'),
        ]
        
        for name, description in collection_configs:
            try:
                collection = self.chroma_client.get_collection(name=name)
                logger.info(f"Using existing collection: {name} ({collection.count()} docs)")
            except:
                collection = self.chroma_client.create_collection(
                    name=name,
                    metadata={"description": description}
                )
                logger.info(f"Created new collection: {name}")
            
            collections[name] = collection
        
        return collections
    
    def fetch_page_content(self, url: str) -> Dict[str, Any]:
        """Fetch and process a single page with error handling."""
        # Check if already visited
        with self.visited_lock:
            if url in self.visited_urls:
                return None
            self.visited_urls.add(url)
        
        session = self.get_session()
        stage = 'download'
        try:
            time.sleep(self.request_delay)  # Rate limiting
            response = session.get(url, timeout=30)
            response.raise_for_status()
            
            self.record_result(url, 'download', 'success')
            stage = 'extract'
            # Process content
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract title
            title = soup.find('h1')
            if title:
                title_text = title.get_text().strip()
            else:
                title_tag = soup.find('title')
                title_text = title_tag.get_text().strip() if title_tag else url.split('/')[-1]
            
            # Extract main content
            is_python_stdlib = urlparse(url).path.startswith(f'/codeql-standard-libraries/{self.language}/')
            content_div = soup.find('div', id='content') if is_python_stdlib else (soup.find('main') or 
                          soup.find('div', class_='content') or 
                          soup.find('article') or
                          soup.find('div', class_='documentation'))
            
            if content_div:
                for elem in content_div.find_all(['nav', 'aside', 'footer', 'header', 'script', 'style']):
                    elem.decompose()
                content_text = (self._extract_python_stdlib_content(content_div) if is_python_stdlib
                                else self._extract_structured_content(content_div))
            else:
                content_text = soup.get_text()
            
            # Extract metadata and code examples
            metadata = self._extract_page_metadata(soup, url)
            code_examples = self._extract_code_examples(
                content_div if is_python_stdlib and content_div is not None else soup)
            
            if not content_text.strip():
                raise ValueError('Extracted body is empty')
            reasons = []
            if content_div is None:
                reasons.append('No main content container; used whole-page text')
            if len(content_text.strip()) < 100:
                reasons.append('Extracted body shorter than 100 characters')
            self.record_result(url, 'extract', 'needs_review' if reasons else 'success',
                               message='; '.join(reasons))
            # Update progress
            with self.progress_lock:
                self.progress['fetched'] += 1
                if self.progress['fetched'] % 100 == 0:
                    logger.info(f"Progress: {self.progress['fetched']}/{self.progress['total_urls']} pages")
            
            return {
                'url': url,
                'title': title_text,
                'content': content_text,
                'metadata': metadata,
                'code_examples': code_examples,
                'fetch_time': datetime.now().isoformat()
            }
            
        except Exception as e:
            with self.progress_lock:
                self.progress['failed'] += 1
            self.record_result(url, stage, 'failed', error=e)
            logger.error(f"Error fetching {url}: {e}")
            return None
        finally:
            self.return_session(session)
    
    def _extract_python_stdlib_content(self, content_div) -> str:
        """Render qldoc body once, preserving code, lists and table relationships."""
        def render(node):
            name = getattr(node, 'name', None)
            if name is None:
                return str(node)
            if name in ('script', 'style', 'nav', 'aside', 'footer', 'header'):
                return ''
            if name == 'pre':
                code = node.get_text().strip('\n')
                fence = '`' * max(3, max((len(m) for m in re.findall(r'`+', code)), default=0) + 1)
                return f'\n\n{fence}ql\n{code}\n{fence}\n\n'
            if name == 'code':
                return f"`{node.get_text().strip()}`"
            if name == 'table':
                rows = []
                for row in node.find_all('tr'):
                    if row.find_parent('table') is not node:
                        continue
                    cells = []
                    for cell in row.find_all(['th', 'td'], recursive=False):
                        value = ''.join(render(child) for child in cell.children)
                        cells.append(' '.join(value.split()).replace('|', '\\|'))
                    if cells:
                        rows.append(cells)
                if not rows:
                    return ''
                width = max(map(len, rows))
                rows = [row + [''] * (width - len(row)) for row in rows]
                first_row = node.find('tr')
                if not first_row.find('th'):
                    # qldoc tables have no header; do not invent column semantics.
                    rows.insert(0, [''] * width)
                rows.insert(1, ['---'] * width)
                return '\n\n' + '\n'.join('| ' + ' | '.join(row) + ' |' for row in rows) + '\n\n'
            if name in ('ul', 'ol'):
                lines = []
                for i, item in enumerate(node.find_all('li', recursive=False), 1):
                    value = ''.join(render(child) for child in item.children).strip()
                    prefix = f'{i}. ' if name == 'ol' else '- '
                    lines.append(prefix + value.replace('\n', '\n  '))
                return '\n\n' + '\n'.join(lines) + '\n\n'
            text = ''.join(render(child) for child in node.children)
            if name in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
                return '\n\n' + '#' * int(name[1]) + ' ' + text.strip() + '\n\n'
            if name == 'br':
                return '\n'
            if name in ('p', 'div', 'section', 'dl', 'dt', 'dd'):
                return '\n\n' + text.strip() + '\n\n'
            return text

        return render(content_div).strip()

    def _extract_structured_content(self, content_div) -> str:
        """Extract structured content preserving formatting."""
        content_parts = []
        
        for element in content_div.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'pre', 'code', 'ul', 'ol', 'li', 'dl', 'dt', 'dd', 'table']):
            if element.name.startswith('h'):
                level = '#' * int(element.name[1])
                content_parts.append(f"\n{level} {element.get_text().strip()}\n")
            elif element.name == 'pre':
                code_text = element.get_text().strip()
                content_parts.append(f"\n```\n{code_text}\n```\n")
            elif element.name == 'code':
                content_parts.append(f"`{element.get_text().strip()}`")
            elif element.name in ['ul', 'ol']:
                list_items = element.find_all('li', recursive=False)
                for li in list_items:
                    content_parts.append(f"- {li.get_text().strip()}")
                content_parts.append("")
            elif element.name == 'p':
                text = element.get_text().strip()
                if text:
                    content_parts.append(f"{text}\n")
        
        return '\n'.join(content_parts)
    
    def _extract_page_metadata(self, soup, url: str) -> Dict[str, Any]:
        """Extract metadata from the page."""
        metadata = {
            'url': url,
            'source': 'codeql_docs',
            'type': 'documentation'
        }
        
        # Determine document type from URL
        if f'/codeql-standard-libraries/{self.language}/' in url:
            metadata['doc_type'] = f'{self.language}_stdlib'
            metadata['language'] = self.language
        elif '/ql-language-reference/' in url:
            metadata['doc_type'] = 'ql_reference'
        elif '/codeql-language-guides/' in url:
            metadata['doc_type'] = 'language_guide'
            metadata['language'] = self.language
        
        return metadata
    
    def _extract_code_examples(self, soup) -> List[Dict[str, str]]:
        """Extract code examples from the page."""
        examples = []
        code_blocks = soup.find_all(['pre', 'code'])
        
        for i, block in enumerate(code_blocks):
            code_text = block.get_text().strip()
            if len(code_text) < 20:
                continue
            
            language = self._detect_example_language(block, code_text)
            
            examples.append({
                'code': code_text,
                'language': language,
                'index': i
            })
        
        return examples
    
    def _detect_example_language(self, block, code_text: str) -> str:
        """Prefer HTML syntax labels; use conservative detection for unlabeled code."""
        aliases = {'ql': 'codeql', 'codeql': 'codeql', 'python': 'python',
                   'py': 'python', 'python3': 'python', 'pycon': 'pycon'}
        node = block
        while node is not None:
            for css_class in node.get('class', []):
                for prefix in ('language-', 'highlight-', 'lang-'):
                    if css_class.startswith(prefix):
                        label = css_class[len(prefix):].lower()
                        return aliases.get(label, label)
            if node.name in ('article', 'main', 'body'):
                break
            node = node.parent
        if re.search(r'(?m)^\s*(?:select\b|where\b|predicate\s+\w+\s*\(|'
                     r'import\s+semmle\.)', code_text):
            return 'codeql'
        if code_text.lstrip().startswith('>>>'):
            return 'pycon'
        try:
            ast.parse(code_text)
        except SyntaxError:
            return 'text'
        return 'python'

    def get_all_links(self, base_url: str, url_pattern: str = None) -> List[str]:
        """Get all documentation links from a base URL."""
        logger.info(f"Fetching links from: {base_url}")
        
        session = self.get_session()
        try:
            response = session.get(base_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            links = [base_url]  # Include the base page
            
            for link in soup.find_all('a', href=True):
                href = link['href']
                
                # Skip external links and fragments
                if href.startswith('http') and not href.startswith('https://codeql.github.com/'):
                    continue
                if href.startswith('#'):
                    continue
                
                # Convert relative URLs to absolute
                full_url = urljoin(base_url, href)
                
                # Apply URL pattern filter if provided
                if url_pattern and url_pattern not in full_url:
                    continue
                
                # Only include HTML pages
                if full_url.endswith('.html') or (not full_url.endswith('.html') and '/docs/' in full_url):
                    if full_url not in links:
                        links.append(full_url)
            
            self.record_result(base_url, 'discover', 'success', message=f'{len(links)} links')
            logger.info(f"Found {len(links)} links from {base_url}")
            return links
            
        except Exception as e:
            self.record_result(base_url, 'discover', 'failed', error=e)
            logger.error(f"Error fetching links from {base_url}: {e}")
            return [base_url]
        finally:
            self.return_session(session)
    
    def load_local_codeql_queries(self, local_path: str, security_only: bool = False) -> List[Dict[str, Any]]:
        logger.info(f"Loading local CodeQL queries from: {local_path}")
        
        if not os.path.exists(local_path):
            self.record_result(local_path, 'read_file', 'failed', error=FileNotFoundError(local_path))
            logger.error(f"Local path does not exist: {local_path}")
            return []
        
        query_files = []
        
        def walk_error(error):
            self.record_result(error.filename, 'read_file', 'failed', error=error)

        for root, dirs, files in os.walk(local_path, onerror=walk_error):
            if security_only and 'Security' not in Path(root).relative_to(local_path).parts:
                continue
            for file in files:
                if file.endswith(('.ql', '.qll')):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                        
                        if not content.strip():
                            raise ValueError('Source file is empty')
                        metadata = self._extract_query_metadata(content, file_path, local_path)
                        
                        query_files.append({
                            'file_path': file_path,
                            'relative_path': os.path.relpath(file_path, local_path),
                            'filename': file,
                            'content': content,
                            'metadata': metadata,
                            'file_type': 'query' if file.endswith('.ql') else 'library'
                        })
                        
                        self.record_result(file_path, 'read_file', 'success')
                    except Exception as e:
                        self.record_result(file_path, 'read_file', 'failed', error=e)
                        logger.error(f"Error reading {file_path}: {e}")
                        continue
        
        logger.info(f"Loaded {len(query_files)} CodeQL files from local filesystem")
        return query_files
    
    def _extract_query_metadata(self, content: str, file_path: str, base_path: str) -> Dict[str, Any]:
        """Extract metadata from CodeQL query/library files."""
        is_security = '/Security/' in file_path or '/security/' in file_path or '/CWE' in file_path

        metadata = {
            'source': 'local_codeql_cwe' if is_security else 'local_codeql',
            'type': 'query' if file_path.endswith('.ql') else 'library',
            'file_path': file_path,
            'relative_path': os.path.relpath(file_path, base_path)
        }

        # Extract @metadata comments
        metadata_patterns = {
            'name': r'@name\s+(.+)',
            'description': r'@description\s+(.+)',
            'kind': r'@kind\s+(.+)',
            'tags': r'@tags\s+(.+)',
            'cwe': r'@id\s+(CWE-\d+)',
            'precision': r'@precision\s+(.+)',
            'severity': r'@severity\s+(.+)',
        }

        for key, pattern in metadata_patterns.items():
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                metadata[key] = match.group(1).strip()

        # Extract CWE number from path or filename
        cwe_path_match = re.search(r'CWE-?(\d+)', file_path)
        if cwe_path_match:
            metadata['cwe_number'] = cwe_path_match.group(1)

        # Determine category from path
        if is_security:
            metadata['category'] = 'security'
        elif '/dataflow/' in file_path:
            metadata['category'] = 'dataflow'
        elif '/taint/' in file_path:
            metadata['category'] = 'taint'
        elif '/ast/' in file_path:
            metadata['category'] = 'ast'
        else:
            metadata['category'] = 'general'

        return metadata
    
    def save_raw_documents(self, documents: List[Dict[str, Any]], collection_name: str) -> None:
        """Archive full text and provenance independently of Chroma and embeddings."""
        output_dir = self.raw_documents_dir / collection_name
        output_dir.mkdir(parents=True, exist_ok=True)
        for doc in documents:
            record = {
                'schema_version': 1,
                'collection': collection_name,
                'id': doc['id'],
                'raw_text': doc.get('raw_text', doc['text']),
                'text': doc['text'],
                'metadata': doc['metadata'],
            }
            # Include provenance and content so changed sources retain old snapshots.
            payload = json.dumps(record, ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(payload.encode('utf-8')).hexdigest()
            target = output_dir / f'{digest}.json'
            doc['_raw_path'] = str(target)
            if target.exists():
                continue
            record['saved_at'] = datetime.now().isoformat()
            temporary_path = None
            try:
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                                 dir=output_dir, delete=False) as stream:
                    temporary_path = Path(stream.name)
                    json.dump(record, stream, ensure_ascii=False, indent=2)
                    stream.write('\n')
                os.replace(temporary_path, target)
            finally:
                if temporary_path is not None:
                    temporary_path.unlink(missing_ok=True)

    def store_documents(self, documents: List[Dict[str, Any]], 
                                collection: chromadb.Collection) -> None:
        if not documents:
            return
        # Persist before collection.upsert triggers embedding; abort if archiving fails.
        archived = []
        for doc in documents:
            source = doc['metadata'].get('url') or doc['metadata'].get('file_path') or doc['id']
            try:
                self.save_raw_documents([doc], collection.name)
            except Exception as e:
                self.record_result(source, 'archive', 'failed', error=e, document_id=doc['id'])
                continue
            self.record_result(source, 'archive', 'success', raw_path=doc['_raw_path'], document_id=doc['id'])
            archived.append(doc)
        documents = archived
        
        # Prepare data
        texts = [doc['text'] for doc in documents]
        metadatas = [doc['metadata'] for doc in documents]
        ids = [doc['id'] for doc in documents]
        
        # Store in chunks with locking
        chunk_size = 25
        for i in range(0, len(texts), chunk_size):
            chunk_texts = texts[i:i+chunk_size]
            chunk_metadatas = metadatas[i:i+chunk_size]
            chunk_ids = ids[i:i+chunk_size]
            
            with self.chroma_lock:
                try:
                    collection.upsert(
                        documents=chunk_texts,
                        metadatas=chunk_metadatas,
                        ids=chunk_ids
                    )
                    status, error = 'success', None
                    logger.info(f"Stored chunk: {len(chunk_texts)} documents")
                except Exception as e:
                    status, error = 'failed', e
                    logger.error(f"Error storing chunk: {e}")
                for doc in documents[i:i+chunk_size]:
                    source = doc['metadata'].get('url') or doc['metadata'].get('file_path') or doc['id']
                    self.record_result(source, 'chroma', status, error=error,
                                       raw_path=doc['_raw_path'], document_id=doc['id'])
    
    def process_url_batch(self, urls: List[str], collection_name: str, 
                         collections: Dict[str, chromadb.Collection]) -> None:
        collection = collections[collection_name]
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all fetch tasks
            future_to_url = {
                executor.submit(self.fetch_page_content, url): url 
                for url in urls
            }
            
            # Collect results
            documents = []
            for future in concurrent.futures.as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    doc_data = future.result()
                    if doc_data:
                        url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
                        doc_id = f"{collection_name}_{url_hash}"
                        main_doc = {
                            'raw_text': doc_data['content'],
                            'text': f"# {doc_data['title']}\n\nURL: {doc_data['url']}\n\n{doc_data['content']}",
                            'metadata': doc_data['metadata'],
                            'id': doc_id
                        }
                        documents.append(main_doc)
                        
                        for j, example in enumerate(doc_data['code_examples']):
                            if len(example['code']) > 30:
                                example_doc = {
                                    'raw_text': example['code'],
                                    'text': f"Code Example from {doc_data['title']}:\n\n```{example['language']}\n{example['code']}\n```",
                                    'metadata': {
                                        **doc_data['metadata'],
                                        'type': 'code_example',
                                        'example_language': example['language'],
                                        'parent_title': doc_data['title']
                                    },
                                    'id': f"{doc_id}_example_{j}"
                                }
                                documents.append(example_doc)
                
                except Exception as e:
                    self.record_result(url, 'prepare_document', 'failed', error=e)
                    logger.error(f"Error processing result for {url}: {e}")
        
        # Store all documents
        if documents:
            self.store_documents(documents, collection)
            logger.info(f"Completed batch: {len(documents)} documents processed; see report for storage results")
    
    def fetch_all_documentation(self) -> None:
        try:
            self.chroma_client = chromadb.PersistentClient(path=str(self.data_dir))
            self._fetch_all_documentation()
        except Exception as e:
            self.record_result('run', 'run', 'failed', error=e)
            raise
        except KeyboardInterrupt:
            self.record_result('run', 'run', 'failed', message='Interrupted by user')
            raise
        finally:
            self.write_report_summary()

    def _fetch_all_documentation(self) -> None:
        self.progress['start_time'] = datetime.now()
        logger.info("Starting CodeQL documentation fetch...")
        
        # Setup collections
        collections = self.setup_collections()
        
        # 1. Collect all URLs first
        all_url_batches = []
        
        if not self.security_only:
            # Target-language Standard Library
            logger.info("Collecting %s Standard Library URLs...", self.language)
            stdlib_links = self.get_all_links(
                self.doc_sources['python_stdlib']['base_url']
            )
            all_url_batches.append((stdlib_links, 'codeql_python_stdlib'))

            # QL Language Reference
            logger.info("Collecting QL Language Reference URLs...")
            ql_ref_links = self.get_all_links(
                self.doc_sources['ql_reference']['base_url'],
                url_pattern='/docs/ql-language-reference/'
            )
            all_url_batches.append((ql_ref_links, 'codeql_ql_reference'))

            # Language Guides
            guide_urls = self.doc_sources['language_guides']['urls']
            all_url_batches.append((guide_urls, 'codeql_language_guides'))
        
        # Calculate total URLs
        total_urls = sum(len(urls) for urls, _ in all_url_batches)
        self.progress['total_urls'] = total_urls
        logger.info(f"Total URLs to process: {total_urls}")
        
        for urls, collection_name in all_url_batches:
            logger.info(f"Processing {len(urls)} URLs for {collection_name}")
            
            # Split into smaller batches for better progress tracking
            batch_size = 100
            for i in range(0, len(urls), batch_size):
                batch_urls = urls[i:i+batch_size]
                logger.info(f"Processing batch {i//batch_size + 1} for {collection_name}")
                self.process_url_batch(batch_urls, collection_name, collections)
        
        # 3. Load local CodeQL queries
        logger.info("Loading local library CodeQL queries...")
        local_path = self.doc_sources['local_codeql_queries']['local_path']
        local_queries = [] if self.security_only else self.load_local_codeql_queries(local_path)

        logger.info("Loading local %s queries (including Security directories)...", self.language)
        query_path = self.doc_sources['local_codeql_pack_queries']['local_path']
        pack_queries = self.load_local_codeql_queries(query_path, security_only=self.security_only)
 
        all_local_queries = local_queries + pack_queries 

        if all_local_queries:
            documents = []
            for query_file in all_local_queries:
                main_text = f"# {query_file['filename']}\n\n"
                main_text += f"**Type**: {query_file['file_type']}\n"
                main_text += f"**Path**: {query_file['relative_path']}\n"
                main_text += f"**Category**: {query_file['metadata'].get('category', 'general')}\n\n"
                
                if 'cwe_number' in query_file['metadata']:
                    main_text += f"**CWE**: CWE-{query_file['metadata']['cwe_number']}\n"
                if 'name' in query_file['metadata']:
                    main_text += f"**Name**: {query_file['metadata']['name']}\n"
                if 'description' in query_file['metadata']:
                    main_text += f"**Description**: {query_file['metadata']['description']}\n"
                
                if query_file['metadata'].get('category') == 'security':
                    doc_id = f"cwe_query_{query_file['relative_path'].replace('/', '_').replace('.', '_')}"
                else:
                    doc_id = f"local_query_{query_file['relative_path'].replace('/', '_').replace('.', '_')}"

                main_text += f"\n```codeql\n{query_file['content']}\n```"

                documents.append({
                    'raw_text': query_file['content'],
                    'text': main_text,
                    'metadata': query_file['metadata'],
                    'id': doc_id
                })
            
            self.store_documents(documents, collections['codeql_local_queries'])
        
        self._print_final_statistics(collections)
    
    def _print_final_statistics(self, collections: Dict[str, chromadb.Collection]) -> None:
        end_time = datetime.now()
        duration = end_time - self.progress['start_time']
        
        logger.info("=" * 60)
        logger.info("DOCUMENTATION FETCH COMPLETE")
        logger.info("=" * 60)
        
        logger.info(f"Duration: {duration}")
        logger.info(f"Total pages processed: {self.progress['fetched']}")
        logger.info(f"Failed pages: {self.progress['failed']}")
        logger.info(f"Success rate: {self.progress['fetched']/max(1, self.progress['fetched']+self.progress['failed'])*100:.1f}%")
        
        logger.info("\nCollection Statistics:")
        total_docs = 0
        for name, collection in collections.items():
            count = collection.count()
            total_docs += count
            logger.info(f"  {name}: {count} documents")
        
        logger.info(f"\nTotal documents in ChromaDB: {total_docs}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="fetch of comprehensive CodeQL documentation")
    parser.add_argument("--data-dir", help="ChromaDB data directory", 
                       default=None)
    parser.add_argument("--language", choices=("python", "java"), default="python")
    parser.add_argument("--security-only", action="store_true",
                       help="Only supplement query-pack Security directories; skip web and library scan")
    parser.add_argument("--workers", type=int, default=8,
                       help="Number of parallel workers")
    parser.add_argument("--local-codeql-library-path", help="Path to local CodeQL queries and libraries", 
                       default=None)
    parser.add_argument("--local-codeql-query-pack-path", help="Path to local queries (Security directories included)",
                       default=None)
    
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    if args.data_dir is None:
        args.data_dir = str(root / 'knowledge_base' / 'chroma_db_java') if args.language == 'java' else CHROMA_DB_PATH
    if args.language == 'java':
        packs = root / 'codeql_runtime' / 'codeql' / 'qlpacks' / 'codeql'
        args.local_codeql_library_path = args.local_codeql_library_path or str(packs / 'java-all' / '9.3.2' / 'semmle')
        args.local_codeql_query_pack_path = args.local_codeql_query_pack_path or str(packs / 'java-queries' / '1.11.12')
        if Path(args.data_dir).resolve() == (root / 'knowledge_base' / 'chroma_db').resolve():
            parser.error('Java data directory must differ from the existing Python Chroma directory')
    else:
        args.local_codeql_library_path = args.local_codeql_library_path or LIBRARY_QLPACK_PATH
        args.local_codeql_query_pack_path = args.local_codeql_query_pack_path or QUERY_QLPACK_PATH
    
    try:
        fetcher = CodeQLDocsFetcher(
            data_dir=args.data_dir,
            max_workers=args.workers,
            language=args.language,
            security_only=args.security_only
        )
        
        fetcher.doc_sources['local_codeql_queries']['local_path'] = args.local_codeql_library_path
        fetcher.doc_sources['local_codeql_pack_queries']['local_path'] = args.local_codeql_query_pack_path 
        fetcher.fetch_all_documentation()
        
        if any(counts.get('failed', 0) for counts in fetcher.report_counts.values()):
            print(f"\n Completed with failures. See {fetcher.report_dir}")
            return 1
        print(f"\n Completed. Check report for items needing review: {fetcher.report_dir}")
        print(f" ChromaDB location: {args.data_dir}")
        
    except KeyboardInterrupt:
        print("\n fetch interrupted")
        return 130
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
