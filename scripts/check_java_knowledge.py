"""Fail before model calls if Java retrieval or catalog references are broken."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

def check_java_knowledge(include_metaops=True):
 from config import get_chroma_client
 c=get_chroma_client()
 names=['codeql_java_guides','codeql_java_stdlib','codeql_java_queries',
        'codeql_java_libraries','codeql_java_ql_catalog','codeql_ql_reference']
 if include_metaops: names.append('codeql_java_metaops')
 counts={}
 for name in names:
  col=c.get_collection(name)
  counts[name]=col.count()
  if not counts[name]: raise RuntimeError(f'Empty knowledge collection: {name}')
  hit=col.query(query_texts=['Java public method declaration'],n_results=1,include=['documents'])
  if not hit['documents'][0] or not hit['documents'][0][0]: raise RuntimeError(f'Query failed: {name}')
 cat=c.get_collection('codeql_java_ql_catalog')
 kinds=set()
 refs={}
 for off in range(0,cat.count(),200):
  page=cat.get(where={'type':'catalog_entry'},offset=off,limit=200,include=['metadatas'])
  for m in page['metadatas']:
   kinds.add(m['kind'])
   if m['kind']=='metaop' and not include_metaops: continue
   refs.setdefault(m['collection_name'],set()).add(m['document_id'])
 if 'ql' not in kinds or (include_metaops and 'metaop' not in kinds): raise RuntimeError('Incomplete catalog kinds')
 for name,ids in refs.items():
  col=c.get_collection(name)
  ids=list(ids)
  for off in range(0,len(ids),200):
   batch=ids[off:off+200]; got=col.get(ids=batch,include=['documents'])
   if set(got['ids'])!=set(batch) or not all(got['documents']): raise RuntimeError(f'Broken catalog reference: {name}')
 print('Java knowledge preflight OK: '+json.dumps(counts),flush=True)
 return counts

if __name__=='__main__': check_java_knowledge('--no-metaop' not in sys.argv)
