import './globals.css';

export const metadata = {
  title: 'PayGuard AI · Payment Risk Console',
  description: 'Synthetic-data payment fraud monitoring and merchant analytics demo.',
};

export default function RootLayout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
