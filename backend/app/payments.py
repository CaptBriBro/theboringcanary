"""EVM adapter and independently testable receipt verification. No custody."""
from dataclasses import dataclass
import re
from fastapi import HTTPException
from .config import settings

TRANSFER_TOPIC = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'

def hex_value(value):
    if isinstance(value, str):
        return value.lower()
    return '0x' + bytes(value).hex()

def address_topic(address):
    return '0x' + '0'*24 + address.lower()[2:]

def valid_address(value):
    return bool(re.fullmatch(r'0x[0-9a-fA-F]{40}', value or '')) and int(value,16)!=0

@dataclass(frozen=True)
class Terms:
    owner: str
    chain_id: int
    token: str
    treasury: str
    amount: int
    start_block: int
    expires: int
    confirmations: int
    require_finalized: bool

@dataclass(frozen=True)
class VerifiedPayment:
    tx_hash: str
    block_number: int
    block_hash: str
    block_time: int

class ReceiptValidator:
    @staticmethod
    def verify(terms, tx_hash, tx, receipt, block, head, finalized):
        def reject(message):
            raise HTTPException(409, message)
        n = receipt['blockNumber']
        if receipt['status'] != 1:
            reject('Transaction reverted')
        if n <= terms.start_block:
            reject('Transaction predates checkout')
        if hex_value(receipt['transactionHash']) != tx_hash or hex_value(tx['hash']) != tx_hash:
            reject('Transaction identity mismatch')
        if block['number'] != n or hex_value(receipt['blockHash']) != hex_value(block['hash']) or hex_value(tx['blockHash']) != hex_value(block['hash']):
            reject('Transaction is not in the canonical block')
        if head-n+1 < terms.confirmations or (terms.require_finalized and (finalized is None or n>finalized)):
            reject('Payment awaiting confirmations or finality; retry later')
        if (tx.get('from') or '').lower()!=terms.owner or (tx.get('to') or '').lower()!=terms.token:
            reject('Wrong sending wallet or token contract')
        # MVP supports only a direct ERC-20 transfer, not routers or batch payments.
        expected = '0xa9059cbb' + '0'*24 + terms.treasury[2:] + format(terms.amount,'064x')
        if hex_value(tx['input']) != expected:
            reject('Transfer calldata does not match the reserved amount and recipient')
        matches = 0
        for log in receipt['logs']:
            topics = [hex_value(t) for t in log['topics']]
            if log['address'].lower()==terms.token and topics==[TRANSFER_TOPIC,address_topic(terms.owner),address_topic(terms.treasury)] and hex_value(log['data'])=='0x'+format(terms.amount,'064x') and not log.get('removed',False):
                matches += 1
        if matches!=1:
            reject('Expected exactly one matching USDC transfer')
        return VerifiedPayment(tx_hash,n,hex_value(block['hash']),int(block['timestamp']))

class PaymentVerifier:
    def __init__(self, chain_id=None):
        if not settings.payments_enabled or not settings.rpc_url:
            raise HTTPException(503,'Crypto checkout disabled')
        from web3 import Web3
        self.w = Web3(Web3.HTTPProvider(settings.rpc_url,request_kwargs={'timeout':10}))
        try:
            if self.w.eth.chain_id != (chain_id if chain_id is not None else settings.evm_chain_id):
                raise HTTPException(503,'RPC chain mismatch')
        except HTTPException: raise
        except Exception as exc: raise HTTPException(503,'Blockchain RPC unavailable') from exc
    def block(self):
        try: return self.w.eth.block_number
        except Exception as exc: raise HTTPException(503,'Blockchain RPC unavailable') from exc
    def verify(self, terms, tx_hash):
        from web3.exceptions import TransactionNotFound
        try:
            receipt=self.w.eth.get_transaction_receipt(tx_hash)
            tx=self.w.eth.get_transaction(tx_hash)
            block=self.w.eth.get_block(receipt['blockNumber'])
            head=self.w.eth.block_number
            finalized=self.w.eth.get_block('finalized')['number'] if terms.require_finalized else None
            return ReceiptValidator.verify(terms,tx_hash,tx,receipt,block,head,finalized)
        except TransactionNotFound as exc:
            raise HTTPException(409,'Transaction not mined yet; retry later') from exc
        except HTTPException: raise
        except Exception as exc: raise HTTPException(503,'Blockchain verification unavailable; retry later') from exc
