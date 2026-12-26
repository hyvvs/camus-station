"use client";
import {useMemo} from 'react';
import {PathnameContext,PathParamsContext,SearchParamsContext,NavigationPromisesContext} from 'next/dist/shared/lib/hooks-client-context.shared-runtime';
// Pinned Next adapter only. The real router, layout tree and server-provided
// page props remain native. No window/history/fetch or Next module is patched.
export function NativeRouteBoundary({snapshot,children}){
 const query=useMemo(()=>new URLSearchParams(snapshot.search),[snapshot.search]);
 return <NavigationPromisesContext.Provider value={null}><PathnameContext.Provider value={snapshot.pathname}><PathParamsContext.Provider value={snapshot.params}><SearchParamsContext.Provider value={query}>{children}</SearchParamsContext.Provider></PathParamsContext.Provider></PathnameContext.Provider></NavigationPromisesContext.Provider>;
}
