import "./globals.css";
import { BRAND, BRAND_ICONS } from "../lib/brand.mjs";
export const metadata = {
  title: { default: BRAND.name, template: "%s · " + BRAND.name },
  applicationName: BRAND.name,
  icons: BRAND_ICONS,
  description: BRAND.description,
  robots: { index: false, follow: false },
};
export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><meta name="color-scheme" content="dark light"/><script src="/desktop/boot.js" /></head>
      <body>{children}</body>
    </html>
  );
}
