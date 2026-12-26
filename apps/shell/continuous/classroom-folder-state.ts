"use client";
import {useEffect,useState,type Dispatch,type SetStateAction} from 'react';
type State<T>=[T,Dispatch<SetStateAction<T>>];
export interface FolderDraftState {name:State<string>;error:State<string|null>;submitting:State<boolean>}
// The native library changes its navigation container at the phone breakpoint.
// Keep this existing dialog's state in its stable native Home parent, including
// an in-flight create, rather than resetting it when that container remounts.
export function useFolderDraft(open:boolean):FolderDraftState {
 const name=useState(''),error=useState<string|null>(null),submitting=useState(false);
 const setName=name[1],setError=error[1];
 useEffect(()=>{if(open){setName('');setError(null);}},[open,setName,setError]);
 return {name,error,submitting};
}
