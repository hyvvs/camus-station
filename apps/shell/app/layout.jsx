import './globals.css';

export const metadata = {
  title: 'Learning workspace • local foundation',
  description: 'Unified local entry for two independently running learning applications.',
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
