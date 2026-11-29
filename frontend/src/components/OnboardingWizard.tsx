'use client';

import React from 'react';
import ResumeConfirmationWizard from './ResumeConfirmationWizard';

export default function OnboardingWizard(props: { initialProfile?: any; onComplete?: () => void }) {
  return <ResumeConfirmationWizard {...props} />;
}
