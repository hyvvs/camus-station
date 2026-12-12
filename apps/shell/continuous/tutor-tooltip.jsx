"use client";
import {cloneElement,isValidElement} from 'react';
import NativeTooltip from '@native-tutor-tooltip';
export * from '@native-tutor-tooltip';
function hasText(value){return typeof value==='string'?!!value.trim():typeof value==='number'?true:Array.isArray(value)?value.some(hasText):isValidElement(value)?hasText(value.props.children):false;}
export function Tooltip({children,label,...props}){
 const named=isValidElement(children)&&!children.props['aria-label']&&!children.props['aria-labelledby']&&!hasText(children.props.children);
 return <NativeTooltip {...props} label={label}>{named?cloneElement(children,{'aria-label':label}):children}</NativeTooltip>;
}
export default Tooltip;
