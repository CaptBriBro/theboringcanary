import {siteOrigin} from '$lib/server/public-site';
import type {PageServerLoad} from './$types';
export const load:PageServerLoad=()=>({origin:siteOrigin()});
