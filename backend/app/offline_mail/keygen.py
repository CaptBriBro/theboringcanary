"""Generate an authority key locally, never in a shared project or source archive."""
import argparse
import base64
import os
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from .protocol import public_der,sha

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('path');a=p.parse_args()
    key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    fd=os.open(a.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    der=public_der(key.public_key());print('Key ID:',sha(der));print('Public SPKI:',base64.b64encode(der).decode())
if __name__=='__main__':main()
