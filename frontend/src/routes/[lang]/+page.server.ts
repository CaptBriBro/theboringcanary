import { error } from '@sveltejs/kit';
import { messages, type Lang } from '$lib/i18n';
import { siteOrigin } from '$lib/server/public-site';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, url, setHeaders }) => {
  if (!Object.hasOwn(messages, params.lang)) error(404, 'Language not found');
  const lang = params.lang as Lang;
  setHeaders({ 'cache-control': 'no-store' });
  const rawTo = (url.searchParams.get('to') || '').trim();
  const prefillTo = /^0x[0-9a-fA-F]{40}$/.test(rawTo) ? rawTo : '';
  return { lang, copy: messages[lang], origin: siteOrigin(), prefillTo };
};
