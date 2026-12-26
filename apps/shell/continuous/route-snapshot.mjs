// Match only the reviewed physical route shape. Next's parallel slots may
// retain another engine's parameter names; they cannot select this page's ID.
export function routeSnapshot(route,pathname,search='') {
 const pattern=route.split('/').slice(1),segments=pathname.replace(/\/$/,'').split('/').slice(1),params={};
 if(pattern.length!==segments.length)return null;
 try{for(let i=0;i<pattern.length;i++){
  const match=pattern[i].match(/^\[([A-Za-z][A-Za-z0-9_]*)\]$/);
  if(match)params[match[1]]=decodeURIComponent(segments[i]);
  else if(pattern[i]!==segments[i])return null;
 }}catch{return null;}
 // Keep the native navigation, save bar and return tracker on their own key.
 if(route==='/settings/[section]' && pathname.replace(/\/$/,'')==='/settings/provider-profiles')
  return {pathname:'/settings/connections',search,params:{section:'connections'}};
 return {pathname,search,params};
}
