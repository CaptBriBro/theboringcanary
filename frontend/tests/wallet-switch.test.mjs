import test from 'node:test';
import assert from 'node:assert/strict';
import { WalletSwitchController } from '../src/lib/wallet-switch.ts';

const ACC_A = '0x1111111111111111111111111111111111111111';
const ACC_B = '0x2222222222222222222222222222222222222222';
const ACC_C = '0x3333333333333333333333333333333333333333';

function setup() {
  const state = { invalidations: 0, disconnected: 0 };
  const ctrl = new WalletSwitchController({
    onInvalidate: () => {
      state.invalidations++;
    },
    onDisconnectSession: () => {
      state.disconnected++;
    }
  });
  return { ctrl, state };
}

test('initial hydration without active session does not show spurious prompt', () => {
  const { ctrl, state } = setup();
  ctrl.hydrate([ACC_A]);
  assert.equal(ctrl.getPrompt(), null);
  assert.equal(state.invalidations, 0);
});

test('authenticated user switching MetaMask account prompts confirmation and clears if switched back', () => {
  const { ctrl, state } = setup();
  ctrl.syncSession(ACC_A);
  ctrl.handleAccountsChanged([ACC_B]);
  assert.equal(state.invalidations, 1);
  assert.deepEqual(ctrl.getPrompt(), {
    kind: 'switch-account',
    previousWallet: ACC_A,
    detectedWallet: ACC_B,
    providerId: 'default',
    providerName: 'MetaMask'
  });

  // Switching back to the authenticated account in MetaMask auto-clears the mismatch banner.
  ctrl.handleAccountsChanged([ACC_A]);
  assert.equal(ctrl.getPrompt(), null);
});

test('switching MetaMask to an unconnected account emits unconnected-account prompt', () => {
  const { ctrl, state } = setup();
  ctrl.syncSession(ACC_A);
  ctrl.handleAccountsChanged([]);
  assert.equal(state.invalidations, 1);
  assert.equal(ctrl.getPrompt()?.kind, 'unconnected-account');
  assert.equal(ctrl.getPrompt()?.previousWallet, ACC_A);
  assert.equal(ctrl.getPrompt()?.detectedWallet, null);
});

test('unauthenticated account change in MetaMask asks whether to connect and sign in', () => {
  const { ctrl } = setup();
  ctrl.hydrate([ACC_A]);
  ctrl.handleAccountsChanged([ACC_B]);
  assert.equal(ctrl.getPrompt()?.kind, 'connect-detected');
  assert.equal(ctrl.getPrompt()?.previousWallet, ACC_A);
  assert.equal(ctrl.getPrompt()?.detectedWallet, ACC_B);

  // Then switching in MetaMask to an account not connected to the dApp:
  ctrl.handleAccountsChanged([]);
  assert.equal(ctrl.getPrompt()?.kind, 'unconnected-account');
  assert.equal(ctrl.getPrompt()?.previousWallet, ACC_B);
  assert.equal(ctrl.getPrompt()?.detectedWallet, null);
});

test('permission request suppresses self-triggered prompt while mid-sign change invalidates', () => {
  const { ctrl, state } = setup();
  ctrl.beginPermissionRequest();
  ctrl.handleAccountsChanged([ACC_A]);
  assert.equal(ctrl.getPrompt(), null);

  ctrl.beginSigning(ACC_A);
  ctrl.handleAccountsChanged([ACC_B]);
  assert.equal(state.invalidations, 1);
  assert.equal(ctrl.getPrompt()?.kind, 'connect-detected');
  assert.equal(ctrl.getPrompt()?.detectedWallet, ACC_B);
  ctrl.endLoginAttempt();
});

test('switching to another EIP-6963 wallet provider emits provider-changed prompt', () => {
  const { ctrl } = setup();
  ctrl.syncSession(ACC_A, { id: 'metamask', name: 'MetaMask' });
  ctrl.handleAccountsChanged([ACC_B], { id: 'rabby', name: 'Rabby Wallet' });
  assert.equal(ctrl.getPrompt()?.kind, 'provider-changed');
  assert.equal(ctrl.getPrompt()?.providerName, 'Rabby Wallet');
  assert.equal(ctrl.getPrompt()?.detectedWallet, ACC_B);
});

test('dismiss suppresses repeated identical focus checks until account changes again', () => {
  const { ctrl } = setup();
  ctrl.syncSession(ACC_A);
  ctrl.handleAccountsChanged([ACC_B]);
  assert.ok(ctrl.getPrompt());
  ctrl.dismiss();
  assert.equal(ctrl.getPrompt(), null);

  // Repeated focus check with same account B stays dismissed:
  ctrl.handleAccountsChanged([ACC_B]);
  assert.equal(ctrl.getPrompt(), null);

  // Switching to account C triggers a fresh prompt:
  ctrl.handleAccountsChanged([ACC_C]);
  assert.equal(ctrl.getPrompt()?.detectedWallet, ACC_C);
});

test('provider disconnect clears session immediately', () => {
  const { ctrl, state } = setup();
  ctrl.syncSession(ACC_A);
  ctrl.handleDisconnect();
  assert.equal(state.invalidations, 1);
  assert.equal(state.disconnected, 1);
  assert.equal(ctrl.getPrompt(), null);
});
