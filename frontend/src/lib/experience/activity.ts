export interface ActivitySummary {
 as_of:number; inbox:number; pending_incoming:number; ready_outgoing:number; active_reservations:number; paid_orders:number; payment_review:number; payment_pending:number; ai_active:number; ai_uncertain:number; artwork_review:number; credits:number;
}
export function activityGroups(data:ActivitySummary){
 return [
  {title:'Wallet inbox',href:'/inbox',rows:[{label:'Messages in inbox (not unread count)',value:data.inbox},{label:'Pending incoming',value:data.pending_incoming},{label:'Deferred messages with recipient key',value:data.ready_outgoing}]},
  {title:'Payments & spaces',href:'/wall',rows:[{label:'Active wall reservations',value:data.active_reservations},{label:'Paid spaces',value:data.paid_orders},{label:'Payments being watched',value:data.payment_pending},{label:'Unrefunded payments in review',value:data.payment_review}]},
  {title:'Artwork studio',href:'/studio',rows:[{label:'Available AI credits',value:data.credits},{label:'Active AI jobs',value:data.ai_active},{label:'AI jobs with uncertain outcome',value:data.ai_uncertain},{label:'Artworks awaiting review',value:data.artwork_review}]}
 ];
}
