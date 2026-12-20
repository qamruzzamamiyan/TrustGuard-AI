"""Local operator CLI: approve exact bytes after checking origin, completeness and context.
Run with: PYTHONPATH=backend:. python -m scripts.approve_bundle --help
Not an authentication service: use only synthetic records in this local demo.
"""
import argparse
import json
import os
import re
from pathlib import Path

from app.services import approved_documents as trusted
from app.services.document_service import ProcessedDocument
from app.utils.document_extraction import extract_text
from app.utils.file_validation import validate_file, safe_display_name

def make_document(path, category):
    path = Path(path)
    data = path.read_bytes()
    checked = validate_file(path.name, None, data, 10 * 1024 * 1024)
    extracted = extract_text(checked.file_type, data)
    return ProcessedDocument(category, category, safe_display_name(path.name), checked.file_type,
                             checked.mime_type, len(data), extracted.status, extracted.text, data)

def make_bundle(bundle_id, transaction_id, customer_id, docs):
    trusted.build_validator(docs, transaction_id, customer_id)
    return {"id":bundle_id,"transactionId":transaction_id,"customerId":customer_id,
            "documents":[{"category":d.category,"fileType":d.file_type,"filename":d.original_filename,
                          "sha256":trusted.digest(d.data)} for d in docs]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--id",required=True)
    p.add_argument("--transaction-id",required=True)
    p.add_argument("--customer-id",required=True,help="Operator-verified demo identity, not customer's claim")
    p.add_argument("--policy",nargs="+",required=True)
    p.add_argument("--transaction",nargs="+",required=True)
    p.add_argument("--exception",nargs="*",default=[])
    p.add_argument("--confirm-reviewed",action="store_true",help="Confirm reviewed origin, completeness and identity")
    args=p.parse_args()
    if not args.confirm_reviewed:
        p.error("Review source origin, complete set and identity first; then explicitly confirm.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,80}",args.id):
        p.error("Invalid bundle ID")
    docs=[make_document(path,category) for category in trusted.SCHEMAS for path in getattr(args,category)]
    bundle=make_bundle(args.id,args.transaction_id,args.customer_id,docs)
    existing=trusted.read_manifest(trusted.OPERATOR_MANIFEST)
    for b in existing+trusted.read_manifest(trusted.DEMO_MANIFEST):
        if b["id"]==args.id or trusted.bundle_signature(b)==trusted.bundle_signature(bundle):
            p.error("Bundle ID or exact file set already approved.")
    target=trusted.OPERATOR_MANIFEST
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=target.with_suffix(".tmp")
    temp.write_text(json.dumps({"bundles":existing+[bundle]},indent=2),encoding="utf-8")
    os.chmod(temp,0o600)
    os.replace(temp,target)
    print("Approved bundle",args.id,"with",len(docs),"documents. Simulation only.")

if __name__=="__main__":
    main()
