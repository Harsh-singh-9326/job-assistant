'use client';

import { useEffect } from 'react';
import { useAuth } from '@clerk/nextjs';

/**
 * Keeps localStorage's `token` synced with the active Clerk session JWT
 * so all existing FastAPI requests in lib/api.ts authenticate seamlessly.
 */
export default function ClerkBackendSync() {
  const { isSignedIn, getToken } = useAuth();

  useEffect(() => {
    let active = true;
    async function syncToken() {
      if (!isSignedIn) {
        if (typeof window !== 'undefined') {
          window.localStorage.removeItem('token');
        }
        return;
      }
      try {
        const jwt = await getToken();
        if (active && jwt && typeof window !== 'undefined') {
          window.localStorage.setItem('token', jwt);
        }
      } catch {
        // ignore transient token refresh errors
      }
    }

    syncToken();
    const interval = setInterval(syncToken, 45_000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [isSignedIn, getToken]);

  return null;
}
