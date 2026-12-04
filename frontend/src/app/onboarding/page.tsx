'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import FieldOnboardingFlow from '@/components/FieldOnboardingFlow';
import { api } from '@/lib/api';

export default function OnboardingPage() {
  const router = useRouter();
  const [profile, setProfile] = useState<any>(null);

  useEffect(() => {
    api.getProfile().then(setProfile).catch(() => null);
  }, []);

  return (
    <div className="w-full">
      <FieldOnboardingFlow
        initialProfile={profile}
        onComplete={() => {
          router.push('/dashboard');
        }}
      />
    </div>
  );
}
