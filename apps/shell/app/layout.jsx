import "./globals.css";
export const metadata = {
  title: "Learning workspace",
  description: "Your personal learning workspace",
  robots: { index: false, follow: false },
};
export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script src="/desktop/boot.js" /></head>
      <body>{children}</body>
    </html>
  );
}
