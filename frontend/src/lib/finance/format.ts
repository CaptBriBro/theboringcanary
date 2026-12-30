/** Display atomic values without converting to floating point. */
export function micros(value:string|null):string {
  if(value===null)return 'Unavailable';
  if(!/^-?\d+$/.test(value))throw Error('Invalid atomic amount');
  const n=BigInt(value);const a=n<0n?-n:n;
  return `${n<0n?'-':''}${a/1000000n}.${(a%1000000n).toString().padStart(6,'0')}`;
}
export function reportQuery(start:string,end:string):string {
  return new URLSearchParams({start,end}).toString();
}

/** Hypothetical USD per configured USDC token, up to 6 decimals. No live FX lookup. */
export function partialContribution(received:string, estimatedCost:string, rate:string):string|null {
  if(!/^\d{1,4}(\.\d{1,6})?$/.test(rate))return null;
  const [whole,fraction='']=rate.split('.');const rateMicros=BigInt(whole)*1000000n+BigInt(fraction.padEnd(6,'0'));
  if(rateMicros===0n)return null;
  return ((BigInt(received)*rateMicros+500000n)/1000000n-BigInt(estimatedCost)).toString();
}
