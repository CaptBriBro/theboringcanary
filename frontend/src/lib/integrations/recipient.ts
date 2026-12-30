export function recipientFrom(value:string|null):{recipient:string;invalid:boolean}{
  if(value===null)return {recipient:'',invalid:false};
  if(!/^0x[0-9a-fA-F]{40}$/.test(value)||/^0x0{40}$/i.test(value))return {recipient:'',invalid:true};
  return {recipient:value.toLowerCase(),invalid:false};
}
