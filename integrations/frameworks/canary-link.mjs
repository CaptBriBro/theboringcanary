/** Public launcher. No wallet access, tokens, fetch, storage or postMessage. */
export function canaryHref({recipient, integration} = {}) {
  const url = new URL('https://theboringcanary.com/messenger');
  if (recipient !== undefined && integration !== undefined) throw new TypeError('Choose recipient OR integration');
  if (recipient !== undefined) {
    if (typeof recipient !== 'string' || !/^0x[0-9a-fA-F]{40}$/.test(recipient) || /^0x0{40}$/i.test(recipient)) throw new TypeError('Invalid recipient');
    url.searchParams.set('to', recipient.toLowerCase());
  }
  if (integration !== undefined) {
    if (typeof integration !== 'string' || !/^[a-f0-9]{32}$/.test(integration)) throw new TypeError('Invalid integration');
    url.searchParams.set('integration', integration);
  }
  return url.href;
}
