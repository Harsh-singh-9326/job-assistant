export interface CareerPreferences {
  fullName?: string;
  phone?: string;
  linkedinUrl?: string;
  portfolioUrl?: string;
  favoriteFields: string[]; // max 3
  experienceLevel: 'fresher' | 'junior' | 'mid' | 'senior';
  workMode: 'any' | 'remote' | 'hybrid' | 'on-site';
  preferredLocation: string;
  resumeFileName?: string;
  onboardingCompleted: boolean;
}

export const POPULAR_FIELDS = [
  'Full-Stack Engineering',
  'Frontend Engineering',
  'Backend Engineering',
  'Cloud & DevOps',
  'Data Science & AI/ML',
  'Data Engineering',
  'Mobile Development',
  'UI/UX Design',
  'Product Management',
  'Cybersecurity',
  'QA & Test Automation',
  'Business & Finance',
  'Digital Marketing',
  'Sales & Growth',
];

export const INDIAN_CITIES = [
  'Mumbai',
  'Bengaluru',
  'Pune',
  'Hyderabad',
  'Delhi NCR (Gurugram / Noida)',
  'Chennai',
  'Kolkata',
  'Ahmedabad',
  'Jaipur',
  'Kochi',
  'Chandigarh',
  'Indore',
  'Coimbatore',
  'Remote (India)',
];

export const EXPERIENCE_LABELS: Record<CareerPreferences['experienceLevel'], string> = {
  fresher: 'Fresher (0–1 yr)',
  junior: 'Junior (1–3 yrs)',
  mid: 'Mid-Level (3–6 yrs)',
  senior: 'Senior (6+ yrs)',
};

const STORAGE_KEY = 'joborbit_career_preferences_v1';

export const DEFAULT_PREFERENCES: CareerPreferences = {
  favoriteFields: [],
  experienceLevel: 'junior',
  workMode: 'any',
  preferredLocation: 'Mumbai',
  onboardingCompleted: false,
};

export function loadCareerPreferences(): CareerPreferences {
  if (typeof window === 'undefined') return DEFAULT_PREFERENCES;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    const parsed = JSON.parse(raw);
    return {
      ...DEFAULT_PREFERENCES,
      ...parsed,
      favoriteFields: Array.isArray(parsed.favoriteFields)
        ? parsed.favoriteFields.slice(0, 3)
        : [],
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function saveCareerPreferences(prefs: CareerPreferences): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        ...prefs,
        favoriteFields: prefs.favoriteFields.slice(0, 3),
      })
    );
  } catch {
    // ignore storage quota errors
  }
}

/**
 * Syncs local preferences directly from the backend /resume UserProfile
 * so /resume acts as the single source of truth for every page in JobOrbit.
 */
export function syncPreferencesFromProfile(profile: any): CareerPreferences {
  const current = loadCareerPreferences();
  if (!profile) return current;

  const roles: string[] = Array.isArray(profile.target_roles)
    ? profile.target_roles.filter((r: any) => typeof r === 'string' && r.trim()).slice(0, 3)
    : current.favoriteFields;

  const merged: CareerPreferences = {
    ...current,
    fullName: profile.full_name || current.fullName || '',
    phone: profile.phone || current.phone || '',
    linkedinUrl: profile.linkedin_url || current.linkedinUrl || '',
    portfolioUrl: profile.portfolio_url || current.portfolioUrl || '',
    preferredLocation: profile.location || current.preferredLocation || 'Mumbai',
    favoriteFields: roles,
    onboardingCompleted:
      Boolean(profile.onboarding_completed) || roles.length > 0 || current.onboardingCompleted,
  };
  saveCareerPreferences(merged);
  return merged;
}
