"""Run from a trusted host: python -m app.storage.maintenance cleanup|migrate|audit."""
import argparse
import json
from ..db import Session
from .service import MediaService

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['cleanup','migrate','audit'])
    parser.add_argument('--limit',type=int,default=20)
    args=parser.parse_args()
    if not 1<=args.limit<=100: parser.error('limit must be 1..100')
    with Session() as s:
        service=MediaService(s)
        print(json.dumps(service.audit() if args.action=='audit' else getattr(service,args.action)(limit=args.limit)))
if __name__=='__main__': main()
