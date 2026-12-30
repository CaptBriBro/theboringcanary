import adapter from '@sveltejs/adapter-node';
const production=process.env.NODE_ENV==='production' || process.env.VITE_API_URL==='/api';
export default {kit:{adapter:adapter(),...(production?{csp:{mode:'auto',directives:{
  'default-src':['self'], 'script-src':['self'], 'style-src':['self','unsafe-inline'],
  'img-src':['self','data:','blob:'], 'connect-src':['self'], 'font-src':['self'],
  'object-src':['none'], 'base-uri':['none'], 'frame-ancestors':['none'], 'form-action':['self']
}}}:{})}};
