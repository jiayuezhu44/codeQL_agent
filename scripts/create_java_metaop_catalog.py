"""Create the Java task's catalog from existing MetaOps; preserve other collections."""
import json
import os
from pathlib import Path
import chromadb
from build_knowledge_catalog import export_entries, catalog_documents

def main():
    client = chromadb.PersistentClient(path=os.environ['CHROMA_DB_PATH'])
    source = client.get_collection('codeql_java_metaops')
    entries = export_entries(source, 'metaop')
    if len(entries) != 547 or any(e.get('language') != 'java' for e in entries):
        raise RuntimeError('Expected 547 Java MetaOps; refusing unexpected source')
    name = 'codeql_java_ql_catalog'
    documents = catalog_documents(entries, name)
    target = client.get_or_create_collection(name)
    for start in range(0, len(documents), 50):
        batch = documents[start:start+50]
        target.upsert(ids=[d['id'] for d in batch], documents=[d['text'] for d in batch],
                      metadatas=[d['metadata'] for d in batch])
        print(f'Catalog written: {start+len(batch)}/{len(documents)}', flush=True)
    saved = target.get(ids=[d['id'] for d in documents], include=['documents','metadatas'])
    expected = {d['id']: d for d in documents}
    assert len(saved['ids']) == 547
    for ident, text, metadata in zip(saved['ids'], saved['documents'], saved['metadatas']):
        assert text == expected[ident]['text'] and metadata == expected[ident]['metadata']
    referenced = source.get(ids=[e['document_id'] for e in entries], include=['documents'])
    assert len(referenced['ids']) == 547 and all(referenced['documents'])
    hits = target.query(query_texts=['Check whether a Java method is public'], n_results=3,
                        where={'kind':'metaop'}, include=['metadatas','documents'])
    assert hits['ids'][0]
    for metadata in hits['metadatas'][0]:
        body = client.get_collection(metadata['collection_name']).get(ids=[metadata['document_id']], include=['documents'])
        assert body['documents'] and body['documents'][0]
    report = dict(collection=name, total_count=target.count(), java_metaops_verified=547,
                  source_references_verified=547,
                  query_hits=[m['catalog_id'] for m in hits['metadatas'][0]])
    out = Path('/app/output/java20-metaop-audit-20261130')
    out.mkdir(parents=True, exist_ok=True)
    (out/'catalog_creation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2), flush=True)

if __name__ == '__main__':
    main()
