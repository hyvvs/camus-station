import { BRAND } from "../lib/brand.mjs";
export function BrandMark({ size = 24, className = "" }) {
  return <svg className={className} width={size} height={size} viewBox={BRAND.mark.viewBox} fill="none" aria-hidden="true" focusable="false">
    <path d={BRAND.mark.path} fill={BRAND.mark.solid ? "currentColor" : "none"} stroke={BRAND.mark.solid ? "none" : "currentColor"} strokeWidth={BRAND.mark.strokeWidth} strokeLinecap="round" strokeLinejoin="round"/>
  </svg>;
}

export function BrandSignature({ home = "/" }) {
  return <a className="embedded-brand-signature" href={home} aria-label={BRAND.name + " Home"}><BrandMark size={16}/><span>{BRAND.shortName || BRAND.name}</span></a>;
}
