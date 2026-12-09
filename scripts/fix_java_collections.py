"""One-time Java collection migration via the running Chroma service."""
import json
from pathlib import Path
import chromadb
from build_knowledge_catalog import export_entries, catalog_documents, store_catalog

def main():
 c=chromadb.HttpClient(host='127.0.0.1',port=8000,headers={'Authorization':'Bearer test'})
 def rename(old,new):
  names={x.name for x in c.list_collections()}
  if old in names and new in names: raise RuntimeError(f'Both exist: {old}, {new}')
  if old in names: c.get_collection(old).modify(name=new)
  return c.get_collection(new)
 # Validate language evidence before changing names.
 for name in ['codeql_language_guides','codeql_python_stdlib']:
  if name not in {x.name for x in c.list_collections()}: continue
  col=c.get_collection(name)
  for off in range(0,col.count(),500):
   page=col.get(limit=500,offset=off,include=['metadatas','documents'])
   for m,d in zip(page['metadatas'],page['documents']):
    generic=m.get('url') in ['https://codeql.github.com/docs/','https://codeql.github.com/codeql-standard-libraries/search.html']
    if m.get('language')!='java' and '/java/' not in str(m)+d and not generic:
     raise RuntimeError(f'Unverified Java record: {name}: {m}')
 rename('codeql_language_guides','codeql_java_guides')
 rename('codeql_python_stdlib','codeql_java_stdlib')
 queries=rename('codeql_local_queries','codeql_java_queries')
 libraries=c.get_or_create_collection('codeql_java_libraries')
 page=queries.get(where={'type':'library'},include=['documents','metadatas','embeddings'])
 for off in range(0,len(page['ids']),100):
  end=off+100
  libraries.upsert(ids=page['ids'][off:end],documents=page['documents'][off:end],
    metadatas=page['metadatas'][off:end],embeddings=page['embeddings'][off:end])
 if page['ids']:
  saved=libraries.get(ids=page['ids'],include=['documents','metadatas'])
  expected=dict(zip(page['ids'],zip(page['documents'],page['metadatas'])))
  assert len(saved['ids'])==len(expected)
  for i,d,m in zip(saved['ids'],saved['documents'],saved['metadatas']): assert (d,m)==expected[i]
  queries.delete(ids=page['ids'])
 entries=export_entries(queries,'ql')+export_entries(c.get_collection('codeql_java_metaops'),'metaop')
 assert len(entries)==1137
 for name in ['codeql_java_ql_catalog','codeql_ql_metaop_catalog']:
  store_catalog(c.get_collection(name),catalog_documents(entries,name))
 dest=Path('/app/knowledge_base/catalog_java/ql_metaop_catalog.json')
 dest.write_text(json.dumps({'schema_version':1,'entries':entries},ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({x.name:x.count() for x in c.list_collections()},indent=2))

if __name__=='__main__': main()
