'use client';

import React, { useEffect, useState } from 'react';
import ResumeConfirmationWizard from '@/components/ResumeConfirmationWizard';
import { api, getToken } from '@/lib/api';

export default function OnboardingPage() {
  const [profile, setProfile] = useState<any>(null);

  useEffect(() => {
    // If no token exists, redirect to login
    if (typeof window !== 'undefined' && !getToken()) {
      window.location.href = '/login';
      return;
    }

    api.getProfile().then(setProfile).catch(() => null);
  }, []);

  return (
    <div className="w-full">
      <ResumeConfirmationWizard
        initialProfile={profile}
        onComplete={() => {
          window.location.href = '/';
        }}
      />
    </div>
  );
}
