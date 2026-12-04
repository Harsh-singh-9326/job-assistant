const API_BASE = process.env.NEXT_PUBLIC_API_URL || '/api/v1';

// Token and User storage helpers
export const getToken = (): string | null => {
  if (typeof window !== 'undefined') {
    return localStorage.getItem('token');
  }
  return null;
};

export const setToken = (token: string) => {
  if (typeof window !== 'undefined') {
    localStorage.setItem('token', token);
  }
};

export const getUser = (): any | null => {
  if (typeof window !== 'undefined') {
    const raw = localStorage.getItem('user');
    if (raw) {
      try {
        return JSON.parse(raw);
      } catch {
        return null;
      }
    }
  }
  return null;
};

export const setUser = (user: any) => {
  if (typeof window !== 'undefined') {
    localStorage.setItem('user', JSON.stringify(user));
  }
};

export const logout = () => {
  if (typeof window !== 'undefined') {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.href = '/login';
  }
};

export const isAuthenticated = (): boolean => {
  return !!getToken();
};

const getHeaders = (isFormData: boolean = false) => {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (!isFormData) {
    headers['Content-Type'] = 'application/json';
  }
  return headers;
};

// API Methods
export const api = {
  // Auth
  async login(credentials: { username: string; password: string } | FormData) {
    let res: Response;
    if (credentials instanceof FormData) {
      res = await fetch(`${API_BASE}/auth/token`, {
        method: 'POST',
        body: credentials,
      });
    } else {
      res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(credentials),
      });
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Authentication failed. Please check your credentials.');
    }
    const data = await res.json();
    if (data.access_token) {
      setToken(data.access_token);
      if (data.user) {
        setUser(data.user);
      }
    }
    return data;
  },

  async register(data: { full_name: string; email: string; password: string }) {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Registration failed');
    }
    return res.json();
  },

  async oauthLogin(data: { provider: string; email: string; name?: string; token?: string }) {
    const res = await fetch(`${API_BASE}/auth/oauth`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'OAuth authentication failed');
    }
    const result = await res.json();
    if (result.access_token) {
      setToken(result.access_token);
      if (result.user) {
        setUser(result.user);
      }
    }
    return result;
  },

  async getMe() {
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: getHeaders(),
    });
    if (!res.ok) return null;
    const user = await res.json();
    if (user) {
      setUser(user);
    }
    return user;
  },

  async parseResumeText(resumeText: string) {
    const res = await fetch(`${API_BASE}/profile/parse-resume-text`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ resume_text: resumeText }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to parse resume text');
    }
    return res.json();
  },

  async confirmResumeDetails(details: any) {
    const res = await fetch(`${API_BASE}/profile/confirm-resume-details`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(details),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to confirm resume details');
    }
    const data = await res.json();
    if (data.user) {
      setUser(data.user);
    }
    return data;
  },

  // Dashboard & Analytics
  async getDashboardOverview() {
    const res = await fetch(`${API_BASE}/analytics/dashboard`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load dashboard data');
    return res.json();
  },

  // Profile
  async getProfile() {
    const res = await fetch(`${API_BASE}/profile/me`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load profile');
    return res.json();
  },

  async updateProfile(data: any) {
    const res = await fetch(`${API_BASE}/profile/me`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to update profile');
    return res.json();
  },

  async uploadResume(file: File, replace: boolean = false) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('replace', replace.toString());
    const res = await fetch(`${API_BASE}/profile/upload-resume`, {
      method: 'POST',
      headers: getHeaders(true),
      body: formData,
    });
    if (!res.ok) throw new Error('Resume upload failed');
    return res.json();
  },

  async saveOnboardingStep(step: number, data?: any, completed: boolean = false) {
    const res = await fetch(`${API_BASE}/profile/onboarding/step`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ step, data, completed }),
    });
    if (!res.ok) throw new Error('Failed to save onboarding step');
    return res.json();
  },

  async generateAboutMe() {
    const res = await fetch(`${API_BASE}/profile/generate-about-me`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to generate About Me description');
    return res.json();
  },

  async analyzeProfile() {
    const res = await fetch(`${API_BASE}/profile/analyze`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to run profile analysis');
    return res.json();
  },

  async approveProfileAnalysis(analysis?: any) {
    const res = await fetch(`${API_BASE}/profile/approve-analysis`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(analysis || null),
    });
    if (!res.ok) throw new Error('Failed to approve profile analysis');
    return res.json();
  },

  async convertCurrency(amount: number, fromCurrency: string = 'USD', period: string = 'annual') {
    const res = await fetch(`${API_BASE}/profile/currency/convert?amount=${amount}&from_currency=${fromCurrency}&period=${period}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Currency conversion failed');
    return res.json();
  },

  async addSkill(skill: { name: string; category?: string; years_experience?: number; proficiency?: string }) {
    const res = await fetch(`${API_BASE}/profile/skills`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(skill),
    });
    if (!res.ok) throw new Error('Failed to add skill');
    return res.json();
  },

  async updateSkill(skillId: string, skill: { name: string; category?: string; years_experience?: number; proficiency?: string }) {
    const res = await fetch(`${API_BASE}/profile/skills/${skillId}`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(skill),
    });
    if (!res.ok) throw new Error('Failed to update skill');
    return res.json();
  },

  async deleteSkill(skillId: string) {
    const res = await fetch(`${API_BASE}/profile/skills/${skillId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to delete skill');
    return res.json();
  },

  // Jobs
  async getJobs(params: { search?: string; source?: string; work_type?: string; page?: number; page_size?: number } = {}) {
    const query = new URLSearchParams();
    if (params.search) query.set('search', params.search);
    if (params.source) query.set('source', params.source);
    if (params.work_type) query.set('work_type', params.work_type);
    if (params.page) query.set('page', params.page.toString());
    if (params.page_size) query.set('page_size', params.page_size.toString());

    const res = await fetch(`${API_BASE}/jobs?${query.toString()}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load jobs');
    return res.json();
  },

  async getJob(id: string) {
    const res = await fetch(`${API_BASE}/jobs/${id}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load job details');
    return res.json();
  },

  async triggerDiscovery(payload: { keywords?: string[]; sources?: string[]; location?: string } = {}) {
    const res = await fetch(`${API_BASE}/jobs/discover`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Discovery trigger failed');
    return res.json();
  },

  // Matches
  async getMatches(params: { min_score?: number; category?: string; page?: number } = {}) {
    const query = new URLSearchParams();
    if (params.min_score) query.set('min_score', params.min_score.toString());
    if (params.category) query.set('category', params.category);
    if (params.page) query.set('page', params.page.toString());

    const res = await fetch(`${API_BASE}/matches?${query.toString()}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load recommendations');
    return res.json();
  },

  async evaluateJob(jobId: string) {
    const res = await fetch(`${API_BASE}/matches/evaluate/${jobId}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Evaluation failed');
    return res.json();
  },

  // Resumes
  async optimizeResume(jobId: string, customNotes?: string) {
    const res = await fetch(`${API_BASE}/resumes/optimize`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ job_id: jobId, custom_notes: customNotes }),
    });
    if (!res.ok) throw new Error('Resume optimization failed');
    return res.json();
  },

  async getResume(id: string) {
    const res = await fetch(`${API_BASE}/resumes/${id}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to fetch resume');
    return res.json();
  },

  // Applications
  async getApplications(params: { status?: string; mode?: string } = {}) {
    const query = new URLSearchParams();
    if (params.status) query.set('status', params.status);
    if (params.mode) query.set('mode', params.mode);

    const res = await fetch(`${API_BASE}/applications?${query.toString()}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load applications');
    return res.json();
  },

  async prepareApplication(jobId: string, mode: string = 'assisted') {
    const res = await fetch(`${API_BASE}/applications/prepare/${jobId}?mode=${mode}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to prepare application');
    return res.json();
  },

  async approveApplication(appId: string, payload?: { form_questions_answers?: any[]; resume_type?: string }) {
    const res = await fetch(`${API_BASE}/applications/${appId}/approve`, {
      method: 'POST',
      headers: getHeaders(),
      body: payload ? JSON.stringify(payload) : undefined,
    });
    if (!res.ok) throw new Error('Failed to approve application');
    return res.json();
  },

  async updateApplicationAnswers(appId: string, qaList: any[]) {
    const res = await fetch(`${API_BASE}/applications/${appId}/update-answers`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ form_questions_answers: qaList }),
    });
    if (!res.ok) throw new Error('Failed to update answers');
    return res.json();
  },

  async takeApplicationAction(appId: string, action: string, newStatus?: string, followupDate?: string) {
    const res = await fetch(`${API_BASE}/applications/${appId}/action`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ action, new_status: newStatus, follow_up_date: followupDate }),
    });
    if (!res.ok) throw new Error('Action failed');
    return res.json();
  },

  // Recruiters & Outreach
  async getStartupFounders() {
    const res = await fetch(`${API_BASE}/recruiters/founders`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load startup founders');
    return res.json();
  },

  async harvestStartupFounders() {
    const res = await fetch(`${API_BASE}/recruiters/founders/harvest`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to harvest startup founders');
    return res.json();
  },

  async dispatchFounderEmail(founderId: string, payload: { subject?: string; body?: string }) {
    const res = await fetch(`${API_BASE}/recruiters/founders/${founderId}/dispatch`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Failed to dispatch founder email' }));
      throw new Error(err.detail || 'Failed to dispatch founder email');
    }
    return res.json();
  },

  async downloadFounderResume(founderId: string, filename?: string) {
    const res = await fetch(`${API_BASE}/recruiters/founders/${founderId}/resume`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to download founder tailored resume');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename || 'Candidate_Resume.pdf';
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    a.remove();
  },

  async getRecruiters(search?: string) {
    const query = search ? `?search=${encodeURIComponent(search)}` : '';
    const res = await fetch(`${API_BASE}/recruiters${query}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load recruiters');
    return res.json();
  },

  async findRecruitersForJob(jobId: string) {
    const res = await fetch(`${API_BASE}/recruiters/find-for-job/${jobId}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to search recruiters');
    return res.json();
  },

  async draftOutreach(recruiterId: string, channel: string = 'email', instructions?: string) {
    const res = await fetch(`${API_BASE}/recruiters/${recruiterId}/outreach?channel=${channel}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ custom_instructions: instructions }),
    });
    if (!res.ok) throw new Error('Failed to draft outreach message');
    return res.json();
  },

  async getOutreachMessages(channel?: string, status?: string) {
    const query = new URLSearchParams();
    if (channel) query.set('channel', channel);
    if (status) query.set('status', status);

    const res = await fetch(`${API_BASE}/recruiters/outreach/messages?${query.toString()}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load outreach messages');
    return res.json();
  },

  async handleOutreachAction(messageId: string, action: string) {
    const res = await fetch(`${API_BASE}/recruiters/outreach/${messageId}/action`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ action }),
    });
    if (!res.ok) throw new Error('Outreach action failed');
    return res.json();
  },

  // LinkedIn Recruitment Posts & Direct Email Apply
  async getLinkedInPosts(filters?: { status?: string; time_window?: string; location?: string; category?: string; min_score?: number }) {
    const query = new URLSearchParams();
    if (filters?.status) query.set('status', filters.status);
    if (filters?.time_window) query.set('time_window', filters.time_window);
    if (filters?.location) query.set('location', filters.location);
    if (filters?.category) query.set('category', filters.category);
    if (filters?.min_score !== undefined && filters?.min_score !== null) query.set('min_score', filters.min_score.toString());
    const res = await fetch(`${API_BASE}/linkedin-posts?${query.toString()}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load LinkedIn recruitment posts');
    return res.json();
  },

  async crawlLinkedInPosts() {
    const res = await fetch(`${API_BASE}/linkedin-posts/crawl`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to crawl LinkedIn posts');
    return res.json();
  },

  async applyLinkedInPostEmail(postId: string, payload: { resume_type: string; custom_subject?: string; custom_body?: string }) {
    const res = await fetch(`${API_BASE}/linkedin-posts/${postId}/apply-email`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Failed to dispatch email application' }));
      throw new Error(err.detail || 'Failed to dispatch email application');
    }
    return res.json();
  },

  async updateLinkedInEmail(postId: string, payload: { subject: string; body: string }) {
    const res = await fetch(`${API_BASE}/linkedin-posts/${postId}/email`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to update email draft');
    return res.json();
  },

  async applyLinkedInPostLink(postId: string) {
    const res = await fetch(`${API_BASE}/linkedin-posts/${postId}/apply-link`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to mark as applied via link');
    return res.json();
  },

  async downloadLinkedInResume(postId: string, filename?: string) {
    const res = await fetch(`${API_BASE}/linkedin-posts/${postId}/resume`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to download tailored resume');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename || `Candidate_Resume.pdf`;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    a.remove();
  },

  async dismissLinkedInPost(postId: string) {
    const res = await fetch(`${API_BASE}/linkedin-posts/${postId}/dismiss`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to dismiss post');
    return res.json();
  },

  // Scheduler
  async getSchedulerStatus() {
    const res = await fetch(`${API_BASE}/scheduler/status`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to get scheduler status');
    return res.json();
  },

  async triggerSchedulerCycle(cycle: 'morning' | 'afternoon' | 'evening') {
    const res = await fetch(`${API_BASE}/scheduler/trigger/${cycle}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to trigger scheduler cycle');
    return res.json();
  },

  // Integrations
  async getIntegrations() {
    const res = await fetch(`${API_BASE}/integrations`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to get integrations');
    return res.json();
  },

  async saveIntegration(provider: string, token: string, metadata: any = {}) {
    const res = await fetch(`${API_BASE}/integrations/${provider}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ token, metadata, is_enabled: true }),
    });
    if (!res.ok) throw new Error('Failed to save integration');
    return res.json();
  },

  // SMTP Setup, Verification & Testing
  async getSMTPConfig() {
    const res = await fetch(`${API_BASE}/smtp/config`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load SMTP configuration');
    return res.json();
  },

  async verifySMTP(payload: {
    smtp_host: string;
    smtp_port: number;
    username: string;
    password: string;
    from_name?: string;
    use_tls: boolean;
    use_ssl: boolean;
    test_recipient?: string;
  }) {
    const res = await fetch(`${API_BASE}/smtp/verify`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'SMTP Verification Failed' }));
      throw new Error(err.detail || 'SMTP Verification Failed');
    }
    return res.json();
  },

  async saveSMTPConfig(payload: {
    smtp_host: string;
    smtp_port: number;
    username: string;
    password?: string;
    from_name?: string;
    use_tls: boolean;
    use_ssl: boolean;
    is_enabled: boolean;
  }) {
    const res = await fetch(`${API_BASE}/smtp/config`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Failed to save SMTP configuration' }));
      throw new Error(err.detail || 'Failed to save SMTP configuration');
    }
    return res.json();
  },

  // ATS Score Checker (85% Threshold Evaluation)
  async checkAtsScore(payload: {
    job_id?: string;
    job_title?: string;
    company_name?: string;
    description?: string;
    required_skills?: string[];
  }) {
    const res = await fetch(`${API_BASE}/resumes/ats-check`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'ATS Check failed' }));
      throw new Error(err.detail || 'ATS Check failed');
    }
    return res.json();
  },

  // Telegram Bot Integration
  async getTelegramStatus() {
    const res = await fetch(`${API_BASE}/telegram/status`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to fetch Telegram status');
    return res.json();
  },

  async generateTelegramCode() {
    const res = await fetch(`${API_BASE}/telegram/code`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to generate Telegram code');
    return res.json();
  },

  async disconnectTelegram() {
    const res = await fetch(`${API_BASE}/telegram/disconnect`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to disconnect Telegram');
    return res.json();
  },

  // Multi-source Job Crawler
  async crawlJobs() {
    const res = await fetch(`${API_BASE}/jobs/crawl`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Job crawler failed');
    return res.json();
  },

  async ingestJobAlerts() {
    const res = await fetch(`${API_BASE}/jobs/ingest-alerts`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Email alert ingestion failed');
    }
    return res.json();
  },

  // Job Existence Verification & Application Filter
  async getVerificationSummary() {
    const res = await fetch(`${API_BASE}/verification/summary`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load verification summary');
    return res.json();
  },

  async getDiscoveredOpportunities(params: Record<string, any> = {}) {
    const cleanParams: Record<string, string> = {};
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        cleanParams[k] = String(v);
      }
    });
    const query = new URLSearchParams(cleanParams).toString();
    const res = await fetch(`${API_BASE}/verification/opportunities${query ? `?${query}` : ''}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load opportunities');
    return res.json();
  },

  async getOpportunityDetails(id: string) {
    const res = await fetch(`${API_BASE}/verification/opportunities/${id}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load opportunity details');
    return res.json();
  },

  async verifyOpportunity(id: string) {
    const res = await fetch(`${API_BASE}/verification/opportunities/${id}/verify`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to run opportunity verification');
    return res.json();
  },

  async findReplacementLink(id: string) {
    const res = await fetch(`${API_BASE}/verification/opportunities/${id}/find-replacement-link`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to find replacement link');
    return res.json();
  },

  async syncDiscoveredOpportunities() {
    const res = await fetch(`${API_BASE}/verification/sync-discovered`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to sync discovered opportunities');
    return res.json();
  },

  // Career Link Auto-Applier
  async inspectCareerLink(payload: {
    url: string;
    portal_email?: string;
    portal_password?: string;
    auto_create_account?: boolean;
    otp_code?: string;
  }) {
    const res = await fetch(`${API_BASE}/career-apply/inspect`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to inspect career page link');
    }
    return res.json();
  },

  async submitCareerLink(payload: {
    url: string;
    fields: any[];
    cover_letter?: string;
    resume_type?: 'auto' | 'original' | 'tailored';
    job_id?: string;
    job_title?: string;
    company_name?: string;
    portal_email?: string;
    portal_password?: string;
    auto_create_account?: boolean;
    otp_code?: string;
    dry_run?: boolean;
  }) {
    const res = await fetch(`${API_BASE}/career-apply/submit`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to submit career application');
    }
    return res.json();
  },

  async resolveCareerChallenge(payload: { session_id: string; code: string }) {
    const res = await fetch(`${API_BASE}/career-apply/resolve-challenge`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to resolve verification challenge');
    }
    return res.json();
  },

  async getDefaultPortalPassword(reveal: boolean = false) {
    const res = await fetch(`${API_BASE}/career-apply/default-password?reveal=${reveal}`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load default portal password info');
    return res.json();
  },

  async setDefaultPortalPassword(password?: string) {
    const res = await fetch(`${API_BASE}/career-apply/default-password`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ password: password || null }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to save default portal password');
    }
    return res.json();
  },

  async getPortalCredentials() {
    const res = await fetch(`${API_BASE}/career-apply/credentials`, {
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load portal credentials');
    return res.json();
  },

  async savePortalCredential(payload: { domain: string; email: string; password: string }) {
    const res = await fetch(`${API_BASE}/career-apply/credentials`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to save portal credential');
    }
    return res.json();
  },

  async deletePortalCredential(configId: string) {
    const res = await fetch(`${API_BASE}/career-apply/credentials/${configId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!res.ok) throw new Error('Failed to delete portal credential');
    return res.json();
  },

  getCareerScreenshotUrl(filename: string) {
    const token = getToken();
    return `${API_BASE}/career-apply/screenshot/${encodeURIComponent(filename)}${
      token ? `?token=${encodeURIComponent(token)}` : ''
    }`;
  },

  getCareerAuditDocUrl(filename: string) {
    const token = getToken();
    return `${API_BASE}/career-apply/audit-doc/${encodeURIComponent(filename)}${
      token ? `?token=${encodeURIComponent(token)}` : ''
    }`;
  },
};
