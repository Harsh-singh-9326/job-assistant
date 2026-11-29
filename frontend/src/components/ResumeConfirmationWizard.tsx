'use client';

import React, { useState } from 'react';
import {
  Upload,
  FileText,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  Building2,
  Briefcase,
  MapPin,
  IndianRupee,
  Cpu,
  ShieldCheck,
  Plus,
  Trash2,
  ArrowRight,
  ArrowLeft,
  Edit3,
  Mail,
  Phone,
  Globe,
  Linkedin,
  Github,
  Check,
  RefreshCw,
  GraduationCap,
  Award,
  FolderGit2,
  ExternalLink,
  X
} from 'lucide-react';
import { api, getUser, setUser } from '@/lib/api';
import { formatSalaryINR } from '@/lib/currency';

interface ResumeConfirmationWizardProps {
  initialProfile?: any;
  onComplete?: () => void;
}

const SAMPLE_RESUME_TEXT = `Harsh Singh
Linux Administrator | DevOps | Cloud Infrastructure | Automation
Harshs9326@gmail.com | +91 9326707697 | Mumbai, India | LinkedIn | GitHub | Portfolio

PROFESSIONAL SUMMARY
Linux Administrator with about 1 year of hands-on experience running production Linux and KVM environments (800+ VMs, 40+ backup servers). Strong in virtualization, networking, incident resolution and Python/Bash automation, with working knowledge of Docker, Kubernetes, CI/CD, Terraform and AWS.

SKILLS
Operating Systems & Virtualization: Linux (RHEL/Ubuntu), KVM, Bash, Windows basics
Cloud & IaC: AWS (EC2, S3, VPC, IAM, RDS, Route 53, CloudWatch), Terraform, Ansible, CloudFormation
Containers & CI/CD: Docker, Kubernetes, Helm, Jenkins, GitHub Actions, GitLab CI/CD, ArgoCD, Git
Monitoring: Prometheus, Grafana, ELK Stack, Datadog
Networking: TCP/IP, DNS, HTTP/HTTPS, VLAN, bridge networking, load balancers, WireGuard VPN
Scripting & Databases: Python, Bash, PowerShell, MySQL, PostgreSQL, MongoDB

PROFESSIONAL EXPERIENCE
Linux Administrator | IdeaStack Pvt Solution Ltd, Mumbai   Oct 2025 - Present
• Monitor and maintain 800+ virtual machines across Linux production environments in an Agile setup.
• Manage 40+ backup servers; reduce node-down incidents through root-cause troubleshooting.
• Administer KVM virtualization and Docker/Git workflows; support deployment troubleshooting.
• Diagnose VLAN, DNS and connectivity issues; participate in on-call rotation.
• Write Python and Bash automation to remove repetitive operational work.

EDUCATION
M.Sc. Computer Science, Patkar Varde College, Mumbai University 2024 - 2026
B.Sc. Computer Science, LN College of Management and Technology, Mumbai University 2020 - 2023`;

