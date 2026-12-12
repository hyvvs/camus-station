// The only native Server Action currently reachable from Classroom UI.
// Keep its implementation and permissions in the original native server.
import {createFromFetch} from 'react-server-dom-webpack/client';
import {gatewayPost} from '../lib/gateway.mjs';
export async function deleteWorkspaceSession(id: string): Promise<{deleted:boolean}> {
 const response=await gatewayPost('/engines/classroom/actions/delete-workspace',{id},true);
 const result=await createFromFetch(Promise.resolve(response),{callServer:()=>{throw new Error('Unexpected nested Classroom action');}});
 const value=await result.a;
 if(!value||typeof value!=='object'||!('deleted' in value)||typeof value.deleted!=='boolean')throw new Error('Classroom returned an unexpected action result. Refresh before retrying.');
 return {deleted:value.deleted};
}
