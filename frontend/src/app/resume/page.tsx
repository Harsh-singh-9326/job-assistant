'use client';

import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import {
  Upload,
  FileText,
  Sparkles,
  Building2,
  GraduationCap,
  Award,
  Plus,
  Trash2,
  CheckCircle2,
  ExternalLink,
  Save,
  Globe,
  Briefcase,
  Layers,
  X,
  Check,
  FolderGit2,
  Code2,
  User,
  ListPlus,
  ShieldCheck
} from 'lucide-react';
import { api } from '@/lib/api';
import { syncPreferencesFromProfile } from '@/lib/preferences';

export default function ResumePage() {
  const [profile, setProfile] = useState<any>(null);
  const [user, setUser] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Core candidate details (Individual Textboxes)
  const [fullName, setFullName] = useState('');
  const [headline, setHeadline] = useState('');
  const [summary, setSummary] = useState('');
  const [phone, setPhone] = useState('');
  const [location, setLocation] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [githubUrl, setGithubUrl] = useState('');
  const [portfolioUrl, setPortfolioUrl] = useState('');

  // Editable lists with separate textboxes
  const [skills, setSkills] = useState<any[]>([]);
  const [experiences, setExperiences] = useState<any[]>([]);
  const [educations, setEducations] = useState<any[]>([]);
  const [certifications, setCertifications] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [targetRoles, setTargetRoles] = useState<string[]>([]);

  // Universal Career Page Answers (Joining, Compensation, Work Auth, Military/Legal, EEO)
  const [jobSiteAnswers, setJobSiteAnswers] = useState<Record<string, any>>({
    notice_period: 'Immediate',
    notice_period_days: '0',
    current_salary: 500000,
    expected_salary: 630000,
    salary_currency: 'INR',
    nationality: 'India',
    country: 'India',
    legally_authorized_to_work: 'Yes',
    requires_visa_sponsorship: 'No',
    willing_to_relocate: 'Yes',
    open_to_five_days_onsite: 'Yes',
    willing_for_shifts_oncall: 'Yes',
    comfortable_fast_paced: 'Yes',
    military_veteran: 'No',
    government_employed: 'No',
    security_clearance: 'No',
    non_compete_or_convictions: 'No',
    background_check_consent: 'Yes',
    over_18: 'Yes',
    previously_worked_at_company: 'No',
    relatives_at_company: 'No',
    gender: 'Decline to self-identify',
    ethnicity: 'Decline to self-identify',
    disability_status: 'Decline to self-identify',
    lgbtq_status: 'Decline to self-identify',
    how_did_you_hear: 'Company Career Website',
  });

  const updateJobAnswer = (key: string, val: any) => {
    setJobSiteAnswers((prev) => ({ ...prev, [key]: val }));
  };

  // Add inputs
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillCat, setNewSkillCat] = useState('Programming & Languages');
  const [newRoleInput, setNewRoleInput] = useState('');
  const [activeSkillCategory, setActiveSkillCategory] = useState<string>('All');

  const loadProfile = async () => {
    try {
      setLoading(true);
      const [pRes, uRes] = await Promise.all([api.getProfile(), api.getMe()]);
      setProfile(pRes);
      setUser(uRes);
      const resolvedName = uRes?.full_name || pRes?.onboarding_data?.resume?.extracted_name || '';
      setFullName(resolvedName);
      setHeadline(pRes.headline || '');
      setSummary(pRes.summary || '');
      setPhone(pRes.phone || '');
      setLocation(pRes.location || '');
      setLinkedinUrl(pRes.linkedin_url || '');
      setGithubUrl(pRes.github_url || '');
      setPortfolioUrl(pRes.portfolio_url || '');
      setSkills(pRes.skills || []);
      setExperiences(pRes.experiences || []);
      setEducations(pRes.educations || []);
      setCertifications(pRes.certifications || []);
      setProjects(pRes.projects || []);
      setTargetRoles(pRes.target_roles || []);
      if (pRes?.onboarding_data?.job_site_answers) {
        setJobSiteAnswers((prev) => ({ ...prev, ...pRes.onboarding_data.job_site_answers }));
      }
      syncPreferencesFromProfile({ ...pRes, full_name: resolvedName });
    } catch (e: any) {
      console.error('Failed to load profile:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProfile();
  }, []);

  const handleFileUpload = async (file: File) => {
    if (!file) return;
    try {
      setUploading(true);
      setStatusMessage('Extracting deep contact, verified skills, and work history...');
      const res = await api.uploadResume(file, true);
      const ext = res.extracted_data || {};
      const skillCount = (ext.skills || []).length;
      setStatusMessage(`Parsed successfully! Extracted ${skillCount} skills, contact links & experience.`);
      setTimeout(() => setStatusMessage(null), 5000);
      await loadProfile();
    } catch (err: any) {
      toast.error('Resume upload failed', { description: err.message });
    } finally {
      setUploading(false);
    }
  };

  const handleSaveProfile = async () => {
    try {
      setSaving(true);
      await api.updateProfile({
        full_name: fullName,
        headline,
        summary,
        phone,
        location,
        linkedin_url: linkedinUrl,
        github_url: githubUrl,
        portfolio_url: portfolioUrl,
        target_roles: targetRoles,
        skills,
        experiences,
        educations,
        certifications,
        projects,
        job_site_answers: {
          ...jobSiteAnswers,
          notice_period_days: String(jobSiteAnswers.notice_period_days ?? '0'),
          current_salary: Number(jobSiteAnswers.current_salary || 500000),
          expected_salary: Number(jobSiteAnswers.expected_salary || 630000),
        },
      });
      setStatusMessage('All changes saved successfully!');
      toast.success('Profile & resume saved');
      setTimeout(() => setStatusMessage(null), 4000);
      await loadProfile();
    } catch (e: any) {
      toast.error('Failed to save profile', { description: e.message });
    } finally {
      setSaving(false);
    }
  };

  // --- Skill Handlers ---
  const handleAddSkill = () => {
    if (!newSkillName.trim()) return;
    const clean = newSkillName.trim();
    if (skills.some((s) => s.name.toLowerCase() === clean.toLowerCase())) {
      setNewSkillName('');
      return;
    }
    setSkills([
      ...skills,
      { name: clean, category: newSkillCat, years_experience: 1.0, proficiency: 'Intermediate' }
    ]);
    setNewSkillName('');
  };

  const handleUpdateSkillName = (index: number, newName: string) => {
    const updated = [...skills];
    updated[index].name = newName;
    setSkills(updated);
  };

  const handleUpdateSkillCategory = (index: number, newCat: string) => {
    const updated = [...skills];
    updated[index].category = newCat;
    setSkills(updated);
  };

  const handleDeleteSkill = (index: number) => {
    setSkills(skills.filter((_, idx) => idx !== index));
  };

  // --- Target Roles Handlers ---
  const handleAddRole = () => {
    if (!newRoleInput.trim()) return;
    if (!targetRoles.includes(newRoleInput.trim())) {
      setTargetRoles([...targetRoles, newRoleInput.trim()]);
    }
    setNewRoleInput('');
  };

  const handleDeleteRole = (index: number) => {
    setTargetRoles(targetRoles.filter((_, idx) => idx !== index));
  };

  // --- Experience Handlers (Individual Textboxes) ---
  const handleAddExperience = () => {
    const newExp = {
      title: 'Role Title',
      company: 'Company Name',
      location: 'Mumbai, India',
      start_date: 'Oct 2025',
      end_date: 'Present',
      is_current: 'true',
      description: 'System and infrastructure administration',
      bullet_points: ['Monitor and maintain production Linux server environments.']
    };
    setExperiences([newExp, ...experiences]);
  };

  const handleUpdateExperience = (index: number, field: string, value: any) => {
    const updated = [...experiences];
    updated[index] = { ...updated[index], [field]: value };
    setExperiences(updated);
  };

  const handleUpdateExpBullet = (expIndex: number, bulletIndex: number, value: string) => {
    const updated = [...experiences];
    const bullets = [...(updated[expIndex].bullet_points || [])];
    bullets[bulletIndex] = value;
    updated[expIndex].bullet_points = bullets;
    setExperiences(updated);
  };

  const handleAddExpBullet = (expIndex: number) => {
    const updated = [...experiences];
    const bullets = [...(updated[expIndex].bullet_points || [])];
    bullets.push('New key accomplishment or responsibility');
    updated[expIndex].bullet_points = bullets;
    setExperiences(updated);
  };

  const handleDeleteExpBullet = (expIndex: number, bulletIndex: number) => {
    const updated = [...experiences];
    const bullets = [...(updated[expIndex].bullet_points || [])].filter((_, idx) => idx !== bulletIndex);
    updated[expIndex].bullet_points = bullets;
    setExperiences(updated);
  };

  const handleDeleteExperience = (index: number) => {
    setExperiences(experiences.filter((_, idx) => idx !== index));
  };

  // --- Project Handlers (Individual Textboxes) ---
  const handleAddProject = () => {
    const newProj = {
      name: 'New Cloud Project',
      technologies: ['Linux', 'Docker', 'Python'],
      description: 'Engineered automated infrastructure solution',
      highlights: ['Automated multi-node environment provisioning with zero downtime.']
    };
    setProjects([newProj, ...projects]);
  };

  const handleUpdateProject = (index: number, field: string, value: any) => {
    const updated = [...projects];
    updated[index] = { ...updated[index], [field]: value };
    setProjects(updated);
  };

  const handleUpdateProjHighlight = (projIndex: number, hIndex: number, value: string) => {
    const updated = [...projects];
    const highlights = [...(updated[projIndex].highlights || [updated[projIndex].description])];
    highlights[hIndex] = value;
    updated[projIndex].highlights = highlights;
    setProjects(updated);
  };

  const handleAddProjHighlight = (projIndex: number) => {
    const updated = [...projects];
    const highlights = [...(updated[projIndex].highlights || [])];
    highlights.push('Engineered platform feature reducing latency and operational overhead.');
    updated[projIndex].highlights = highlights;
    setProjects(updated);
  };

  const handleDeleteProjHighlight = (projIndex: number, hIndex: number) => {
    const updated = [...projects];
    const highlights = [...(updated[projIndex].highlights || [])].filter((_, idx) => idx !== hIndex);
    updated[projIndex].highlights = highlights;
    setProjects(updated);
  };

  const handleDeleteProject = (index: number) => {
    setProjects(projects.filter((_, idx) => idx !== index));
  };

  // --- Education Handlers (Individual Textboxes) ---
  const handleAddEducation = () => {
    const newEdu = {
      degree: 'M.Sc. Computer Science',
      institution: 'Mumbai University',
      field_of_study: 'Computer Science',
      start_year: '2024',
      end_year: '2026'
    };
    setEducations([...educations, newEdu]);
  };

  const handleUpdateEducation = (index: number, field: string, value: string) => {
    const updated = [...educations];
    updated[index] = { ...updated[index], [field]: value };
    setEducations(updated);
  };

  const handleDeleteEducation = (index: number) => {
    setEducations(educations.filter((_, idx) => idx !== index));
  };

  // --- Certification Handlers (Individual Textboxes with Verification Link) ---
  const handleAddCertification = () => {
    const newCert = {
      name: 'AWS Certified Cloud Practitioner',
      issuer: 'Amazon Web Services',
      issue_date: '2025',
      credential_url: ''
    };
    setCertifications([...certifications, newCert]);
  };

  const handleUpdateCertification = (index: number, field: string, value: string) => {
    const updated = [...certifications];
    updated[index] = { ...updated[index], [field]: value };
    setCertifications(updated);
  };

  const handleDeleteCertification = (index: number) => {
    setCertifications(certifications.filter((_, idx) => idx !== index));
  };

  const skillCategories = [
    'All',
    'Programming & Languages',
    'Frontend & UI',
    'Backend & APIs',
    'Data & AI/ML',
    'Databases & Storage',
    'Cloud & DevOps',
    'Design & Product',
    'Business & Marketing',
    'Tools & Platforms',
    'General'
  ];

  const filteredSkills = activeSkillCategory === 'All'
    ? skills
    : skills.filter((s) => (s.category || 'General').toLowerCase() === activeSkillCategory.toLowerCase());

  return (
    <div className="p-4 sm:p-6 md:p-8 space-y-6 md:space-y-8 max-w-5xl mx-auto w-full pb-20">
      {/* Toast Notification */}
      {statusMessage && (
        <div className="fixed top-4 right-4 z-50 bg-emerald-600 text-white px-5 py-3 rounded-2xl shadow-xl flex items-center gap-2 animate-bounce">
          <CheckCircle2 className="w-5 h-5 flex-shrink-0" />
          <span className="text-xs font-bold">{statusMessage}</span>
        </div>
      )}

      {/* Header with Save Button */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 sticky top-0 z-40 bg-slate-50/90 backdrop-blur-md py-3 border-b border-slate-200/80 -mx-4 px-4 sm:-mx-6 sm:px-6 md:-mx-8 md:px-8">
        <div>
          <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-blue-600" />
            Resume & Profile Intelligence Studio
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Every section below is split into dedicated, separate text boxes so you can edit any detail directly.
          </p>
        </div>
        <button
          onClick={handleSaveProfile}
          disabled={saving}
          className="w-full sm:w-auto justify-center px-6 py-2.5 rounded-xl bg-blue-600 text-white font-bold text-xs hover:bg-blue-700 transition flex items-center gap-2 shadow-lg shadow-blue-600/20 disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          <span>{saving ? 'Saving Profile...' : 'Save All Changes'}</span>
        </button>
      </div>

      {/* Resume File Uploader Area */}
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const f = e.dataTransfer.files?.[0];
          if (f) handleFileUpload(f);
        }}
        className="bg-white p-5 sm:p-6 rounded-2xl border-2 border-dashed border-slate-300 hover:border-blue-500 transition text-center flex flex-col items-center justify-center gap-3 shadow-sm"
      >
        <div className="w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center">
          <Upload className="w-6 h-6" />
        </div>
        <div>
          <h3 className="font-bold text-sm text-slate-900">Upload or Drag Resume (PDF / DOCX)</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Auto-extracts LinkedIn, GitHub, Lovable portfolio, 40+ skills, and work experience into the text boxes below.
          </p>
        </div>
        <label className="cursor-pointer px-5 py-2.5 rounded-xl bg-slate-900 text-white text-xs font-bold hover:bg-slate-800 transition shadow-sm">
          <span>{uploading ? 'Analyzing Resume...' : 'Choose File to Upload'}</span>
          <input
            type="file"
            accept=".pdf,.docx,.doc,.txt"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleFileUpload(f);
            }}
            disabled={uploading}
            className="hidden"
          />
        </label>
      </div>

      {/* SECTION 1: CANDIDATE EXECUTIVE PROFILE & CONTACT */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
            <User className="w-4 h-4 text-blue-600" />
            1. Candidate Executive Profile & Contact Links
          </h3>
          <span className="text-[11px] text-blue-600 font-semibold bg-blue-50 px-2 py-0.5 rounded-md">Separate Textboxes</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="font-bold text-slate-700 block mb-1">Candidate Full Name</label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. Full Name"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 font-semibold transition"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Professional Headline</label>
            <input
              type="text"
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
              placeholder="e.g. Full-Stack Developer | Product Designer | Data Analyst"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 transition"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Phone Number</label>
            <input
              type="text"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="e.g. +91 9000000000"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 transition"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Location</label>
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Mumbai, India"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 transition"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1 flex items-center justify-between">
              <span>LinkedIn Profile URL</span>
              {linkedinUrl && (
                <a href={linkedinUrl} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline flex items-center gap-1 font-normal text-[10px]">
                  Open Link <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </label>
            <input
              type="url"
              value={linkedinUrl}
              onChange={(e) => setLinkedinUrl(e.target.value)}
              placeholder="https://www.linkedin.com/in/your-profile"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 font-mono transition"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1 flex items-center justify-between">
              <span>GitHub Profile URL</span>
              {githubUrl && (
                <a href={githubUrl} target="_blank" rel="noopener noreferrer" className="text-slate-700 hover:underline flex items-center gap-1 font-normal text-[10px]">
                  Open Link <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </label>
            <input
              type="url"
              value={githubUrl}
              onChange={(e) => setGithubUrl(e.target.value)}
              placeholder="https://github.com/your-username"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 font-mono transition"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="font-bold text-slate-700 block mb-1 flex items-center justify-between">
              <span>Portfolio Website URL (Lovable / Vercel / Personal)</span>
              {portfolioUrl && (
                <a href={portfolioUrl} target="_blank" rel="noopener noreferrer" className="text-emerald-600 hover:underline flex items-center gap-1 font-normal text-[10px]">
                  Open Link <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </label>
            <input
              type="url"
              value={portfolioUrl}
              onChange={(e) => setPortfolioUrl(e.target.value)}
              placeholder="https://your-portfolio.dev"
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs focus:bg-white focus:border-blue-500 font-mono transition"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="font-bold text-slate-700 block mb-1">Professional Summary / Bio</label>
            <textarea
              rows={3}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Brief 2-3 sentence summary of your background, core strengths, and target impact..."
              className="w-full p-3 rounded-xl border border-slate-200 bg-slate-50 text-xs font-sans leading-relaxed focus:bg-white focus:border-blue-500 transition"
            />
          </div>
        </div>

        {/* Target Job Roles */}
        <div className="pt-2 border-t border-slate-100">
          <label className="font-bold text-slate-700 block mb-1 text-xs">Target Job Roles</label>
          <div className="flex flex-wrap gap-2 mb-2">
            {targetRoles.map((role, idx) => (
              <span key={idx} className="px-3 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg text-xs font-semibold flex items-center gap-1.5">
                {role}
                <button onClick={() => handleDeleteRole(idx)} className="hover:text-red-600">
                  <X className="w-3.5 h-3.5" />
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={newRoleInput}
              onChange={(e) => setNewRoleInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleAddRole()}
              placeholder="Add a target role or field (e.g. Full-Stack Developer, Product Manager, Data Analyst)..."
              className="p-2 rounded-xl border border-slate-200 bg-slate-50 text-xs flex-1"
            />
            <button onClick={handleAddRole} className="px-4 py-2 bg-slate-900 text-white rounded-xl text-xs font-bold hover:bg-slate-800">
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* SECTION 2: TECHNICAL SKILLS STUDIO (EVERY SKILL EDITABLE IN ITS OWN BOX) */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <Code2 className="w-4 h-4 text-indigo-600" />
              2. Technical Skills Studio ({skills.length} Skills)
            </h3>
            <p className="text-[11px] text-slate-400">
              Every skill below has its own editable text box and category selector. Click the trash can to delete mistakes.
            </p>
          </div>
        </div>

        {/* Add Skill Bar */}
        <div className="flex flex-wrap sm:flex-nowrap gap-2 bg-slate-50 p-3 rounded-xl border border-slate-200">
          <input
            type="text"
            value={newSkillName}
            onChange={(e) => setNewSkillName(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleAddSkill()}
            placeholder="Skill Name (e.g. React, Python, Figma, SQL, Financial Modeling)..."
            className="p-2.5 rounded-lg border border-slate-200 bg-white text-xs flex-1 font-semibold"
          />
          <select
            value={newSkillCat}
            onChange={(e) => setNewSkillCat(e.target.value)}
            className="p-2.5 rounded-lg border border-slate-200 bg-white text-xs font-medium"
          >
            {skillCategories.filter((c) => c !== 'All').map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <button
            onClick={handleAddSkill}
            className="px-5 py-2.5 bg-indigo-600 text-white rounded-lg text-xs font-bold hover:bg-indigo-700 flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            <span>Add Skill</span>
          </button>
        </div>

        {/* Category Tabs */}
        <div className="flex flex-wrap gap-1.5 pb-2">
          {skillCategories.map((cat) => (
            <button
              key={cat}
              onClick={() => setActiveSkillCategory(cat)}
              className={`px-3 py-1 rounded-lg text-xs font-semibold transition ${
                activeSkillCategory === cat
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        {/* Skills Grid - Every single skill in its own editable text box */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5 max-h-[460px] overflow-y-auto p-1">
          {filteredSkills.map((s, idx) => {
            const realIdx = skills.findIndex((orig) => orig.name === s.name);
            return (
              <div
                key={idx}
                className="p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:border-indigo-400 transition flex items-center gap-2 group"
              >
                <input
                  type="text"
                  value={s.name}
                  onChange={(e) => handleUpdateSkillName(realIdx, e.target.value)}
                  className="p-1.5 bg-white border border-slate-200 rounded-lg text-xs font-bold text-slate-900 flex-1 min-w-0"
                />
                <select
                  value={s.category || 'General'}
                  onChange={(e) => handleUpdateSkillCategory(realIdx, e.target.value)}
                  className="p-1.5 bg-white border border-slate-200 rounded-lg text-[10px] text-slate-600 font-medium max-w-[110px]"
                >
                  {skillCategories.filter((c) => c !== 'All').map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <button
                  onClick={() => handleDeleteSkill(realIdx)}
                  className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition"
                  title="Delete skill"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            );
          })}
        </div>
      </div>

      {/* SECTION 3: WORK EXPERIENCE (DEDICATED TEXTBOXES FOR TITLE, COMPANY, DATES & BULLETS) */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <Briefcase className="w-4 h-4 text-amber-500" />
              3. Work Experience ({experiences.length} Roles)
            </h3>
            <p className="text-[11px] text-slate-400">
              Each job position has separate text boxes for Job Title, Company, Location, Dates, and individual Bullets.
            </p>
          </div>
          <button
            onClick={handleAddExperience}
            className="px-4 py-2 rounded-xl bg-amber-50 text-amber-700 border border-amber-200 text-xs font-bold hover:bg-amber-100 flex items-center gap-1.5"
          >
            <Plus className="w-4 h-4" />
            <span>+ Add Position</span>
          </button>
        </div>

        <div className="space-y-6">
          {experiences.map((exp, expIdx) => (
            <div key={expIdx} className="p-4 sm:p-5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-4 relative">
              <div className="flex justify-between items-center border-b border-slate-200/60 pb-2">
                <span className="text-xs font-bold text-amber-700 bg-amber-100/70 px-2.5 py-0.5 rounded-md">
                  Position #{expIdx + 1}
                </span>
                <button
                  onClick={() => handleDeleteExperience(expIdx)}
                  className="text-slate-400 hover:text-red-600 hover:bg-red-50 px-2 py-1 rounded-lg text-xs font-semibold flex items-center gap-1 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Remove Position</span>
                </button>
              </div>

              {/* Position Header Fields */}
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div className="md:col-span-2">
                  <label className="font-bold text-slate-700 block mb-1">Job Title</label>
                  <input
                    type="text"
                    value={exp.title || ''}
                    onChange={(e) => handleUpdateExperience(expIdx, 'title', e.target.value)}
                    placeholder="e.g. Software Engineer, Product Manager, Data Analyst"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 font-semibold text-slate-900"
                  />
                </div>

                <div className="md:col-span-2">
                  <label className="font-bold text-slate-700 block mb-1">Company Name</label>
                  <input
                    type="text"
                    value={exp.company || ''}
                    onChange={(e) => handleUpdateExperience(expIdx, 'company', e.target.value)}
                    placeholder="e.g. Company Name"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 font-semibold text-blue-600"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Location</label>
                  <input
                    type="text"
                    value={exp.location || ''}
                    onChange={(e) => handleUpdateExperience(expIdx, 'location', e.target.value)}
                    placeholder="e.g. Mumbai, India"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Start Date</label>
                  <input
                    type="text"
                    value={exp.start_date || ''}
                    onChange={(e) => handleUpdateExperience(expIdx, 'start_date', e.target.value)}
                    placeholder="e.g. Oct 2025"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">End Date</label>
                  <input
                    type="text"
                    value={exp.end_date || ''}
                    onChange={(e) => handleUpdateExperience(expIdx, 'end_date', e.target.value)}
                    placeholder="e.g. Present"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Current Role?</label>
                  <select
                    value={String(exp.is_current).toLowerCase()}
                    onChange={(e) => handleUpdateExperience(expIdx, 'is_current', e.target.value)}
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  >
                    <option value="true">Yes (Current)</option>
                    <option value="false">No (Past)</option>
                  </select>
                </div>
              </div>

              {/* Bullet Points / Responsibilities - Each in its own text box */}
              <div className="space-y-2 pt-2 border-t border-slate-200/50">
                <div className="flex justify-between items-center">
                  <label className="font-bold text-slate-700 text-xs">
                    Key Achievements & Responsibilities (Separate Textboxes)
                  </label>
                  <button
                    onClick={() => handleAddExpBullet(expIdx)}
                    className="text-blue-600 hover:text-blue-700 font-bold text-[11px] flex items-center gap-1"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Bullet</span>
                  </button>
                </div>

                {(exp.bullet_points || []).map((bullet: string, bIdx: number) => (
                  <div key={bIdx} className="flex items-center gap-2">
                    <span className="text-slate-400 font-bold text-xs pl-1">&bull;</span>
                    <input
                      type="text"
                      value={bullet}
                      onChange={(e) => handleUpdateExpBullet(expIdx, bIdx, e.target.value)}
                      placeholder="Describe accomplishment or responsibility..."
                      className="p-2 bg-white rounded-lg border border-slate-200 text-xs text-slate-800 flex-1"
                    />
                    <button
                      onClick={() => handleDeleteExpBullet(expIdx, bIdx)}
                      className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg"
                      title="Remove bullet"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* SECTION 4: KEY TECHNICAL PROJECTS (SEPARATE TEXTBOXES FOR TITLE, TECH & HIGHLIGHTS) */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <FolderGit2 className="w-4 h-4 text-purple-600" />
              4. Key Technical Projects ({projects.length} Projects)
            </h3>
            <p className="text-[11px] text-slate-400">
              Each project has separate text boxes for Project Title, Technologies, and individual Bullets.
            </p>
          </div>
          <button
            onClick={handleAddProject}
            className="px-4 py-2 rounded-xl bg-purple-50 text-purple-700 border border-purple-200 text-xs font-bold hover:bg-purple-100 flex items-center gap-1.5"
          >
            <Plus className="w-4 h-4" />
            <span>+ Add Project</span>
          </button>
        </div>

        <div className="space-y-6">
          {projects.map((proj, projIdx) => (
            <div key={projIdx} className="p-4 sm:p-5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-4">
              <div className="flex justify-between items-center border-b border-slate-200/60 pb-2">
                <span className="text-xs font-bold text-purple-700 bg-purple-100/70 px-2.5 py-0.5 rounded-md">
                  Project #{projIdx + 1}
                </span>
                <button
                  onClick={() => handleDeleteProject(projIdx)}
                  className="text-slate-400 hover:text-red-600 hover:bg-red-50 px-2 py-1 rounded-lg text-xs font-semibold flex items-center gap-1 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Remove Project</span>
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="font-bold text-slate-700 block mb-1">Project Name / Title</label>
                  <input
                    type="text"
                    value={proj.name || ''}
                    onChange={(e) => handleUpdateProject(projIdx, 'name', e.target.value)}
                    placeholder="e.g. Incremental Backup & Disaster Recovery Agent"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 font-semibold text-slate-900"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Technologies Used (comma separated)</label>
                  <input
                    type="text"
                    value={Array.isArray(proj.technologies) ? proj.technologies.join(', ') : (proj.technologies || '')}
                    onChange={(e) => {
                      const arr = e.target.value.split(',').map((t: string) => t.trim()).filter((t: string) => t);
                      handleUpdateProject(projIdx, 'technologies', arr);
                    }}
                    placeholder="e.g. React, Node.js, PostgreSQL, Figma, Python"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 font-mono text-purple-700"
                  />
                </div>
              </div>

              {/* Highlights - Each in its own text box */}
              <div className="space-y-2 pt-2 border-t border-slate-200/50">
                <div className="flex justify-between items-center">
                  <label className="font-bold text-slate-700 text-xs">
                    Project Architecture & Achievements (Separate Textboxes)
                  </label>
                  <button
                    onClick={() => handleAddProjHighlight(projIdx)}
                    className="text-purple-600 hover:text-purple-700 font-bold text-[11px] flex items-center gap-1"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Bullet</span>
                  </button>
                </div>

                {(proj.highlights || [proj.description]).map((h: string, hIdx: number) => (
                  <div key={hIdx} className="flex items-center gap-2">
                    <span className="text-slate-400 font-bold text-xs pl-1">&bull;</span>
                    <input
                      type="text"
                      value={h}
                      onChange={(e) => handleUpdateProjHighlight(projIdx, hIdx, e.target.value)}
                      placeholder="Describe problem, implementation, or result..."
                      className="p-2 bg-white rounded-lg border border-slate-200 text-xs text-slate-800 flex-1"
                    />
                    <button
                      onClick={() => handleDeleteProjHighlight(projIdx, hIdx)}
                      className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg"
                      title="Remove bullet"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* SECTION 5: EDUCATION (SEPARATE TEXTBOXES FOR DEGREE, INSTITUTION & YEARS) */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <GraduationCap className="w-4 h-4 text-emerald-600" />
              5. Education ({educations.length} Qualifications)
            </h3>
            <p className="text-[11px] text-slate-400">
              Each degree has separate text boxes for Degree Name, Institution, Start Year, and End Year.
            </p>
          </div>
          <button
            onClick={handleAddEducation}
            className="px-4 py-2 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-bold hover:bg-emerald-100 flex items-center gap-1.5"
          >
            <Plus className="w-4 h-4" />
            <span>+ Add Education</span>
          </button>
        </div>

        <div className="space-y-4">
          {educations.map((edu, eduIdx) => (
            <div key={eduIdx} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
              <div className="flex justify-between items-center border-b border-slate-200/60 pb-2">
                <span className="text-xs font-bold text-emerald-700 bg-emerald-100/70 px-2.5 py-0.5 rounded-md">
                  Qualification #{eduIdx + 1}
                </span>
                <button
                  onClick={() => handleDeleteEducation(eduIdx)}
                  className="text-slate-400 hover:text-red-600 hover:bg-red-50 px-2 py-1 rounded-lg text-xs font-semibold flex items-center gap-1 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Remove Education</span>
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div className="md:col-span-2">
                  <label className="font-bold text-slate-700 block mb-1">Degree / Qualification</label>
                  <input
                    type="text"
                    value={edu.degree || ''}
                    onChange={(e) => handleUpdateEducation(eduIdx, 'degree', e.target.value)}
                    placeholder="e.g. M.Sc. Computer Science"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 font-semibold text-slate-900"
                  />
                </div>

                <div className="md:col-span-2">
                  <label className="font-bold text-slate-700 block mb-1">Institution / University</label>
                  <input
                    type="text"
                    value={edu.institution || ''}
                    onChange={(e) => handleUpdateEducation(eduIdx, 'institution', e.target.value)}
                    placeholder="e.g. Patkar Varde College, Mumbai University"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Start Year</label>
                  <input
                    type="text"
                    value={edu.start_year || ''}
                    onChange={(e) => handleUpdateEducation(eduIdx, 'start_year', e.target.value)}
                    placeholder="e.g. 2024"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">End Year</label>
                  <input
                    type="text"
                    value={edu.end_year || ''}
                    onChange={(e) => handleUpdateEducation(eduIdx, 'end_year', e.target.value)}
                    placeholder="e.g. 2026"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* SECTION 6: PROFESSIONAL CERTIFICATIONS (SEPARATE TEXTBOXES & VERIFICATION LINK) */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <Award className="w-4 h-4 text-amber-600" />
              6. Professional Certifications ({certifications.length} Credentials)
            </h3>
            <p className="text-[11px] text-slate-400">
              Each certification has separate text boxes for Name, Issuing Authority, Year, and Credential / Verification Link.
            </p>
          </div>
          <button
            onClick={handleAddCertification}
            className="px-4 py-2 rounded-xl bg-amber-50 text-amber-700 border border-amber-200 text-xs font-bold hover:bg-amber-100 flex items-center gap-1.5"
          >
            <Plus className="w-4 h-4" />
            <span>+ Add Certification</span>
          </button>
        </div>

        <div className="space-y-4">
          {certifications.map((cert, certIdx) => (
            <div key={certIdx} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
              <div className="flex justify-between items-center border-b border-slate-200/60 pb-2">
                <span className="text-xs font-bold text-amber-700 bg-amber-100/70 px-2.5 py-0.5 rounded-md">
                  Credential #{certIdx + 1}
                </span>
                <button
                  onClick={() => handleDeleteCertification(certIdx)}
                  className="text-slate-400 hover:text-red-600 hover:bg-red-50 px-2 py-1 rounded-lg text-xs font-semibold flex items-center gap-1 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Remove Certification</span>
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div className="md:col-span-2">
                  <label className="font-bold text-slate-700 block mb-1">Certification Title</label>
                  <input
                    type="text"
                    value={cert.name || ''}
                    onChange={(e) => handleUpdateCertification(certIdx, 'name', e.target.value)}
                    placeholder="e.g. AWS Cloud Practitioner / Microsoft Azure AI Fundamentals"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 font-semibold text-slate-900"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Issuing Authority</label>
                  <input
                    type="text"
                    value={cert.issuer || ''}
                    onChange={(e) => handleUpdateCertification(certIdx, 'issuer', e.target.value)}
                    placeholder="e.g. Amazon Web Services / Microsoft"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-800"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Issue Year / Date</label>
                  <input
                    type="text"
                    value={cert.issue_date || ''}
                    onChange={(e) => handleUpdateCertification(certIdx, 'issue_date', e.target.value)}
                    placeholder="e.g. 2025"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700"
                  />
                </div>

                <div className="md:col-span-4">
                  <div className="flex justify-between items-center mb-1">
                    <label className="font-bold text-slate-700">Verification URL / Credential Link</label>
                    {cert.credential_url && (
                      <a
                        href={cert.credential_url.startsWith('http') ? cert.credential_url : `https://${cert.credential_url}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-amber-600 hover:underline text-[11px] flex items-center gap-1 font-semibold"
                      >
                        <ExternalLink className="w-3 h-3" />
                        <span>Test Certificate Link</span>
                      </a>
                    )}
                  </div>
                  <input
                    type="text"
                    value={cert.credential_url || ''}
                    onChange={(e) => handleUpdateCertification(certIdx, 'credential_url', e.target.value)}
                    placeholder="e.g. https://www.credly.com/badges/... or verification URL"
                    className="w-full p-2 bg-white rounded-lg border border-slate-200 text-slate-700 font-mono text-xs"
                  />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* SECTION 7: UNIVERSAL CAREER PAGE ANSWERS (AUTO-FILLED ON ALL PORTALS) */}
      <div className="bg-white p-5 sm:p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              7. Career Page Application Defaults (Joining, Auth, Military &amp; EEO)
            </h3>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Used automatically whenever JobOrbit fills Greenhouse, Lever, Workday, Keka, Ashby, or custom company career forms.
            </p>
          </div>
          <span className="text-[11px] text-emerald-700 font-semibold bg-emerald-50 px-2.5 py-0.5 rounded-md border border-emerald-200">
            Synced with Telegram &amp; Web Auto-Apply
          </span>
        </div>

        {/* Joining & Compensation */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3 text-xs">
          <div>
            <label className="font-bold text-slate-700 block mb-1">Available to Join</label>
            <select
              value={jobSiteAnswers.notice_period || 'Immediate'}
              onChange={(e) => {
                const v = e.target.value;
                updateJobAnswer('notice_period', v);
                if (v === 'Immediate') updateJobAnswer('notice_period_days', '0');
                else if (v.includes('15')) updateJobAnswer('notice_period_days', '15');
                else if (v.includes('30')) updateJobAnswer('notice_period_days', '30');
                else if (v.includes('60')) updateJobAnswer('notice_period_days', '60');
                else if (v.includes('90')) updateJobAnswer('notice_period_days', '90');
              }}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs font-semibold"
            >
              <option value="Immediate">Immediate / 0 Days</option>
              <option value="15 Days">15 Days</option>
              <option value="30 Days">30 Days</option>
              <option value="60 Days">60 Days</option>
              <option value="90 Days">90 Days</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Join Notice (Days)</label>
            <input
              type="number"
              min="0"
              value={jobSiteAnswers.notice_period_days ?? '0'}
              onChange={(e) => updateJobAnswer('notice_period_days', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs font-mono"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Currency</label>
            <select
              value={jobSiteAnswers.salary_currency || 'INR'}
              onChange={(e) => updateJobAnswer('salary_currency', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs font-semibold"
            >
              <option value="INR">INR (₹)</option>
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="GBP">GBP (£)</option>
              <option value="AED">AED</option>
              <option value="SGD">SGD</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Current Salary (Annual)</label>
            <input
              type="number"
              value={jobSiteAnswers.current_salary ?? 500000}
              onChange={(e) => updateJobAnswer('current_salary', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs font-mono"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Expected Salary (Annual)</label>
            <input
              type="number"
              value={jobSiteAnswers.expected_salary ?? 630000}
              onChange={(e) => updateJobAnswer('expected_salary', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs font-mono"
            />
          </div>
        </div>

        {/* Nationality, Authorization & Work Preferences */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs pt-2 border-t border-slate-100">
          <div>
            <label className="font-bold text-slate-700 block mb-1">Nationality / Citizenship</label>
            <input
              type="text"
              value={jobSiteAnswers.nationality || 'India'}
              onChange={(e) => updateJobAnswer('nationality', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Country of Residence</label>
            <input
              type="text"
              value={jobSiteAnswers.country || 'India'}
              onChange={(e) => updateJobAnswer('country', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            />
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Legally Authorized to Work?</label>
            <select
              value={jobSiteAnswers.legally_authorized_to_work || 'Yes'}
              onChange={(e) => updateJobAnswer('legally_authorized_to_work', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Yes">Yes</option>
              <option value="No">No</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Require Visa Sponsorship?</label>
            <select
              value={jobSiteAnswers.requires_visa_sponsorship || 'No'}
              onChange={(e) => updateJobAnswer('requires_visa_sponsorship', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Willing to Relocate?</label>
            <select
              value={jobSiteAnswers.willing_to_relocate || 'Yes'}
              onChange={(e) => updateJobAnswer('willing_to_relocate', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Yes">Yes</option>
              <option value="No">No</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Open to 5 Days On-Site?</label>
            <select
              value={jobSiteAnswers.open_to_five_days_onsite || 'Yes'}
              onChange={(e) => updateJobAnswer('open_to_five_days_onsite', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Yes">Yes</option>
              <option value="No">No</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Shifts / On-Call Support?</label>
            <select
              value={jobSiteAnswers.willing_for_shifts_oncall || 'Yes'}
              onChange={(e) => updateJobAnswer('willing_for_shifts_oncall', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Yes">Yes</option>
              <option value="No">No</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">How Did You Hear About Us?</label>
            <input
              type="text"
              value={jobSiteAnswers.how_did_you_hear || 'Company Career Website'}
              onChange={(e) => updateJobAnswer('how_did_you_hear', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            />
          </div>
        </div>

        {/* Statutory, Military & Background Declarations */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs pt-2 border-t border-slate-100">
          <div>
            <label className="font-bold text-slate-700 block mb-1">Served in Military / Veteran?</label>
            <select
              value={jobSiteAnswers.military_veteran || 'No'}
              onChange={(e) => updateJobAnswer('military_veteran', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
              <option value="Decline to self-identify">Decline to self-identify</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Current/Former Govt Employee?</label>
            <select
              value={jobSiteAnswers.government_employed || 'No'}
              onChange={(e) => updateJobAnswer('government_employed', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Active Security Clearance?</label>
            <select
              value={jobSiteAnswers.security_clearance || 'No'}
              onChange={(e) => updateJobAnswer('security_clearance', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Non-Compete / Convictions?</label>
            <select
              value={jobSiteAnswers.non_compete_or_convictions || 'No'}
              onChange={(e) => updateJobAnswer('non_compete_or_convictions', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Background Check Consent?</label>
            <select
              value={jobSiteAnswers.background_check_consent || 'Yes'}
              onChange={(e) => updateJobAnswer('background_check_consent', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Yes">Yes</option>
              <option value="No">No</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">At Least 18 Years Old?</label>
            <select
              value={jobSiteAnswers.over_18 || 'Yes'}
              onChange={(e) => updateJobAnswer('over_18', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Yes">Yes</option>
              <option value="No">No</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Previously Worked Here?</label>
            <select
              value={jobSiteAnswers.previously_worked_at_company || 'No'}
              onChange={(e) => updateJobAnswer('previously_worked_at_company', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Relatives / Friends Working Here?</label>
            <select
              value={jobSiteAnswers.relatives_at_company || 'No'}
              onChange={(e) => updateJobAnswer('relatives_at_company', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>
        </div>

        {/* Voluntary EEO Self-Identification */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs pt-2 border-t border-slate-100">
          <div>
            <label className="font-bold text-slate-700 block mb-1">Gender (Voluntary EEO)</label>
            <select
              value={jobSiteAnswers.gender || 'Decline to self-identify'}
              onChange={(e) => updateJobAnswer('gender', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Decline to self-identify">Decline to self-identify</option>
              <option value="Male">Male</option>
              <option value="Female">Female</option>
              <option value="Non-binary">Non-binary</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Ethnicity / Race (EEO)</label>
            <select
              value={jobSiteAnswers.ethnicity || 'Decline to self-identify'}
              onChange={(e) => updateJobAnswer('ethnicity', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Decline to self-identify">Decline to self-identify</option>
              <option value="Asian">Asian</option>
              <option value="Hispanic or Latino">Hispanic or Latino</option>
              <option value="White">White</option>
              <option value="Black or African American">Black or African American</option>
              <option value="Two or More Races">Two or More Races</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">Disability Status (EEO)</label>
            <select
              value={jobSiteAnswers.disability_status || 'Decline to self-identify'}
              onChange={(e) => updateJobAnswer('disability_status', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Decline to self-identify">Decline to self-identify</option>
              <option value="No, I do not have a disability">No, I do not have a disability</option>
              <option value="Yes, I have a disability">Yes, I have a disability</option>
            </select>
          </div>

          <div>
            <label className="font-bold text-slate-700 block mb-1">LGBTQ+ Disclosure (EEO)</label>
            <select
              value={jobSiteAnswers.lgbtq_status || 'Decline to self-identify'}
              onChange={(e) => updateJobAnswer('lgbtq_status', e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-xs"
            >
              <option value="Decline to self-identify">Decline to self-identify</option>
              <option value="No">No</option>
              <option value="Yes">Yes</option>
            </select>
          </div>
        </div>
      </div>

      {/* Floating Bottom Save Bar */}
      <div className="fixed bottom-4 left-1/2 -translate-x-1/2 z-40 bg-slate-900/95 text-white px-6 py-3 rounded-2xl shadow-2xl backdrop-blur-md flex items-center gap-4 border border-slate-700">
        <span className="text-xs text-slate-300 hidden sm:inline">
          Editing candidate profile for <strong className="text-white">{fullName}</strong>
        </span>
        <button
          onClick={handleSaveProfile}
          disabled={saving}
          className="px-5 py-2 bg-blue-600 hover:bg-blue-500 rounded-xl text-xs font-bold text-white transition flex items-center gap-2 shadow-lg shadow-blue-600/30 disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          <span>{saving ? 'Saving Profile...' : 'Save All Changes'}</span>
        </button>
      </div>
    </div>
  );
}