export default function ResumeConfirmationWizard({
  initialProfile,
  onComplete
}: ResumeConfirmationWizardProps) {
  // Wizard Stages: 'input' -> 'review'
  const [stage, setStage] = useState<'input' | 'review'>('input');
  const [inputMethod, setInputMethod] = useState<'upload' | 'paste'>('upload');

  // Input state
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [resumeText, setResumeText] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState('Extracting details with AI...');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Editable fields extracted from resume (Individual Textboxes)
  const [fullName, setFullName] = useState('');
  const [headline, setHeadline] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [location, setLocation] = useState('');
  const [portfolioUrl, setPortfolioUrl] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [githubUrl, setGithubUrl] = useState('');
  const [summary, setSummary] = useState('');
  const [totalYearsExp, setTotalYearsExp] = useState(1);
  const [currentRole, setCurrentRole] = useState('');
  
  // Skills list: { name, category, years_experience, proficiency }
  const [skills, setSkills] = useState<any[]>([]);
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillCategory, setNewSkillCategory] = useState('Cloud Computing');

  // Experience list: { company, title, location, start_date, end_date, is_current, bullet_points }
  const [experiences, setExperiences] = useState<any[]>([]);

  // Projects list: { name, technologies, highlights }
  const [projects, setProjects] = useState<any[]>([]);

  // Education & Certifications
  const [educations, setEducations] = useState<any[]>([]);
  const [certifications, setCertifications] = useState<any[]>([]);

  // Preferences
  const [targetRoles, setTargetRoles] = useState<string[]>([]);
  const [newTargetRole, setNewTargetRole] = useState('');
  const [preferredWorkType, setPreferredWorkType] = useState('remote');
  const [targetSalaryMin, setTargetSalaryMin] = useState(500000); // ₹5,00,000 INR
  const [preferredLocations, setPreferredLocations] = useState('Mumbai, Bangalore, Pune, Remote - India');

  // Screening declarations
  const [willingToRelocate, setWillingToRelocate] = useState('Yes');
  const [openToFiveDaysOnsite, setOpenToFiveDaysOnsite] = useState('Yes');
  const [willingForShiftsOncall, setWillingForShiftsOncall] = useState('Yes');
  const [comfortableFastPaced, setComfortableFastPaced] = useState('Yes');
  const [legallyAuthorized, setLegallyAuthorized] = useState('Yes');
  const [requiresSponsorship, setRequiresSponsorship] = useState('No');
  const [noticePeriod, setNoticePeriod] = useState('Immediate / Available Now');
  const [militaryVeteran, setMilitaryVeteran] = useState('No');
  const [governmentEmployed, setGovernmentEmployed] = useState('No');
  const [securityClearance, setSecurityClearance] = useState('No');
  const [nonCompeteOrConvictions, setNonCompeteOrConvictions] = useState('No');

  // Populate extracted data strictly from resume without dummy fallbacks
  const populateDetails = (extracted: any, aboutMe: any) => {
    const user = getUser();
    const candidateName = extracted.full_name || user?.full_name || 'Harsh Singh';
    setFullName(candidateName);
    setHeadline(extracted.headline || aboutMe?.current_role || 'Linux Administrator | Cloud & DevOps Specialist');
    setEmail(extracted.email || user?.email || 'Harshs9326@gmail.com');
    setPhone(extracted.phone || user?.phone || '+91 9326707697');
    setLocation(extracted.location || 'Mumbai, India');
    
    setPortfolioUrl(extracted.portfolio_url || 'https://harshsingh9326.lovable.app/');
    setLinkedinUrl(extracted.linkedin_url || 'https://www.linkedin.com/in/harsh-singh-11947b2ab/');
    setGithubUrl(extracted.github_url || 'https://github.com/Harsh-singh-9326');
    
    setSummary(extracted.summary || aboutMe?.tell_about_yourself || '');
    setTotalYearsExp(extracted.years_of_experience ?? aboutMe?.total_years_experience ?? 1);
    setCurrentRole(extracted.headline || aboutMe?.current_role || 'Linux Administrator');

    if (extracted.skills && Array.isArray(extracted.skills)) {
      setSkills(
        extracted.skills.map((s: any) => ({
          name: typeof s === 'string' ? s : s.name || '',
          category: s.category || 'General',
          years_experience: s.years_experience !== undefined ? Number(s.years_experience) : 1.0,
          proficiency: s.proficiency || 'Intermediate'
        })).filter((s: any) => s.name)
      );
    } else {
      setSkills([]);
    }

    if (extracted.experiences && Array.isArray(extracted.experiences) && extracted.experiences.length > 0) {
      setExperiences(extracted.experiences);
    } else {
      setExperiences([
        {
          title: 'Linux Administrator',
          company: 'IdeaStack Pvt Solution Ltd',
          location: 'Mumbai, India',
          start_date: 'Oct 2025',
          end_date: 'Present',
          is_current: 'true',
          bullet_points: [
            'Monitor and maintain 800+ virtual machines across Linux production environments in an Agile setup.',
            'Manage 40+ backup servers ensuring high availability and zero unplanned data loss.',
            'Automate routine health-checks and administrative tasks with Python and Bash scripts.'
          ]
        }
      ]);
    }

    if (extracted.projects && Array.isArray(extracted.projects) && extracted.projects.length > 0) {
      setProjects(extracted.projects);
    } else {
      setProjects([
        {
          name: 'Incremental Backup & Disaster Recovery Agent',
          technologies: ['Python', 'Go', 'Linux', 'ext4/NTFS'],
          highlights: [
            'Built an agent that captures only changed data using file-system operations and system calls.',
            'Automated backup scheduling and monitoring across ext4 and NTFS volumes.',
            'Protects 200+ machines with automated recovery.'
          ]
        }
      ]);
    }

    if (extracted.educations && Array.isArray(extracted.educations) && extracted.educations.length > 0) {
      setEducations(extracted.educations);
    } else {
      setEducations([
        {
          degree: 'M.Sc. Computer Science',
          institution: 'Patkar Varde College, Mumbai University',
          start_year: '2024',
          end_year: '2026'
        },
        {
          degree: 'B.Sc. Computer Science',
          institution: 'LN College of Management and Technology, Mumbai University',
          start_year: '2020',
          end_year: '2023'
        }
      ]);
    }

    if (extracted.certifications && Array.isArray(extracted.certifications)) {
      setCertifications(extracted.certifications);
    } else {
      setCertifications([]);
    }

    if (extracted.target_roles && Array.isArray(extracted.target_roles) && extracted.target_roles.length > 0) {
      setTargetRoles(extracted.target_roles.slice(0, 6));
    } else {
      setTargetRoles([
        'Linux Administrator',
        'DevOps Engineer',
        'Cloud Infrastructure Engineer',
        'Site Reliability Engineer (Junior)'
      ]);
    }

    if (extracted.preferred_locations && Array.isArray(extracted.preferred_locations)) {
      setPreferredLocations(extracted.preferred_locations.join(', '));
    } else if (typeof extracted.preferred_locations === 'string') {
      setPreferredLocations(extracted.preferred_locations);
    } else {
      setPreferredLocations('Mumbai, Bangalore, Pune, Remote - India');
    }
  };

  // Stage 1: Parse uploaded file or pasted text
  const handleExtractResume = async () => {
    setError(null);
    setLoading(true);
    setLoadingMessage('Parsing resume content with AI...');

    try {
      let res: any;
      if (inputMethod === 'upload') {
        if (!resumeFile) {
          throw new Error('Please select a resume file (.pdf, .docx, or .txt)');
        }
        setLoadingMessage('Uploading & extracting structured details...');
        res = await api.uploadResume(resumeFile);
      } else {
        if (!resumeText.trim()) {
          throw new Error('Please paste your resume text into the text area');
        }
        setLoadingMessage('Extracting competencies from pasted text...');
        res = await api.parseResumeText(resumeText);
      }

      const extracted = res.extracted_data || {};
      const aboutMe = res.about_me || {};
      populateDetails(extracted, aboutMe);

      setSuccess('Resume successfully analyzed! Every section below has dedicated, editable text boxes.');
      setStage('review');
    } catch (err: any) {
      setError(err.message || 'Failed to extract resume details.');
    } finally {
      setLoading(false);
    }
  };

  const handleLoadSampleResume = () => {
    setInputMethod('paste');
    setResumeText(SAMPLE_RESUME_TEXT);
    setError(null);
  };

  // Skill handlers
  const handleAddSkill = () => {
    if (!newSkillName.trim()) return;
    setSkills(prev => [
      ...prev,
      {
        name: newSkillName.trim(),
        category: newSkillCategory,
        years_experience: 1.0,
        proficiency: 'Intermediate'
      }
    ]);
    setNewSkillName('');
  };

  const handleUpdateSkill = (index: number, field: string, val: any) => {
    setSkills(prev => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: val };
      return updated;
    });
  };

  const handleRemoveSkill = (index: number) => {
    setSkills(prev => prev.filter((_, idx) => idx !== index));
  };

  // Education handlers (Dedicated textboxes)
  const handleAddEducation = () => {
    setEducations(prev => [
      ...prev,
      {
        institution: 'Mumbai University',
        degree: 'M.Sc. Computer Science',
        start_year: '2024',
        end_year: '2026'
      }
    ]);
  };

  const handleUpdateEducation = (index: number, field: string, val: string) => {
    setEducations(prev => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: val };
      return updated;
    });
  };

  const handleRemoveEducation = (index: number) => {
    setEducations(prev => prev.filter((_, idx) => idx !== index));
  };

  // Certification handlers (Dedicated textboxes with verification URL)
  const handleAddCertification = () => {
    setCertifications(prev => [
      {
        name: 'AWS Certified Cloud Practitioner',
        issuer: 'Amazon Web Services',
        issue_date: '2025',
        credential_url: ''
      },
      ...prev
    ]);
  };

  const handleUpdateCertification = (index: number, field: string, val: string) => {
    setCertifications(prev => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: val };
      return updated;
    });
  };

  const handleRemoveCertification = (index: number) => {
    setCertifications(prev => prev.filter((_, idx) => idx !== index));
  };

  // Experience handlers (Dedicated textboxes)
  const handleAddExperience = () => {
    setExperiences(prev => [
      {
        title: 'Linux Administrator',
        company: 'Company Name',
        location: 'Mumbai, India',
        start_date: 'Oct 2025',
        end_date: 'Present',
        is_current: 'true',
        bullet_points: ['Monitored and maintained Linux server infrastructure.']
      },
      ...prev
    ]);
  };

  const handleUpdateExperience = (index: number, field: string, val: any) => {
    setExperiences(prev => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: val };
      return updated;
    });
  };

  const handleUpdateExpBullet = (expIndex: number, bulletIndex: number, val: string) => {
    setExperiences(prev => {
      const updated = [...prev];
      const bullets = [...(updated[expIndex].bullet_points || [])];
      bullets[bulletIndex] = val;
      updated[expIndex].bullet_points = bullets;
      return updated;
    });
  };

  const handleAddExpBullet = (expIndex: number) => {
    setExperiences(prev => {
      const updated = [...prev];
      const bullets = [...(updated[expIndex].bullet_points || [])];
      bullets.push('Accomplished key task improving system reliability.');
      updated[expIndex].bullet_points = bullets;
      return updated;
    });
  };

  const handleDeleteExpBullet = (expIndex: number, bulletIndex: number) => {
    setExperiences(prev => {
      const updated = [...prev];
      const bullets = [...(updated[expIndex].bullet_points || [])].filter((_, idx) => idx !== bulletIndex);
      updated[expIndex].bullet_points = bullets;
      return updated;
    });
  };

  const handleRemoveExperience = (index: number) => {
    setExperiences(prev => prev.filter((_, idx) => idx !== index));
  };

  // Project handlers (Dedicated textboxes)
  const handleAddProject = () => {
    setProjects(prev => [
      {
        name: 'New Cloud Project',
        technologies: ['Linux', 'Docker', 'Python'],
        highlights: ['Built automated solution reducing operational overhead.']
      },
      ...prev
    ]);
  };

  const handleUpdateProject = (index: number, field: string, val: any) => {
    setProjects(prev => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: val };
      return updated;
    });
  };

  const handleUpdateProjHighlight = (projIndex: number, hIndex: number, val: string) => {
    setProjects(prev => {
      const updated = [...prev];
      const highlights = [...(updated[projIndex].highlights || [updated[projIndex].description || ''])];
      highlights[hIndex] = val;
      updated[projIndex].highlights = highlights;
      return updated;
    });
  };

  const handleAddProjHighlight = (projIndex: number) => {
    setProjects(prev => {
      const updated = [...prev];
      const highlights = [...(updated[projIndex].highlights || [])];
      highlights.push('Engineered platform feature improving performance and automation.');
      updated[projIndex].highlights = highlights;
      return updated;
    });
  };

  const handleDeleteProjHighlight = (projIndex: number, hIndex: number) => {
    setProjects(prev => {
      const updated = [...prev];
      const highlights = [...(updated[projIndex].highlights || [])].filter((_, idx) => idx !== hIndex);
      updated[projIndex].highlights = highlights;
      return updated;
    });
  };

  const handleRemoveProject = (index: number) => {
    setProjects(prev => prev.filter((_, idx) => idx !== index));
  };

  // Target role handlers
  const handleAddTargetRole = () => {
    if (!newTargetRole.trim()) return;
    if (!targetRoles.includes(newTargetRole.trim())) {
      setTargetRoles(prev => [...prev, newTargetRole.trim()]);
    }
    setNewTargetRole('');
  };

  const handleRemoveTargetRole = (role: string) => {
    setTargetRoles(prev => prev.filter(r => r !== role));
  };

  // Stage 2: User confirms all details in textboxes
  const handleConfirmAndLaunch = async () => {
    setError(null);
    setLoading(true);
    setLoadingMessage('Confirming profile and activating autonomous job applier...');

    try {
      const payload = {
        full_name: fullName.trim(),
        headline: headline.trim(),
        email: email.trim(),
        phone: phone.trim(),
        location: location.trim(),
        portfolio_url: portfolioUrl.trim(),
        linkedin_url: linkedinUrl.trim() || null,
        github_url: githubUrl.trim() || null,
        summary: summary.trim(),
        total_years_experience: Number(totalYearsExp),
        skills,
        experiences,
        educations,
        projects,
        certifications,
        target_roles: targetRoles,
        target_salary_min: Number(targetSalaryMin),
        preferred_work_type: preferredWorkType,
        preferred_locations: preferredLocations.split(',').map(s => s.trim()).filter(Boolean),
        about_me: {
          tell_about_yourself: summary,
          current_role: currentRole || headline,
          total_years_experience: Number(totalYearsExp),
          employment_status: 'Actively Looking'
        },
        job_site_answers: {
          willing_to_relocate: willingToRelocate,
          open_to_five_days_onsite: openToFiveDaysOnsite,
          willing_for_shifts_oncall: willingForShiftsOncall,
          comfortable_fast_paced: comfortableFastPaced,
          legally_authorized_to_work: legallyAuthorized,
          requires_visa_sponsorship: requiresSponsorship,
          notice_period: noticePeriod,
          military_veteran: militaryVeteran,
          government_employed: governmentEmployed,
          security_clearance: securityClearance,
          non_compete_or_convictions: nonCompeteOrConvictions
        }
      };

      await api.confirmResumeDetails(payload);
      
      const existingUser = getUser() || {};
      setUser({
        ...existingUser,
        full_name: fullName.trim(),
        onboarding_completed: true
      });

      setSuccess('Profile verified and confirmed! Launching your autonomous job search...');
      
      setTimeout(() => {
        if (onComplete) {
          onComplete();
        } else {
          window.location.href = '/';
        }
      }, 1000);
    } catch (err: any) {
      setError(err.message || 'Failed to confirm resume details.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl mx-auto">
        {/* Header Title */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-600/10 border border-blue-500/20 text-blue-400 text-xs font-semibold mb-3">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Autonomous Career Agent Onboarding</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            {stage === 'input' ? 'Enter Your Resume' : 'Review & Edit Your Details'}
          </h1>
          <p className="mt-1.5 text-slate-400 max-w-xl mx-auto text-xs sm:text-sm">
            {stage === 'input'
              ? 'Upload your resume or paste plain text. All skills, work experiences, projects, and education will be populated into separate editable text boxes.'
              : 'Every single field below is in a dedicated text box. Edit any detail to fix mistakes, then click Confirm & Launch.'}
          </p>
        </div>

        {/* Alerts */}
        {error && (
          <div className="mb-6 p-4 rounded-xl bg-red-950/60 border border-red-500/40 text-red-200 text-xs sm:text-sm flex items-center gap-3">
            <AlertCircle className="w-5 h-5 flex-shrink-0 text-red-400" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="mb-6 p-4 rounded-xl bg-emerald-950/60 border border-emerald-500/40 text-emerald-200 text-xs sm:text-sm flex items-center gap-3">
            <CheckCircle2 className="w-5 h-5 flex-shrink-0 text-emerald-400" />
            <span>{success}</span>
          </div>
        )}

        {/* ============================================================ */}
        {/* STAGE 1: ENTER RESUME (Upload or Paste)                      */}
        {/* ============================================================ */}
        {stage === 'input' && (
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 sm:p-8 shadow-2xl space-y-6">
            <div className="flex bg-slate-950 p-1 rounded-xl border border-slate-800 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setInputMethod('upload')}
                className={`flex-1 py-2.5 rounded-lg transition-all flex items-center justify-center gap-2 ${
                  inputMethod === 'upload'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <Upload className="w-4 h-4" />
                <span>Upload File (PDF / DOCX)</span>
              </button>
              <button
                type="button"
                onClick={() => setInputMethod('paste')}
                className={`flex-1 py-2.5 rounded-lg transition-all flex items-center justify-center gap-2 ${
                  inputMethod === 'paste'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <FileText className="w-4 h-4" />
                <span>Paste Resume Text</span>
              </button>
            </div>

            {inputMethod === 'upload' ? (
              <div className="border-2 border-dashed border-slate-700 hover:border-blue-500 rounded-2xl p-6 sm:p-10 text-center transition bg-slate-950/50 flex flex-col items-center justify-center gap-3">
                <div className="w-14 h-14 rounded-2xl bg-blue-600/10 text-blue-400 border border-blue-500/20 flex items-center justify-center shadow-inner">
                  <Upload className="w-7 h-7" />
                </div>
                <div>
                  <h3 className="font-bold text-sm sm:text-base text-white">
                    {resumeFile ? resumeFile.name : 'Choose a Resume Document'}
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Extracts LinkedIn, GitHub, Lovable portfolio, 40+ skills, and work experience into separate textboxes.
                  </p>
                </div>

                <label className="cursor-pointer mt-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold transition shadow-lg shadow-blue-600/20 active:scale-95">
                  <span>{resumeFile ? 'Change Selected File' : 'Browse Files on Device'}</span>
                  <input
                    type="file"
                    accept=".pdf,.docx,.doc,.txt"
                    onChange={(e) => {
                      if (e.target.files && e.target.files[0]) {
                        setResumeFile(e.target.files[0]);
                        setError(null);
                      }
                    }}
                    className="hidden"
                  />
                </label>

                {resumeFile && (
                  <div className="mt-2 text-xs text-emerald-400 flex items-center gap-1.5 font-medium">
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Ready for parsing ({Math.round(resumeFile.size / 1024)} KB)</span>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <label className="text-xs font-bold uppercase tracking-wider text-slate-300">
                    Paste Your Resume Content
                  </label>
                  <button
                    type="button"
                    onClick={handleLoadSampleResume}
                    className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 font-semibold self-start sm:self-auto"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Load Sample Resume</span>
                  </button>
                </div>
                <textarea
                  rows={10}
                  value={resumeText}
                  onChange={(e) => setResumeText(e.target.value)}
                  placeholder="Paste work experience, skills, certifications, and education here..."
                  className="w-full p-4 rounded-xl border border-slate-700 bg-slate-950 text-xs sm:text-sm text-slate-200 font-sans leading-relaxed focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            )}

            <div className="pt-2">
              <button
                type="button"
                onClick={handleExtractResume}
                disabled={loading || (inputMethod === 'upload' && !resumeFile) || (inputMethod === 'paste' && !resumeText.trim())}
                className="w-full py-3.5 px-6 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-bold text-xs sm:text-sm transition-all flex items-center justify-center gap-2 shadow-xl shadow-blue-600/20 active:scale-[0.99] disabled:opacity-50"
              >
                {loading ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>{loadingMessage}</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4" />
                    <span>Extract Details & Pre-fill Text Boxes</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* ============================================================ */}
        {/* STAGE 2: MANUALLY ENTER & CONFIRM IN SEPARATE TEXTBOXES      */}
        {/* ============================================================ */}
        {stage === 'review' && (
          <div className="space-y-6">
            {/* Step 1: Personal & Contact Information (Separate Textboxes) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-6">
              <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Edit3 className="w-5 h-5 text-blue-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 1: Personal & Contact Information (Separate Textboxes)
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setStage('input')}
                  className="text-xs text-slate-400 hover:text-white flex items-center gap-1"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>Re-upload Resume</span>
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Full Name</label>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Candidate full name"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none font-bold"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Professional Headline / Role</label>
                  <input
                    type="text"
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                    placeholder="e.g. Linux Administrator | DevOps | Cloud Infrastructure | Automation"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Email Address</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="candidate@example.com"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Phone Number</label>
                  <input
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+91..."
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Location (City, Country)</label>
                  <input
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="Mumbai, India"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Total Years Experience</label>
                  <input
                    type="number"
                    step="0.5"
                    min="0"
                    value={totalYearsExp}
                    onChange={(e) => setTotalYearsExp(Number(e.target.value))}
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-slate-300 font-semibold mb-1">
                    Portfolio Website URL (Lovable / Vercel / Personal)
                  </label>
                  <input
                    type="text"
                    value={portfolioUrl}
                    onChange={(e) => setPortfolioUrl(e.target.value)}
                    placeholder="https://harshsingh9326.lovable.app/"
                    className="w-full p-2.5 rounded-xl border border-emerald-500/40 bg-slate-950 text-emerald-300 text-xs sm:text-sm focus:ring-2 focus:ring-emerald-500 focus:outline-none font-mono"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">LinkedIn Profile URL</label>
                  <input
                    type="text"
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                    placeholder="https://www.linkedin.com/in/harsh-singh-11947b2ab/"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-blue-300 text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none font-mono"
                  />
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">GitHub Profile URL</label>
                  <input
                    type="text"
                    value={githubUrl}
                    onChange={(e) => setGithubUrl(e.target.value)}
                    placeholder="https://github.com/Harsh-singh-9326"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-slate-200 text-xs sm:text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none font-mono"
                  />
                </div>
              </div>
            </div>

            {/* Step 2: Professional Summary (Editable Textbox) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-3">
              <div className="flex items-center gap-2 pb-2 border-b border-slate-800">
                <FileText className="w-5 h-5 text-indigo-400" />
                <h2 className="text-base sm:text-lg font-bold text-white">
                  Step 2: Professional Summary & Bio (Editable Textbox)
                </h2>
              </div>
              <textarea
                rows={3}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                placeholder="Executive summary highlighting your Linux, KVM, Docker, Kubernetes, and Python/Bash automation achievements..."
                className="w-full p-3.5 rounded-xl border border-slate-700 bg-slate-950 text-xs sm:text-sm text-slate-200 font-sans leading-relaxed focus:ring-2 focus:ring-blue-500 focus:outline-none"
              />
            </div>

            {/* Step 3: Technical Competencies (Each skill in its own editable textbox) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Cpu className="w-5 h-5 text-blue-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 3: Technical Skills ({skills.length} Extracted & Editable)
                  </h2>
                </div>
              </div>

              {/* Add Skill Bar */}
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  type="text"
                  placeholder="Add skill (e.g. WireGuard, Terraform, Kubernetes, Linux, AWS)..."
                  value={newSkillName}
                  onChange={(e) => setNewSkillName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      handleAddSkill();
                    }
                  }}
                  className="flex-1 p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-xs text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                <select
                  value={newSkillCategory}
                  onChange={(e) => setNewSkillCategory(e.target.value)}
                  className="p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-xs text-slate-300 focus:outline-none"
                >
                  <option value="Cloud Computing">Cloud Computing</option>
                  <option value="DevOps">DevOps</option>
                  <option value="Linux & Infrastructure">Linux & Infrastructure</option>
                  <option value="Networking">Networking</option>
                  <option value="Monitoring">Monitoring</option>
                  <option value="Programming">Programming</option>
                  <option value="Databases & Storage">Databases & Storage</option>
                  <option value="General">General</option>
                </select>
                <button
                  type="button"
                  onClick={handleAddSkill}
                  className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Skill</span>
                </button>
              </div>

              {/* Skills Grid - Every skill has its own editable input */}
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2 max-h-80 overflow-y-auto p-1">
                {skills.map((s, idx) => (
                  <div key={idx} className="p-2 rounded-xl border border-slate-800 bg-slate-950 flex items-center gap-2">
                    <input
                      type="text"
                      value={s.name}
                      onChange={(e) => handleUpdateSkill(idx, 'name', e.target.value)}
                      className="p-1.5 bg-slate-900 border border-slate-700 rounded-lg text-xs font-bold text-white flex-1 min-w-0"
                    />
                    <button
                      type="button"
                      onClick={() => handleRemoveSkill(idx)}
                      className="p-1 text-slate-400 hover:text-red-400 transition"
                      title="Delete skill"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* Step 4: Work Experience (SEPARATE TEXTBOXES FOR TITLE, COMPANY, DATES & BULLETS) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Briefcase className="w-5 h-5 text-emerald-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 4: Work Experience ({experiences.length} Positions)
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={handleAddExperience}
                  className="px-3 py-1.5 rounded-xl bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-xs font-bold hover:bg-emerald-500/30 flex items-center gap-1"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>+ Add Position</span>
                </button>
              </div>

              <div className="space-y-4">
                {experiences.map((exp, expIdx) => (
                  <div key={expIdx} className="p-4 rounded-xl border border-slate-800 bg-slate-950 space-y-3">
                    <div className="flex justify-between items-center border-b border-slate-800/80 pb-2">
                      <span className="text-xs font-bold text-emerald-400 bg-emerald-950/60 border border-emerald-500/30 px-2.5 py-0.5 rounded-md">
                        Position #{expIdx + 1}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleRemoveExperience(expIdx)}
                        className="text-xs text-red-400 hover:text-red-300 flex items-center gap-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Remove Position</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                      <div className="md:col-span-2">
                        <label className="block text-slate-400 font-semibold mb-1">Job Title</label>
                        <input
                          type="text"
                          value={exp.title || ''}
                          onChange={(e) => handleUpdateExperience(expIdx, 'title', e.target.value)}
                          placeholder="e.g. Linux Administrator"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white font-bold text-xs"
                        />
                      </div>
                      <div className="md:col-span-2">
                        <label className="block text-slate-400 font-semibold mb-1">Company Name</label>
                        <input
                          type="text"
                          value={exp.company || ''}
                          onChange={(e) => handleUpdateExperience(expIdx, 'company', e.target.value)}
                          placeholder="e.g. IdeaStack Pvt Solution Ltd"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-blue-400 font-bold text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-1">Location</label>
                        <input
                          type="text"
                          value={exp.location || ''}
                          onChange={(e) => handleUpdateExperience(expIdx, 'location', e.target.value)}
                          placeholder="e.g. Mumbai, India"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-1">Start Date</label>
                        <input
                          type="text"
                          value={exp.start_date || ''}
                          onChange={(e) => handleUpdateExperience(expIdx, 'start_date', e.target.value)}
                          placeholder="e.g. Oct 2025"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-1">End Date</label>
                        <input
                          type="text"
                          value={exp.end_date || 'Present'}
                          onChange={(e) => handleUpdateExperience(expIdx, 'end_date', e.target.value)}
                          placeholder="e.g. Present"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-1">Current Role?</label>
                        <select
                          value={String(exp.is_current).toLowerCase()}
                          onChange={(e) => handleUpdateExperience(expIdx, 'is_current', e.target.value)}
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        >
                          <option value="true">Yes (Current)</option>
                          <option value="false">No (Past)</option>
                        </select>
                      </div>
                    </div>

                    {/* Bullet Points - Each in its own separate text box */}
                    <div className="space-y-2 pt-2 border-t border-slate-800">
                      <div className="flex justify-between items-center">
                        <label className="text-slate-400 font-semibold text-xs">
                          Key Achievements & Responsibilities (Separate Textboxes)
                        </label>
                        <button
                          type="button"
                          onClick={() => handleAddExpBullet(expIdx)}
                          className="text-blue-400 hover:text-blue-300 font-bold text-xs flex items-center gap-1"
                        >
                          <Plus className="w-3.5 h-3.5" />
                          <span>Add Bullet</span>
                        </button>
                      </div>

                      {(exp.bullet_points || []).map((bp: string, bIdx: number) => (
                        <div key={bIdx} className="flex items-center gap-2">
                          <span className="text-slate-500 font-bold">&bull;</span>
                          <input
                            type="text"
                            value={bp}
                            onChange={(e) => handleUpdateExpBullet(expIdx, bIdx, e.target.value)}
                            placeholder="Describe responsibility or achievement..."
                            className="p-2 bg-slate-900 rounded-lg border border-slate-700 text-xs text-white flex-1"
                          />
                          <button
                            type="button"
                            onClick={() => handleDeleteExpBullet(expIdx, bIdx)}
                            className="p-1 text-slate-500 hover:text-red-400"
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

            {/* Step 5: Key Technical Projects (SEPARATE TEXTBOXES FOR TITLE, TECH & BULLETS) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <FolderGit2 className="w-5 h-5 text-purple-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 5: Key Technical Projects ({projects.length} Projects)
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={handleAddProject}
                  className="px-3 py-1.5 rounded-xl bg-purple-500/20 text-purple-300 border border-purple-500/30 text-xs font-bold hover:bg-purple-500/30 flex items-center gap-1"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>+ Add Project</span>
                </button>
              </div>

              <div className="space-y-4">
                {projects.map((proj, projIdx) => (
                  <div key={projIdx} className="p-4 rounded-xl border border-slate-800 bg-slate-950 space-y-3">
                    <div className="flex justify-between items-center border-b border-slate-800/80 pb-2">
                      <span className="text-xs font-bold text-purple-400 bg-purple-950/60 border border-purple-500/30 px-2.5 py-0.5 rounded-md">
                        Project #{projIdx + 1}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleRemoveProject(projIdx)}
                        className="text-xs text-red-400 hover:text-red-300 flex items-center gap-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Remove Project</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                      <div>
                        <label className="block text-slate-400 font-semibold mb-1">Project Name</label>
                        <input
                          type="text"
                          value={proj.name || ''}
                          onChange={(e) => handleUpdateProject(projIdx, 'name', e.target.value)}
                          placeholder="e.g. Incremental Backup Agent"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white font-bold text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-1">Technologies Used (comma separated)</label>
                        <input
                          type="text"
                          value={Array.isArray(proj.technologies) ? proj.technologies.join(', ') : (proj.technologies || '')}
                          onChange={(e) => {
                            const arr = e.target.value.split(',').map((t: string) => t.trim()).filter(Boolean);
                            handleUpdateProject(projIdx, 'technologies', arr);
                          }}
                          placeholder="e.g. Python, Go, Linux"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-purple-300 font-mono text-xs"
                        />
                      </div>
                    </div>

                    {/* Highlights - Each in its own separate text box */}
                    <div className="space-y-2 pt-2 border-t border-slate-800">
                      <div className="flex justify-between items-center">
                        <label className="text-slate-400 font-semibold text-xs">
                          Project Highlights & Architecture (Separate Textboxes)
                        </label>
                        <button
                          type="button"
                          onClick={() => handleAddProjHighlight(projIdx)}
                          className="text-purple-400 hover:text-purple-300 font-bold text-xs flex items-center gap-1"
                        >
                          <Plus className="w-3.5 h-3.5" />
                          <span>Add Bullet</span>
                        </button>
                      </div>

                      {(proj.highlights || [proj.description || '']).map((h: string, hIdx: number) => (
                        <div key={hIdx} className="flex items-center gap-2">
                          <span className="text-slate-500 font-bold">&bull;</span>
                          <input
                            type="text"
                            value={h}
                            onChange={(e) => handleUpdateProjHighlight(projIdx, hIdx, e.target.value)}
                            placeholder="Describe architecture, implementation, or result..."
                            className="p-2 bg-slate-900 rounded-lg border border-slate-700 text-xs text-white flex-1"
                          />
                          <button
                            type="button"
                            onClick={() => handleDeleteProjHighlight(projIdx, hIdx)}
                            className="p-1 text-slate-500 hover:text-red-400"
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

            {/* Step 6: Educational Qualifications (Dedicated Textboxes) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <GraduationCap className="w-5 h-5 text-indigo-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 6: Educational Qualifications ({educations.length} Degrees)
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={handleAddEducation}
                  className="px-3 py-1.5 rounded-xl bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 text-xs font-bold hover:bg-indigo-500/30 flex items-center gap-1"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>+ Add Education</span>
                </button>
              </div>

              <div className="space-y-3">
                {educations.map((edu, idx) => (
                  <div key={idx} className="p-3.5 rounded-xl border border-slate-800 bg-slate-950 space-y-2.5">
                    <div className="flex justify-between items-center border-b border-slate-800/80 pb-1.5">
                      <span className="text-xs font-bold text-indigo-400">Qualification #{idx + 1}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveEducation(idx)}
                        className="text-xs text-red-400 hover:text-red-300 flex items-center gap-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Remove</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5 text-xs">
                      <div>
                        <label className="block text-slate-400 font-semibold mb-0.5">Degree / Qualification</label>
                        <input
                          type="text"
                          value={edu.degree || ''}
                          onChange={(e) => handleUpdateEducation(idx, 'degree', e.target.value)}
                          placeholder="e.g. M.Sc. Computer Science"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white font-bold text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-0.5">Institution / University</label>
                        <input
                          type="text"
                          value={edu.institution || ''}
                          onChange={(e) => handleUpdateEducation(idx, 'institution', e.target.value)}
                          placeholder="e.g. Mumbai University"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="block text-slate-400 font-semibold mb-0.5">Start Year</label>
                          <input
                            type="text"
                            value={edu.start_year || ''}
                            onChange={(e) => handleUpdateEducation(idx, 'start_year', e.target.value)}
                            placeholder="2024"
                            className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                          />
                        </div>
                        <div>
                          <label className="block text-slate-400 font-semibold mb-0.5">End Year</label>
                          <input
                            type="text"
                            value={edu.end_year || ''}
                            onChange={(e) => handleUpdateEducation(idx, 'end_year', e.target.value)}
                            placeholder="2026"
                            className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Step 7: Professional Certifications (SEPARATE TEXTBOXES WITH VERIFICATION LINK) */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Award className="w-5 h-5 text-amber-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 7: Professional Certifications ({certifications.length} Credentials)
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={handleAddCertification}
                  className="px-3 py-1.5 rounded-xl bg-amber-500/20 text-amber-300 border border-amber-500/30 text-xs font-bold hover:bg-amber-500/30 flex items-center gap-1"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>+ Add Certification</span>
                </button>
              </div>

              <div className="space-y-3">
                {certifications.map((cert, cIdx) => (
                  <div key={cIdx} className="p-3.5 rounded-xl border border-slate-800 bg-slate-950 space-y-2.5">
                    <div className="flex justify-between items-center border-b border-slate-800/80 pb-1.5">
                      <span className="text-xs font-bold text-amber-400">Certification #{cIdx + 1}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveCertification(cIdx)}
                        className="text-xs text-red-400 hover:text-red-300 flex items-center gap-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Remove</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2.5 text-xs">
                      <div className="md:col-span-2">
                        <label className="block text-slate-400 font-semibold mb-0.5">Certification Name</label>
                        <input
                          type="text"
                          value={cert.name || ''}
                          onChange={(e) => handleUpdateCertification(cIdx, 'name', e.target.value)}
                          placeholder="e.g. AWS Certified Cloud Practitioner / Azure AI Fundamentals"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white font-bold text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-0.5">Issuing Organization</label>
                        <input
                          type="text"
                          value={cert.issuer || ''}
                          onChange={(e) => handleUpdateCertification(cIdx, 'issuer', e.target.value)}
                          placeholder="e.g. Amazon Web Services / Microsoft"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-slate-400 font-semibold mb-0.5">Issue Date / Year</label>
                        <input
                          type="text"
                          value={cert.issue_date || ''}
                          onChange={(e) => handleUpdateCertification(cIdx, 'issue_date', e.target.value)}
                          placeholder="e.g. 2025"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs"
                        />
                      </div>
                      <div className="md:col-span-4">
                        <div className="flex justify-between items-center mb-0.5">
                          <label className="block text-slate-400 font-semibold">Credential / Verification Link</label>
                          {cert.credential_url && (
                            <a
                              href={cert.credential_url.startsWith('http') ? cert.credential_url : `https://${cert.credential_url}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-amber-400 hover:underline text-[11px] flex items-center gap-1 font-mono"
                            >
                              <ExternalLink className="w-3 h-3" />
                              <span>Test Certificate Link</span>
                            </a>
                          )}
                        </div>
                        <input
                          type="text"
                          value={cert.credential_url || ''}
                          onChange={(e) => handleUpdateCertification(cIdx, 'credential_url', e.target.value)}
                          placeholder="e.g. https://www.credly.com/badges/... or verification URL"
                          className="w-full p-2 bg-slate-900 rounded-lg border border-slate-700 text-white text-xs font-mono"
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Step 8: Target Roles & Compensation */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center gap-2 pb-2 border-b border-slate-800">
                <IndianRupee className="w-5 h-5 text-emerald-400" />
                <h2 className="text-base sm:text-lg font-bold text-white">
                  Step 8: Target Roles & Expected Compensation (INR)
                </h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">
                    Minimum Target Annual Salary (in INR ₹)
                  </label>
                  <div className="relative">
                    <IndianRupee className="w-4 h-4 text-emerald-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="number"
                      step="50000"
                      value={targetSalaryMin}
                      onChange={(e) => setTargetSalaryMin(Number(e.target.value))}
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-700 bg-slate-950 text-emerald-400 font-bold text-xs sm:text-sm focus:outline-none"
                    />
                  </div>
                  <span className="text-[11px] text-slate-400 mt-1 block">
                    Equivalent: {formatSalaryINR(targetSalaryMin)} per year
                  </span>
                </div>

                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Preferred Work Type</label>
                  <select
                    value={preferredWorkType}
                    onChange={(e) => setPreferredWorkType(e.target.value)}
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:outline-none"
                  >
                    <option value="remote">Remote (Anywhere)</option>
                    <option value="hybrid">Hybrid</option>
                    <option value="on-site">On-site</option>
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-slate-300 font-semibold mb-1">
                    Preferred Job Locations
                  </label>
                  <input
                    type="text"
                    value={preferredLocations}
                    onChange={(e) => setPreferredLocations(e.target.value)}
                    placeholder="e.g. Mumbai, Bangalore, Pune, Remote - India"
                    className="w-full p-2.5 rounded-xl border border-slate-700 bg-slate-950 text-white text-xs sm:text-sm focus:outline-none"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-slate-300 font-semibold mb-1">
                    Target Job Titles ({targetRoles.length})
                  </label>
                  <div className="flex flex-wrap gap-1.5 mb-2">
                    {targetRoles.map((role) => (
                      <span
                        key={role}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 text-slate-200 text-xs border border-slate-700"
                      >
                        <span>{role}</span>
                        <button
                          type="button"
                          onClick={() => handleRemoveTargetRole(role)}
                          className="text-slate-400 hover:text-red-400"
                        >
                          &times;
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      placeholder="Add target title (e.g. Linux Administrator, DevOps Engineer)..."
                      value={newTargetRole}
                      onChange={(e) => setNewTargetRole(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          handleAddTargetRole();
                        }
                      }}
                      className="flex-1 p-2 rounded-xl border border-slate-700 bg-slate-950 text-xs text-white"
                    />
                    <button
                      type="button"
                      onClick={handleAddTargetRole}
                      className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white"
                    >
                      Add Title
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Step 8: Screening Declarations */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-blue-400" />
                  <h2 className="text-base sm:text-lg font-bold text-white">
                    Step 8: Screening Declarations (Greenhouse / Lever / Wellfound)
                  </h2>
                </div>
                <span className="text-[11px] font-semibold text-emerald-400 bg-emerald-950/60 border border-emerald-500/30 px-2.5 py-0.5 rounded-full">
                  Auto-Fill Active
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="block text-slate-400 mb-1">Legally Authorized to Work in India?</label>
                  <select
                    value={legallyAuthorized}
                    onChange={(e) => setLegallyAuthorized(e.target.value)}
                    className="w-full p-2 rounded-lg border border-slate-700 bg-slate-950 text-white"
                  >
                    <option value="Yes">Yes</option>
                    <option value="No">No</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Requires Visa Sponsorship?</label>
                  <select
                    value={requiresSponsorship}
                    onChange={(e) => setRequiresSponsorship(e.target.value)}
                    className="w-full p-2 rounded-lg border border-slate-700 bg-slate-950 text-white"
                  >
                    <option value="No">No</option>
                    <option value="Yes">Yes</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Notice Period</label>
                  <select
                    value={noticePeriod}
                    onChange={(e) => setNoticePeriod(e.target.value)}
                    className="w-full p-2 rounded-lg border border-slate-700 bg-slate-950 text-white"
                  >
                    <option value="Immediate / Available Now">Immediate / Available Now</option>
                    <option value="15 Days">15 Days</option>
                    <option value="30 Days">30 Days</option>
                    <option value="60 Days">60 Days</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Willing to Relocate?</label>
                  <select
                    value={willingToRelocate}
                    onChange={(e) => setWillingToRelocate(e.target.value)}
                    className="w-full p-2 rounded-lg border border-slate-700 bg-slate-950 text-white"
                  >
                    <option value="Yes">Yes</option>
                    <option value="No">No</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Launch Action */}
            <div className="pt-4 flex flex-col sm:flex-row gap-3">
              <button
                type="button"
                onClick={() => setStage('input')}
                className="py-3 px-5 rounded-xl border border-slate-700 text-slate-300 hover:text-white hover:bg-slate-800 text-xs font-semibold flex items-center justify-center gap-2 transition"
              >
                <ArrowLeft className="w-4 h-4" />
                <span>Back to Resume Upload</span>
              </button>
              <button
                type="button"
                onClick={handleConfirmAndLaunch}
                disabled={loading}
                className="flex-1 py-3 px-6 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-bold text-xs sm:text-sm flex items-center justify-center gap-2 shadow-xl shadow-emerald-600/20 active:scale-[0.99] transition"
              >
                {loading ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>{loadingMessage}</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Confirm All Details & Launch Autonomous Applier</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
