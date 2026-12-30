import { api } from './api';
import { wallet } from './wallet';
import { formatUnits } from 'ethers';

export interface CheckoutOrder {
  id: string; owner: string; x: number; y: number; w: number; h: number;
  status: string; amount: number; expires: number; tx_hash: string | null; submitted_hash?:string|null; watch_status?:string|null; refund_hash?:string|null;
  chain_id: number | null; token: string | null; treasury: string | null;
  quoted_amount: number | null; confirmations: number | null; require_finalized: boolean | null;
}
export interface Settlement { ok: boolean; status: string; outcome: string }
export const usdc = (atomic: number) => formatUnits(BigInt(atomic), 6);
export class CheckoutClient {
  key(order: CheckoutOrder) { return `canary:payment:${order.owner}:${order.id}`; }
  recoverHash(order: CheckoutOrder) { try { return order.tx_hash || order.submitted_hash || localStorage.getItem(this.key(order)) || ''; } catch { return order.tx_hash || order.submitted_hash || ''; } }
  rememberHash(order: CheckoutOrder, hash: string) { try { localStorage.setItem(this.key(order), hash); } catch { /* user can paste hash manually */ } }
  async pay(order: CheckoutOrder) {
    if (order.status !== 'reserved' || order.expires <= Math.floor(Date.now()/1000) || !order.token || !order.treasury || !order.chain_id) throw Error('Checkout is no longer available. Do not send funds.');
    if (this.recoverHash(order)) throw Error('A transaction is already recorded on this device. Verify it first.');
    const hash = await wallet.pay(order);
    this.rememberHash(order, hash);
    return hash;
  }
  watch(order: CheckoutOrder, hash: string) { return api.request(`/wall/orders/${order.id}/watch`, 'POST', {tx_hash:hash.trim()}); }
  verify(order: CheckoutOrder, hash: string) { return api.request<Settlement>(`/wall/orders/${order.id}/confirm`, 'POST', {tx_hash:hash.trim()}); }
}
export const checkout = new CheckoutClient();
