"use client";
import {createContext,useContext} from 'react';
import {Desktop} from './desktop.jsx';
export const ContinuousFrameContext=createContext(false);
export const StudyHomeContext=createContext(null);
export function FrameBoundary({navigation,active,children}){
 const hosted=useContext(ContinuousFrameContext);
 return hosted?children:<Desktop active={active} {...navigation}>{children}</Desktop>;
}
