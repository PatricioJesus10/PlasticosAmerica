'use client';

import React from 'react';
import { AuthProvider } from '@/lib/auth';
import { CatalogoProvider } from '@/lib/catalogo-store';
import { QuoteProvider } from '@/lib/quote';
import QuoteDrawer from '@/components/QuoteDrawer';

export default function Providers({ children }: { children: React.ReactNode }) {
  return (
    <CatalogoProvider>
      <AuthProvider>
        <QuoteProvider>
          {children}
          <QuoteDrawer />
        </QuoteProvider>
      </AuthProvider>
    </CatalogoProvider>
  );
}
