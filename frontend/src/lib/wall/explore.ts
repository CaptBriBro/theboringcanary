export interface Rect { x:number;y:number;w:number;h:number }
export interface PublicArt extends Rect {id:string;title:string;owner?:string}
export interface WallTile extends Rect {id:string;status:string;artworks:PublicArt[]}
export interface Suggestion extends Rect {amount:number}
export function findArt(tiles:WallTile[], query:string):PublicArt[] {
 const q=query.trim().toLowerCase(); if(!q)return [];
 return tiles.filter(t=>t.status==='paid').flatMap(t=>t.artworks).filter(a=>[a.title,a.owner??''].some(v=>v.toLowerCase().includes(q))).slice(0,30);
}
export function budgetUnits(value:string):number|null {
 const m=/^(\d{1,7})(?:\.(\d{1,6}))?$/.exec(value.trim());if(!m)return null;
 const units=Number(m[1])*1_000_000+Number((m[2]??'').padEnd(6,'0'));
 return units>0&&units<=1_000_000_000_000?units:null;
}
export function canvasPoint(px:number,py:number,width:number,height:number,w:number,h:number):{x:number;y:number}|null{
 if(![px,py,width,height,w,h].every(Number.isFinite)||width<=0||height<=0||w<10||h<10||w>1000||h>1000||w%10||h%10)return null;
 return {x:Math.max(0,Math.min(1000-w,Math.floor(px/width*100)*10)),y:Math.max(0,Math.min(1000-h,Math.floor(py/height*100)*10))};
}
