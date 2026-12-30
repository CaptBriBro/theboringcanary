export const serviceGroups = [
 {index:'01',title:'Communicate privately.',description:'One wallet, one inbox.',items:[
  {href:'/inbox',label:'Personal inbox',description:'Private wallet-to-wallet messaging.'},
  {href:'/activity',label:'My activity',description:'Wallet-specific status and activity.'},
  {href:'/business',label:'Canary Business',description:'Manage authorized team workflows.'}]},
 {index:'02',title:'Connect your website.',description:'Bring Canary to your community.',items:[
  {href:'/developers',label:'Developer center',description:'Links, launchers and integration guides.'},
  {href:'/developers/connect',label:'Manage integrations',description:'Register and manage your sites.'},
  {href:'/developers/embedded',label:'Embedded panel',description:'Customize a public panel. Private chat opens separately.'},
  {href:'/plans',label:'Plans',description:'Explore prepaid service plans.'}]},
 {index:'03',title:'Get started safely.',description:'Understand before you sign.',items:[
  {href:'/start',label:'Start here',description:'A guide for first-time visitors.'},
  {href:'/help',label:'Help & safety',description:'Wallet, payment and messaging guidance.'},
  {href:'/security',label:'Wallet security',description:'Revoke wallet sessions and review key safety.'},
  {href:'/content-policy',label:'Content policy',description:'Public artwork and moderation rules.'}]},
 {index:'04',title:'Create publicly.',description:'A little piece of the web.',items:[
  {href:'/wall',label:'Canary Wall',description:'Explore and select pixels.'},
  {href:'/studio',label:'Canary Studio',description:'Create artwork and manage your credits.'},
  {href:'/community',label:'Community',description:'Discover published creators.'},
  {href:'/history',label:'History',description:'Explore public artwork history.'}]}
] as const;
export const primaryLinks=[['/inbox','Inbox'],['/business','Business'],['/services','All services'],['/wall','Wall']] as const;
