'use client';

import { useEffect } from 'react';
import { useAuth } from '@clerk/nextjs';

const HAS_CLERK = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

function ClerkSyncInner() {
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
    const interval = setInterval(syncToken, 25_000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [isSignedIn, getToken]);

  return null;
}

/**
 * Keeps localStorage's `token` synced with the active Clerk session JWT
 * when Clerk is configured, without breaking local JWT login when Clerk keys are absent.
 */
export default function ClerkBackendSync() {
  if (!HAS_CLERK) return null;
  return <ClerkSyncInner />;
}
