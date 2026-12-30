from ..db import Session
from .service import GrowthService

def main():
    with Session() as s:
        service=GrowthService(s)
        print(service.snapshot()); print(service.cleanup())
if __name__=='__main__': main()
